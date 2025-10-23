import os
import re
import time
import sys
import subprocess
import pandas as pd

# 필요한 패키지 자동 설치
try:
    from playwright.sync_api import sync_playwright
except ImportError:
    print("필요한 라이브러리를 설치 중입니다...")
    subprocess.check_call([sys.executable, "-m", "pip", "install", "playwright", "pandas"])
    from playwright.sync_api import sync_playwright
    subprocess.run([sys.executable, "-m", "playwright", "install", "chromium"])

URL = "https://www.11st.co.kr/products/6904555851?&trTypeCd=05&trCtgrNo=585021&checkCtlgPrd=true"
OUTPUT_FILE = os.path.join("11st", "11st_reviews.csv")
TARGET_COUNT = 8

def _safe_text(element):
    try:
        return (element.inner_text() or "").strip()
    except Exception:
        return ""

def _parse_date(text: str) -> str:
    # YYYY.MM.DD 또는 YYYY-MM-DD 등 일반 패턴 추출
    m = re.search(r"(20\d{2}[./-]\d{1,2}[./-]\d{1,2})", text)
    return m.group(1) if m else ""

def _parse_rating_from_html(element) -> str:
    # width: 90% → 4.5점 변환 시도
    try:
        gauge = element.query_selector(".c-starrate__gauge")
        if gauge:
            style = gauge.get_attribute("style") or ""
            m = re.search(r"width:\s*(\d+)%", style)
            if m:
                pct = int(m.group(1))
                return f"{round(pct/20, 1)}"
    except Exception:
        pass
    # class에 star_40, star40 등 존재 시
    try:
        star = element.query_selector("[class*='star']")
        cls = (star.get_attribute("class") or "") if star else ""
        m = re.search(r"star[_-]?(\d{2})", cls)
        if m:
            return f"{int(m.group(1))/10:.1f}"
    except Exception:
        pass
    # 텍스트에 '별5개 중 4.9개'
    try:
        txt = _safe_text(element)
        m = re.search(r"별\s*5개\s*중\s*([0-9.]+)개", txt)
        if m:
            return m.group(1)
    except Exception:
        pass
    return ""

def _click_all_more_buttons(scope):
    # '더보기' 버튼을 모두 펼쳐 전체 텍스트 확보
    for _ in range(3):
        more_btns = scope.query_selector_all("button:has-text('더보기'), a:has-text('더보기')")
        clicked = False
        for b in more_btns:
            try:
                if b.is_visible():
                    b.click(timeout=500)
                    time.sleep(0.1)
                    clicked = True
            except Exception:
                continue
        if not clicked:
            break

def extract_product_info(page):
    product_url = page.url
    # JS 전역변수(productPrdInfo.prdNm) 우선 시도
    name = None
    try:
        name = page.evaluate("() => (window.productPrdInfo && productPrdInfo.prdNm) ? productPrdInfo.prdNm : null")
    except Exception:
        name = None
    if not name:
        try:
            name = page.locator("meta[property='og:title']").first.get_attribute("content")
        except Exception:
            name = None
    if not name:
        try:
            name = page.locator("h1, .c_prd_name dd, .c_prd_name").first.inner_text().strip()
        except Exception:
            name = ""
    return name or "", product_url

def open_review_list(page) -> None:
    # 리뷰 탭 클릭 → 전체 리뷰 보기 버튼 클릭
    try:
        page.get_by_text("상품평", exact=False).first.click(timeout=1500)
        time.sleep(1)
    except Exception:
        pass
    # 숫자 포함 리뷰 보기 버튼 우선
    for sel in ["#prdReview", "#atf-photo-review-list"]:
        try:
            el = page.locator(sel)
            if el and el.count() > 0 and el.first.is_visible():
                el.first.click(timeout=1500)
                time.sleep(2)
                return
        except Exception:
            continue
    # 텍스트 매칭으로 보조 시도
    try:
        page.get_by_text("리뷰 더보기", exact=False).first.click(timeout=1500)
        time.sleep(2)
    except Exception:
        pass

def _get_review_frame(page):
    # 리뷰 iframe 취득 (id, name, url 일부 매칭)
    try:
        page.wait_for_selector("iframe#ifrmReview", timeout=10000)
    except Exception:
        pass
    frame = None
    try:
        frame = page.frame(name="ifrmReview")
    except Exception:
        frame = None
    if not frame:
        try:
            el = page.query_selector("iframe#ifrmReview")
            frame = el.content_frame() if el else None
        except Exception:
            frame = None
    if not frame:
        try:
            for f in page.frames:
                if "review-frame" in (f.url or ""):
                    frame = f
                    break
        except Exception:
            frame = None
    return frame

def _scroll_to_review_and_wait_iframe(page, timeout_ms: int = 20000):
    # 리뷰 섹션으로 스크롤 유도 (지연 로딩 대응)
    start = time.time()
    targets = [
        "#ifrmReview", "#prdReview", "#prdReviewStar", "text=리뷰 보기", "text=상품평",
    ]
    while (time.time() - start) * 1000 < timeout_ms:
        try:
            for sel in targets:
                try:
                    loc = page.locator(sel)
                    if loc and loc.count() > 0 and loc.first.is_visible():
                        loc.first.scroll_into_view_if_needed()
                        time.sleep(0.2)
                except Exception:
                    continue
            # 아래로 조금씩 스크롤
            page.mouse.wheel(0, 1500)
        except Exception:
            pass
        # iframe 등장 확인
        try:
            if page.query_selector("iframe#ifrmReview"):
                return True
        except Exception:
            pass
        time.sleep(0.4)
    return False

def _click_all_more_in_frame(frame):
    # 리뷰 본문 펼치기 위한 더보기 일괄 클릭
    for _ in range(3):
        clicked = False
        try:
            more_loc = frame.locator("button:has-text('더보기'), a:has-text('더보기')")
            count = more_loc.count()
            for i in range(min(count, 30)):
                try:
                    btn = more_loc.nth(i)
                    if btn.is_visible():
                        btn.click(timeout=500)
                        clicked = True
                except Exception:
                    continue
        except Exception:
            pass
        if not clicked:
            break

def _collect_from_iframe_items(frame, limit: int):
    results = []
    seen_keys = set()
    _click_all_more_in_frame(frame)
    candidate_lists = [
        "ul#review-list li",
        "ul[id*='review'] li",
        "li[id^='review']",
        "li.review-item",
        "li[class*='review']",
        "div.review-item",
        "div[class*='review']",
    ]
    items = []
    for css in candidate_lists:
        try:
            items = frame.query_selector_all(css)
            if len(items) >= 3:
                break
        except Exception:
            continue
    if not items:
        # 최후의 보루: 텍스트가 긴 블록들
        try:
            items = [e for e in frame.query_selector_all("div, li") if len((_safe_text(e) or "")) > 40]
        except Exception:
            items = []

    for it in items:
        if len(results) >= limit:
            break
        # 작성자
        author = ""
        for css in [
            ".name", ".user", ".writer", ".user_id", ".id", ".nickname", ".c-review-box__id",
        ]:
            try:
                el = it.query_selector(css)
                if el:
                    author = _safe_text(el)
                    if author:
                        break
            except Exception:
                continue
        # 별점
        rating = _parse_rating_from_html(it)
        if not rating:
            # aria-label, title 등에서 별점 텍스트 파싱
            try:
                star_el = it.query_selector("[aria-label*='별'], [title*='별']")
                txt = (star_el.get_attribute("aria-label") or star_el.get_attribute("title") or "") if star_el else ""
                m = re.search(r"별\s*5개\s*중\s*([0-9.]+)개", txt)
                if m:
                    rating = m.group(1)
            except Exception:
                pass
        # 날짜
        date_text = ""
        for css in [".date", "time", "span.time", "span.regdate", "span.reg_date", "em.date"]:
            try:
                el = it.query_selector(css)
                if el:
                    date_text = _safe_text(el) or (el.get_attribute("datetime") or "")
                    if date_text:
                        break
            except Exception:
                continue
        if not date_text:
            date_text = _parse_date(_safe_text(it))
        # 본문
        content = ""
        for css in [
            ".review_text", ".review-txt", ".review-txt-fold", ".text", ".content", ".cont", ".cmt_text", ".c_review_txt",
        ]:
            try:
                el = it.query_selector(css)
                if el:
                    content = _safe_text(el)
                    if content:
                        break
            except Exception:
                continue
        if not content:
            content = _safe_text(it)
        content = re.sub(r"\s+", " ", content).strip()
        # nav/노이즈 제거 강화
        content = re.sub(r"^(본문|상품설명|카테고리|브랜드|광고|베스트|추천)[^\w가-힣]+.*$", "", content)
        if not content or len(content) < 20:
            continue
        key = (author, rating, date_text, content[:80])
        if key in seen_keys:
            continue
        seen_keys.add(key)
        results.append({
            "author": author,
            "rating": rating,
            "date": date_text,
            "review_text": content,
        })
    return results

def _paginate_and_collect(frame, target_count: int):
    collected = []
    # 첫 페이지
    collected.extend(_collect_from_iframe_items(frame, target_count))
    # 다음 페이지 시도
    attempts = 0
    while len(collected) < target_count and attempts < 5:
        attempts += 1
        clicked = False
        try:
            # 다음/다음페이지/» 등 버튼 시도
            next_candidates = [
                "a.next, button.next",
                "a:has-text('다음')",
                "button:has-text('다음')",
                "a[aria-label='다음'], button[aria-label='다음']",
            ]
            for css in next_candidates:
                try:
                    loc = frame.locator(css)
                    if loc and loc.count() > 0:
                        btn = loc.first
                        if btn.is_visible():
                            btn.click(timeout=1500)
                            clicked = True
                            break
                except Exception:
                    continue
        except Exception:
            pass
        if not clicked:
            break
        # 페이지 전환 대기 및 수집 재시도
        time.sleep(1.2)
        try:
            collected.extend(_collect_from_iframe_items(frame, target_count - len(collected)))
        except Exception:
            continue
    # 중복 제거 보장
    uniq = []
    seen = set()
    for r in collected:
        key = (r["author"], r["rating"], r["date"], r["review_text"])
        if key in seen:
            continue
        seen.add(key)
        uniq.append(r)
    return uniq[:target_count]

def _collect_from_container(container, limit: int):
    results = []
    seen_texts = set()
    _click_all_more_buttons(container)
    # 후보 셀렉터들(동적 레이어/메인/기타 대응)
    candidate_item_selectors = [
        "li[id^='review']",
        "li.review-item",
        "div.prd-review, div.prd_review, div.review-item",
        "div.c-review-item, div.c_review_item",
        "div.review, li.review, .review_list li",
    ]
    items = []
    for css in candidate_item_selectors:
        try:
            items = container.query_selector_all(css)
            if len(items) >= 3:
                break
        except Exception:
            continue
    if not items:
        # 마지막 보루: 텍스트가 긴 div 기반 추출 (리뷰 유사 텍스트)
        items = [e for e in container.query_selector_all("div") if len(_safe_text(e)) > 40]

    for it in items:
        if len(results) >= limit:
            break
        # 작성자
        author = ""
        for css in [
            ".name", ".user", ".writer", ".c-review-box__id", "strong.user", "span.id", "span.nickname",
        ]:
            try:
                el = it.query_selector(css)
                if el:
                    author = _safe_text(el)
                    if author:
                        break
            except Exception:
                continue
        # 별점
        rating = _parse_rating_from_html(it)
        # 날짜
        date_text = ""
        for css in [".date", "time", "span.time", "span.regdate", "span.reg_date"]:
            try:
                el = it.query_selector(css)
                if el:
                    date_text = _safe_text(el) or (el.get_attribute("datetime") or "")
                    if date_text:
                        break
            except Exception:
                continue
        if not date_text:
            date_text = _parse_date(_safe_text(it))
        # 내용
        content = ""
        for css in [
            ".review_text", ".review-txt", ".content", ".cont", ".text", ".c-review-box__quotation",
        ]:
            try:
                el = it.query_selector(css)
                if el:
                    content = _safe_text(el)
                    if content:
                        break
            except Exception:
                continue
        if not content:
            content = _safe_text(it)
        # 노이즈 제거
        content = re.sub(r"\s+", " ", content).strip()
        content = re.sub(r"(더보기|접기|도움돼요|신고)\s*", "", content)
        if not content or len(content) < 10:
            continue
        key = (author, rating, date_text, content[:60])
        if key in seen_texts:
            continue
        seen_texts.add(key)
        results.append({
            "author": author,
            "rating": rating,
            "date": date_text,
            "review_text": content,
        })
    return results

def get_structured_reviews(page, target_count: int):
    # 리뷰 iframe 내에서만 수집하여 엉뚱한 본문/네비 텍스트를 배제
    frame = _get_review_frame(page)
    if not frame:
        # 리뷰 탭/버튼을 눌러 프레임이 로드되게 유도한 뒤 재시도
        open_review_list(page)
        # 스크롤하여 지연 로딩 유도
        _scroll_to_review_and_wait_iframe(page, timeout_ms=25000)
        frame = _get_review_frame(page)
    if not frame:
        # iframe src를 직접 열어 파싱 시도
        try:
            el = page.query_selector("iframe#ifrmReview")
            src = el.get_attribute("src") if el else None
        except Exception:
            src = None
        if src:
            try:
                from urllib.parse import urljoin
                abs_url = urljoin(page.url, src)
                new_page = page.context.new_page()
                new_page.goto(abs_url, wait_until="domcontentloaded", timeout=45000)
                # 프레임 페이지에서 직접 동일 로직 적용
                try:
                    new_page.wait_for_selector("ul#review-list li, li[id^='review']", timeout=15000)
                except Exception:
                    pass
                # Frame이 아닌 Page이므로 frame 대신 page를 흉내내는 어댑터
                class _PageLike:
                    def __init__(self, p):
                        self.p = p
                    def locator(self, sel):
                        return self.p.locator(sel)
                    def query_selector_all(self, sel):
                        return self.p.query_selector_all(sel)
                adapter = _PageLike(new_page)
                results = _collect_from_iframe_items(adapter, target_count)
                try:
                    new_page.close()
                except Exception:
                    pass
                return results[:target_count]
            except Exception:
                pass
        return []
    return _paginate_and_collect(frame, target_count)

def ensure_browsers_installed() -> None:
    """Playwright 브라우저가 없을 수 있어 선제 설치를 시도합니다.
    설치되어 있으면 빠르게 통과합니다.
    """
    try:
        # 인자 없이 실행하면 필요한 브라우저 전부를 확인/설치합니다.
        subprocess.run([sys.executable, "-m", "playwright", "install"], check=True)
    except Exception as e:
        # 설치 실패 시에도 이후 런치 재시도에서 한 번 더 시도합니다.
        print(f"브라우저 설치 확인 중 경고: {e}")

def launch_chromium_with_auto_install(p, headless: bool = True):
    """Chromium 런치 시 브라우저 미설치 오류가 나면 자동 설치 후 한 번 재시도합니다."""
    try:
        return p.chromium.launch(headless=headless)
    except Exception as e:
        msg = str(e)
        if "Executable doesn't exist" in msg or "playwright install" in msg.lower():
            print("필요한 브라우저가 없어 자동으로 설치합니다...")
            try:
                subprocess.run([sys.executable, "-m", "playwright", "install"], check=True)
            except Exception as ie:
                # 첫 설치 실패 시 한 번 더 상세 타깃으로 재시도
                print(f"기본 설치 실패로 재시도합니다: {ie}")
                subprocess.run([sys.executable, "-m", "playwright", "install", "chromium"], check=True)
            # 설치 후 재시도
            return p.chromium.launch(headless=headless)
        raise

def main():
    print("11번가 상품평 크롤링을 시작합니다...")
    # 사전 설치 확인 (이미 설치되어 있으면 빠르게 종료)
    ensure_browsers_installed()
    with sync_playwright() as p:
        browser = launch_chromium_with_auto_install(p, headless=True)
        page = browser.new_page()
        page.goto(URL, wait_until="domcontentloaded", timeout=60000)

        # 제품명/URL 확보
        product_name, product_url = extract_product_info(page)

        # 전체 리뷰 레이어 열기 및 추출
        open_review_list(page)
        reviews = get_structured_reviews(page, TARGET_COUNT)
        browser.close()

    if not reviews:
        print("❌ 리뷰를 찾지 못했습니다.")
        return

    # CSV 스키마: product_name, product_url, author, rating, date, review_text
    rows = []
    for r in reviews:
        rows.append({
            "product_name": product_name,
            "product_url": product_url,
            "author": r.get("author", ""),
            "rating": r.get("rating", ""),
            "date": r.get("date", ""),
            "review_text": r.get("review_text", ""),
        })
    os.makedirs(os.path.dirname(OUTPUT_FILE), exist_ok=True)
    df = pd.DataFrame(rows, columns=[
        "product_name", "product_url", "author", "rating", "date", "review_text"
    ])
    df.to_csv(OUTPUT_FILE, index=False, encoding="utf-8-sig")
    print(f"✅ {len(df)}개 리뷰 저장 완료: {OUTPUT_FILE}")

if __name__ == "__main__":
    main()
    os.system("pause")
