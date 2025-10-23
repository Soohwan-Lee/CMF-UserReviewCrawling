from __future__ import annotations

import argparse
import random
import sys
import time
from dataclasses import dataclass
from typing import List, Optional, Set, Tuple

import pandas as pd
import undetected_chromedriver as uc
from selenium.common.exceptions import (
    ElementClickInterceptedException,
    NoSuchElementException,
    StaleElementReferenceException,
    TimeoutException,
    WebDriverException,
)
from selenium.webdriver.common.by import By
from selenium.webdriver.chrome.options import Options as ChromeOptions
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC
from selenium.webdriver import ActionChains


# 기본 참고: 네이버 스마트스토어 리뷰 크롤링 아이디어
# (Selenium으로 페이지 열고 리뷰 영역 진입, 다음 버튼으로 페이지네이션)
# 참고 글: https://oujin.tistory.com/entry/%EB%84%A4%EC%9D%B4%EB%B2%84-%EC%87%BC%ED%95%91-%EC%8A%A4%EB%A7%88%ED%8A%B8%EC%8A%A4%ED%86%A0%EC%96%B4-%EB%A6%AC%EB%B7%B0-%ED%81%AC%EB%A1%A4%EB%A7%81-%ED%95%98%EB%8A%94-%EB%B0%A9%EB%B2%95-%EC%BD%94%EB%93%9C


DEFAULT_PRODUCT_URL = (
    "https://m.smartstore.naver.com/hs51987/products/8162039647?nl-query=%EC%82%BC%EC%84%B1+%EB%83%89%EC%9E%A5%EA%B3%A0&nl-ts-pid=jnEVelqVOZCssKx%2B8tlssssstxK-208870&NaPm=ct%3Dmh2wv6rs%7Cci%3Db3b046d328a451953ae6d8d8b8acd2ed49321bfe%7Ctr%3Dsls%7Csn%3D657990%7Chk%3D9960f0dde4e361da1568e70324e7e0c3dfbc94c7"
)


@dataclass
class ReviewRecord:
    product_url: str
    review_text: str
    review_date: Optional[str]
    rating: Optional[float]


class NaverSmartstoreReviewCrawler:
    def __init__(
        self,
        headless: bool = False,
        min_delay_seconds: float = 1.5,
        max_delay_seconds: float = 3.5,
        page_load_timeout_seconds: int = 25,
        implicit_wait_seconds: int = 3,
        verbose: bool = True,
        keep_browser_on_exit: bool = False,
    ) -> None:
        self.headless = headless
        self.min_delay_seconds = min_delay_seconds
        self.max_delay_seconds = max_delay_seconds
        self.page_load_timeout_seconds = page_load_timeout_seconds
        self.implicit_wait_seconds = implicit_wait_seconds
        self.verbose = verbose
        self.keep_browser_on_exit = keep_browser_on_exit
        self.driver = self._create_driver()

    def _create_driver(self):
        options: ChromeOptions = uc.ChromeOptions()
        if self.headless:
            options.add_argument("--headless=new")
        options.add_argument("--disable-gpu")
        options.add_argument("--no-sandbox")
        options.add_argument("--disable-dev-shm-usage")
        options.add_argument("--window-size=1366,1500")
        options.add_argument("--lang=ko-KR")
        options.add_argument("--disable-blink-features=AutomationControlled")

        driver = uc.Chrome(options=options)
        driver.set_page_load_timeout(self.page_load_timeout_seconds)
        driver.implicitly_wait(self.implicit_wait_seconds)
        try:
            driver.execute_cdp_cmd(
                "Page.addScriptToEvaluateOnNewDocument",
                {
                    "source": (
                        "Object.defineProperty(navigator, 'webdriver', { get: () => undefined });"
                        "Object.defineProperty(navigator, 'languages', { get: () => ['ko-KR', 'ko'] });"
                        "Object.defineProperty(navigator, 'plugins', { get: () => [1, 2, 3, 4, 5] });"
                    )
                },
            )
        except Exception:
            pass
        return driver

    def _log(self, *args) -> None:
        if self.verbose:
            print("[naver]", *args)

    def _wait(self, timeout: int = 15) -> WebDriverWait:
        return WebDriverWait(self.driver, timeout)

    def _random_sleep(self) -> None:
        time.sleep(random.uniform(self.min_delay_seconds, self.max_delay_seconds))

    # ------------------------------
    # 리뷰 영역 진입 및 탐색 유틸
    # ------------------------------
    def _open_review_tab_if_needed(self) -> None:
        self._random_sleep()
        # 리뷰 탭 후보 셀렉터들 (스마트스토어 UI 버전 차이에 대비해 다중 시도)
        tab_candidates = [
            "a[href*='#REVIEW']",
            "a[href*='REVIEW']",
            "button[aria-controls*='REVIEW']",
            "a[data-nclick*='review']",
            "a[role='tab'][aria-controls*='REVIEW']",
            "button[role='tab'][aria-controls*='REVIEW']",
            "#REVIEW a",
        ]
        for css in tab_candidates:
            try:
                el = self.driver.find_element(By.CSS_SELECTOR, css)
                ActionChains(self.driver).move_to_element(el).pause(0.2).click(el).perform()
                self._random_sleep()
                break
            except Exception:
                continue

        # 리뷰 컨테이너 로딩 대기 (여러 버전 고려한 후보)
        container_candidates = [
            "#REVIEW",
            "section#REVIEW",
            "div[id='REVIEW']",
            "div[class*='Review']",
            "ul[class*='review']",
        ]
        for css in container_candidates:
            try:
                self._wait(15).until(EC.presence_of_element_located((By.CSS_SELECTOR, css)))
                return
            except TimeoutException:
                continue

    def _find_review_items(self) -> List:
        # 다양한 마크업을 지원하기 위한 후보 셀렉터들
        candidates = [
            "#REVIEW ul li",
            "#REVIEW [class*='Review'] li",
            "#REVIEW [class*='review'] li",
            "section#REVIEW li",
            "div[id='REVIEW'] li",
            "[data-testid*='REVIEW'] li",
        ]
        for css in candidates:
            items = self.driver.find_elements(By.CSS_SELECTOR, css)
            if items:
                return items
        # 최후의 수단: REVIEW 영역 내 블록 요소들
        fallback = self.driver.find_elements(By.CSS_SELECTOR, "#REVIEW div, section#REVIEW div")
        return fallback

    @staticmethod
    def _extract_text_by_selectors(root, selectors: List[str]) -> str:
        for css in selectors:
            try:
                el = root.find_element(By.CSS_SELECTOR, css)
                txt = (el.text or "").strip()
                if txt:
                    return txt
            except Exception:
                continue
        return ""

    @staticmethod
    def _extract_rating(root) -> Optional[float]:
        # style width 기반 또는 aria-label 기반으로 추출 시도
        try:
            star = root.find_element(By.CSS_SELECTOR, "[class*='star'], [aria-label*='점']")
            style = star.get_attribute("style") or ""
            if "width:" in style:
                try:
                    pct = style.split("width:")[-1].split("%")[0]
                    val = float(pct.strip())
                    return round((val / 100.0) * 5.0, 1)
                except Exception:
                    pass
            aria = star.get_attribute("aria-label") or ""
            if "5" in aria:
                import re

                m = re.search(r"([0-9]+\.?[0-9]?)", aria)
                if m:
                    v = float(m.group(1))
                    return max(0.0, min(5.0, v))
        except Exception:
            pass
        # 텍스트로 점수 표기
        try:
            t = NaverSmartstoreReviewCrawler._extract_text_by_selectors(
                root,
                ["em.rating", "em[class*='star']", "span[class*='rating']", "strong[class*='rating']"],
            )
            if t:
                return max(0.0, min(5.0, float(t)))
        except Exception:
            pass
        return None

    @staticmethod
    def _extract_date(root) -> Optional[str]:
        txt = NaverSmartstoreReviewCrawler._extract_text_by_selectors(
            root,
            [
                "time",
                "span[class*='date']",
                "em[class*='date']",
                "div[class*='date']",
            ],
        )
        t = txt.strip()
        return t or None

    def _click_next_page(self) -> bool:
        # 다음 버튼 후보 셀렉터들
        next_candidates = [
            "#REVIEW button[aria-label*='다음']",
            "#REVIEW a[aria-label*='다음']",
            "button[aria-label*='다음']",
            "a[aria-label*='다음']",
            "#REVIEW .pagination_next, .pagination_next",
            "#REVIEW a[class*='next'], #REVIEW button[class*='next']",
            ".Pagination_next__button, .paginate_next",
        ]
        for css in next_candidates:
            try:
                btn = self.driver.find_element(By.CSS_SELECTOR, css)
                if not btn.is_enabled():
                    continue
                try:
                    self.driver.execute_script("arguments[0].scrollIntoView(true);", btn)
                    self.driver.execute_script("window.scrollBy(0, -140);")
                except Exception:
                    pass
                ActionChains(self.driver).move_to_element(btn).pause(0.2).click(btn).perform()
                self._random_sleep()
                # 리스트 재등장 대기 (페이지 전환 확인)
                try:
                    self._wait(10).until(
                        EC.presence_of_element_located((By.CSS_SELECTOR, "#REVIEW, section#REVIEW"))
                    )
                except TimeoutException:
                    pass
                return True
            except (NoSuchElementException, ElementClickInterceptedException, StaleElementReferenceException):
                continue
        return False

    def crawl_reviews(self, product_url: str, max_pages: int = 30) -> List[ReviewRecord]:
        self._log("open:", product_url)
        try:
            self.driver.get(product_url)
        except WebDriverException:
            # 간단 재시도 (네트워크 일시 오류 대비)
            time.sleep(3)
            self.driver.get(product_url)

        self._open_review_tab_if_needed()

        # 첫 리뷰 아이템이 나타날 때까지 대기 (여러 후보)
        try:
            self._wait(20).until(
                EC.presence_of_element_located(
                    (
                        By.CSS_SELECTOR,
                        "#REVIEW li, #REVIEW [class*='review'] li, section#REVIEW li, div[id='REVIEW'] li",
                    )
                )
            )
        except TimeoutException:
            self._log("리뷰 영역을 찾지 못했습니다.")
            return []

        collected: List[ReviewRecord] = []
        seen: Set[Tuple[str, Optional[str]]] = set()
        page_count = 0

        while page_count < max_pages:
            self._random_sleep()
            items = self._find_review_items()
            if not items:
                break

            for it in items:
                text = self._extract_text_by_selectors(
                    it,
                    [
                        "[data-testid*='REVIEW']",
                        "div[class*='review__content']",
                        "div[class*='ReviewContent']",
                        "p[class*='review']",
                        "div[class*='review']",
                    ],
                )
                text = (text or "").strip()
                if not text:
                    continue

                date_val = self._extract_date(it)
                rating_val = self._extract_rating(it)

                # 중복 제거 (텍스트+날짜 기준)
                key = (text, date_val)
                if key in seen:
                    continue
                seen.add(key)

                collected.append(
                    ReviewRecord(
                        product_url=product_url,
                        review_text=text,
                        review_date=date_val,
                        rating=rating_val,
                    )
                )

            # 다음 페이지 이동
            if not self._click_next_page():
                break
            page_count += 1

        return collected

    def safe_quit(self) -> None:
        if self.keep_browser_on_exit:
            return
        try:
            self.driver.quit()
        except Exception:
            pass


def save_to_csv(records: List[ReviewRecord], output: str = "naver_reviews.csv") -> None:
    if not records:
        print("수집된 리뷰가 없습니다.")
        return
    df = pd.DataFrame(
        [
            {
                "product_url": r.product_url,
                "review_text": r.review_text,
                "review_date": r.review_date or "",
                "rating": r.rating if r.rating is not None else "",
            }
            for r in records
        ]
    )
    df.to_csv(output, index=False, encoding="utf-8-sig")
    print(f"Saved {len(df)} rows -> {output}")


def parse_args(argv: Optional[List[str]] = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Naver Smartstore Review Crawler")
    parser.add_argument("--url", type=str, default=DEFAULT_PRODUCT_URL, help="Product URL to crawl")
    parser.add_argument("--headless", action="store_true", help="Run Chrome in headless mode")
    parser.add_argument("--max-pages", type=int, default=30, help="Max review pages to crawl")
    parser.add_argument("--keep-browser-on-exit", action="store_true", help="Keep Chrome window open on exit")
    parser.add_argument("--quiet", action="store_true", help="Reduce log output")
    return parser.parse_args(list(argv) if argv is not None else None)


def main() -> None:
    args = parse_args()
    crawler = NaverSmartstoreReviewCrawler(
        headless=args.headless,
        verbose=not args.quiet,
        keep_browser_on_exit=args.keep_browser_on_exit,
    )
    try:
        records = crawler.crawl_reviews(args.url, max_pages=args.max_pages)
        save_to_csv(records, output="naver_reviews.csv")
    finally:
        crawler.safe_quit()


if __name__ == "__main__":
    # 더블클릭/직접 실행 시에도 동작하도록 기본 URL을 사용
    main()


