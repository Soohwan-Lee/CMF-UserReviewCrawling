from __future__ import annotations

import argparse
import random
import os
import sys
import time
from dataclasses import dataclass
from urllib.parse import quote_plus
from typing import Iterable, List, Optional, Set, Tuple
from urllib import request as urlrequest

import pandas as pd
from dateutil import parser as date_parser

import undetected_chromedriver as uc
from selenium.common.exceptions import (
    ElementClickInterceptedException,
    NoSuchElementException,
    StaleElementReferenceException,
    TimeoutException,
    WebDriverException,
)
from selenium.webdriver import ActionChains
from selenium import webdriver
from selenium.webdriver.chrome.options import Options as ChromeOptions
from selenium.webdriver.common.by import By
from selenium.webdriver.support import expected_conditions as EC
from selenium.webdriver.support.ui import WebDriverWait


# 카테고리 구성 (PRD 참고)
CATEGORIES = {
    "appliances": {  # 가전디지털
        # 판매량순 정렬/로딩 안정화를 위해 파라미터 포함 (PRD 기준)
        "TV":        "https://www.coupang.com/np/categories/178456?listSize=60&filterType=&rating=0&isPriceRange=false&minPrice=&maxPrice=&component=178356&sorter=saleCountDesc&brand=&offerCondition=&filter=&fromComponent=N&channel=user&selectedPlpKeepFilter=",
        "냉장고":             "https://www.coupang.com/np/categories/403245?listSize=60&filterType=&rating=0&isPriceRange=false&minPrice=&maxPrice=&component=&sorter=saleCountDesc&brand=&offerCondition=&filter=&fromComponent=N&channel=user&selectedPlpKeepFilter=",
        "세탁기/건조기":       "https://www.coupang.com/np/categories/486733?listSize=60&filterType=&rating=0&isPriceRange=false&minPrice=&maxPrice=&component=&sorter=saleCountDesc&brand=&offerCondition=&filter=&fromComponent=N&channel=user&selectedPlpKeepFilter=",
        "생활가전":           "https://www.coupang.com/np/categories/178627?listSize=60&filterType=&rating=0&isPriceRange=false&minPrice=&maxPrice=&component=&sorter=saleCountDesc&brand=&offerCondition=&filter=&fromComponent=N&channel=user&selectedPlpKeepFilter=",
        "청소기":             "https://www.coupang.com/np/categories/413352?listSize=60&filterType=&rating=0&isPriceRange=false&minPrice=&maxPrice=&component=&sorter=saleCountDesc&brand=&offerCondition=&filter=&fromComponent=N&channel=user&selectedPlpKeepFilter=",
        "계절가전":           "https://www.coupang.com/np/categories/227812?listSize=60&filterType=&rating=0&isPriceRange=false&minPrice=&maxPrice=&component=&sorter=saleCountDesc&brand=&offerCondition=&filter=&fromComponent=N&channel=user&selectedPlpKeepFilter=",
        "뷰티/헤어가전":       "https://www.coupang.com/np/categories/333478?listSize=60&filterType=&rating=0&isPriceRange=false&minPrice=&maxPrice=&component=&sorter=saleCountDesc&brand=&offerCondition=&filter=&fromComponent=N&channel=user&selectedPlpKeepFilter=",
        "주방가전":           "https://www.coupang.com/np/categories/445736?listSize=60&filterType=&rating=0&isPriceRange=false&minPrice=&maxPrice=&component=&sorter=saleCountDesc&brand=&offerCondition=&filter=&fromComponent=N&channel=user&selectedPlpKeepFilter=",
    },
    "beauty": {  # 뷰티
        "럭셔리뷰티":         "https://www.coupang.com/np/campaigns/18530?listSize=60&filterType=&rating=0&isPriceRange=false&minPrice=&maxPrice=&component=&sorter=saleCountDesc&brand=&offerCondition=&filter=&fromComponent=N&channel=user&selectedPlpKeepFilter=",
        "스킨케어":           "https://www.coupang.com/np/categories/176530?listSize=60&filterType=&rating=0&isPriceRange=false&minPrice=&maxPrice=&component=&sorter=saleCountDesc&brand=&offerCondition=&filter=&fromComponent=N&channel=user&selectedPlpKeepFilter=",
        "클렌징/필링":        "https://www.coupang.com/np/categories/486551?listSize=60&filterType=&rating=0&isPriceRange=false&minPrice=&maxPrice=&component=&sorter=saleCountDesc&brand=&offerCondition=&filter=&fromComponent=N&channel=user&selectedPlpKeepFilter=",
        "선케어/태닝":        "https://www.coupang.com/np/categories/176563?listSize=60&filterType=&rating=0&isPriceRange=false&minPrice=&maxPrice=&component=&sorter=saleCountDesc&brand=&offerCondition=&filter=&fromComponent=N&channel=user&selectedPlpKeepFilter=",
        "더마코스메틱":       "https://www.coupang.com/np/campaigns/7642?listSize=60&filterType=&rating=0&isPriceRange=false&minPrice=&maxPrice=&component=&sorter=saleCountDesc&brand=&offerCondition=&filter=&fromComponent=N&channel=user&selectedPlpKeepFilter=",
        "메이크업":           "https://www.coupang.com/np/categories/176573?listSize=60&filterType=&rating=0&isPriceRange=false&minPrice=&maxPrice=&component=&sorter=saleCountDesc&brand=&offerCondition=&filter=&fromComponent=N&channel=user&selectedPlpKeepFilter=",
        "향수":               "https://www.coupang.com/np/categories/176598?listSize=60&filterType=&rating=0&isPriceRange=false&minPrice=&maxPrice=&component=&sorter=saleCountDesc&brand=&offerCondition=&filter=&fromComponent=N&channel=user&selectedPlpKeepFilter=",
        "네일":               "https://www.coupang.com/np/categories/176763?listSize=60&filterType=&rating=0&isPriceRange=false&minPrice=&maxPrice=&component=&sorter=saleCountDesc&brand=&offerCondition=&filter=&fromComponent=N&channel=user&selectedPlpKeepFilter=",
    },
    "household": {  # 생활용품
        "헤어":               "https://www.coupang.com/np/categories/123111?listSize=60&filterType=&rating=0&isPriceRange=false&minPrice=&maxPrice=&component=&sorter=saleCountDesc&brand=&offerCondition=&filter=&fromComponent=N&channel=user&selectedPlpKeepFilter=",
        "바디/세안":          "https://www.coupang.com/np/categories/509357?listSize=60&filterType=&rating=0&isPriceRange=false&minPrice=&maxPrice=&component=&sorter=saleCountDesc&brand=&offerCondition=&filter=&fromComponent=N&channel=user&selectedPlpKeepFilter=",
        "구강/면도":          "https://www.coupang.com/np/categories/114471?listSize=60&filterType=&rating=0&isPriceRange=false&minPrice=&maxPrice=&component=&sorter=saleCountDesc&brand=&offerCondition=&filter=&fromComponent=N&channel=user&selectedPlpKeepFilter=",
        "욕실용품":           "https://www.coupang.com/np/categories/419509?listSize=60&filterType=&rating=0&isPriceRange=false&minPrice=&maxPrice=&component=&sorter=saleCountDesc&brand=&offerCondition=&filter=&fromComponent=N&channel=user&selectedPlpKeepFilter=",
    }
}


@dataclass
class ReviewRecord:
    product_name: str
    product_url: str
    review_text: str
    review_date: str  # YYYY-MM-DD
    rating: Optional[float]


class CoupangReviewCrawler:
    def __init__(
        self,
        headless: bool = False,
        min_delay_seconds: float = 2.0,
        max_delay_seconds: float = 5.0,
        page_load_timeout_seconds: int = 25,
        implicit_wait_seconds: int = 3,
        chrome_user_data_dir: Optional[str] = None,
        chrome_profile_directory: Optional[str] = None,
        user_agent: Optional[str] = None,
        keep_browser_on_exit: bool = False,
        backoff_seconds: int = 60,
        verbose: bool = False,
        debugger_address: Optional[str] = None,
        restart_on_block: bool = True,
        max_restarts: int = 3,
    ) -> None:
        self.headless = headless
        self.min_delay_seconds = min_delay_seconds
        self.max_delay_seconds = max_delay_seconds
        self.page_load_timeout_seconds = page_load_timeout_seconds
        self.implicit_wait_seconds = implicit_wait_seconds
        self.chrome_user_data_dir = chrome_user_data_dir
        self.chrome_profile_directory = chrome_profile_directory
        self.user_agent = user_agent
        self.keep_browser_on_exit = keep_browser_on_exit
        self.default_backoff_seconds = backoff_seconds
        self.verbose = verbose
        self.debugger_address = debugger_address
        self.restart_on_block = restart_on_block
        self.max_restarts = max_restarts
        self.restart_count = 0
        self.driver = self._create_driver()

    def _create_driver(self) -> uc.Chrome:
        options: ChromeOptions = uc.ChromeOptions()
        # 신형 헤드리스 옵션 우선 적용
        if self.headless:
            options.add_argument("--headless=new")
        options.add_argument("--disable-gpu")
        options.add_argument("--no-sandbox")
        options.add_argument("--disable-dev-shm-usage")
        options.add_argument("--window-size=1366,1500")
        options.add_argument("--lang=ko-KR")
        # 봇 탐지 회피 플래그 (참고: https://iamgus.tistory.com/723)
        options.add_argument("--disable-blink-features=AutomationControlled")
        # 사용자 지정 UA
        if self.user_agent:
            options.add_argument(f"--user-agent={self.user_agent}")
        # 로컬 크롬 프로필 재사용(403 회피율 개선)
        if self.chrome_user_data_dir and os.path.isdir(self.chrome_user_data_dir):
            options.add_argument(f"--user-data-dir={self.chrome_user_data_dir}")
            if self.chrome_profile_directory:
                options.add_argument(f"--profile-directory={self.chrome_profile_directory}")
        # 기존 실행 중인 크롬에 붙기 (원 세션 재사용)
        if self.debugger_address:
            # 디버거 포트 프리플라이트 체크: http://host:port/json/version
            try:
                addr = self.debugger_address.strip()
                if not (addr.startswith("http://") or addr.startswith("https://")):
                    probe_url = f"http://{addr}/json/version"
                else:
                    # 사용자가 전체 URL을 넣은 경우 호환 처리
                    base = addr.rstrip("/")
                    probe_url = f"{base}/json/version"
                with urlrequest.urlopen(probe_url, timeout=3) as resp:
                    _ = resp.read()
            except Exception as e:
                raise WebDriverException(
                    f"Cannot connect to Chrome debugger at {self.debugger_address}. "
                    f"Make sure Chrome is started with --remote-debugging-port and the port is open.\n"
                    f"Example:\n  \"C:\\Program Files\\Google\\Chrome\\Application\\chrome.exe\" "
                    f"--remote-debugging-port=9222 --user-data-dir=\"%LOCALAPPDATA%\\Google\\Chrome\\User Data\" "
                    f"--profile-directory=\"Default\"\nOriginal error: {e}"
                )
            options.add_experimental_option("debuggerAddress", self.debugger_address)
            driver = webdriver.Chrome(options=options)
        else:
            driver = uc.Chrome(options=options)
        driver.set_page_load_timeout(self.page_load_timeout_seconds)
        driver.implicitly_wait(self.implicit_wait_seconds)
        # 스텔스 스크립트 적용: navigator.webdriver, languages, plugins 등
        self._apply_stealth_patches(driver)
        return driver

    def _apply_stealth_patches(self, driver) -> None:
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
            # CDP 미지원/일시 오류는 무시 (undetected-chromedriver가 자체 패치 포함)
            pass

    def _log(self, *args) -> None:
        if self.verbose:
            print("[crawler]", *args)

    def restart_driver_with_backoff(self, backoff_seconds: Optional[int] = None) -> None:
        wait_secs = backoff_seconds if backoff_seconds is not None else self.default_backoff_seconds
        if self.restart_count >= self.max_restarts:
            self._log(f"Max restarts reached ({self.max_restarts}). Waiting {wait_secs}s and continuing without restart.")
            time.sleep(wait_secs)
            return
        self.restart_count += 1
        self._log(f"Restarting driver (#{self.restart_count}) with backoff {wait_secs}s due to suspected block/403...")
        try:
            self.safe_quit()
        finally:
            time.sleep(wait_secs)
            self.driver = self._create_driver()

    def _handle_block_and_retry(self, url: str) -> None:
        if self.restart_on_block and not self.debugger_address:
            # 일반 모드: 재시작
            self.restart_driver_with_backoff()
            self._log("Re-opening after restart:", url)
            self.driver.get(url)
        else:
            # 디버거나 재시작 비활성화 모드: 같은 세션에서 대기 후 재시도
            self._log("Blocked. Waiting and retrying in the same session:", url)
            time.sleep(self.default_backoff_seconds)
            self.driver.get(url)

    def safe_quit(self) -> None:
        if self.keep_browser_on_exit:
            return
        try:
            if self.driver:
                self.driver.quit()
        except Exception:
            pass

    # ---------------------------------------------------------------------
    # 유틸
    # ---------------------------------------------------------------------
    def _random_sleep(self) -> None:
        delay = random.uniform(self.min_delay_seconds, self.max_delay_seconds)
        time.sleep(delay)

    def _wait(self, timeout: int = 15) -> WebDriverWait:
        return WebDriverWait(self.driver, timeout)

    @staticmethod
    def _full_url(href: str) -> str:
        if href.startswith("http"):
            return href
        return f"https://www.coupang.com{href}"

    @staticmethod
    def _looks_like_product_url(url: str) -> bool:
        return "/vp/products/" in url

    @staticmethod
    def _is_access_denied_page(html_text: str) -> bool:
        if not html_text:
            return False
        lowered = html_text.lower()
        # 쿠팡 WAF/Access Denied 시 흔한 키워드들
        return (
            "access denied" in lowered
            or "request blocked" in lowered
            or "forbidden" in lowered
            or "403" in lowered
        )

    # ---------------------------------------------------------------------
    # 홈 웜업: 루트 도메인에서 쿠키/세션 생성 후 다음 요청 안정화
    # ---------------------------------------------------------------------
    def _warm_up_home(self) -> None:
        try:
            self._log("Warm up: opening coupang.com root")
            self.driver.get("https://www.coupang.com/")
            # 간단 스크롤로 동적 리소스 로드 유도
            for pos in (0.3, 0.6, 1.0):
                try:
                    self.driver.execute_script(
                        "window.scrollTo(0, document.body.scrollHeight * arguments[0]);",
                        pos,
                    )
                except Exception:
                    pass
                self._random_sleep()
        except WebDriverException:
            if self.restart_on_block and not self.debugger_address:
                self.restart_driver_with_backoff()
                try:
                    self.driver.get("https://www.coupang.com/")
                except Exception:
                    pass
            else:
                self._log("Warm up failed; waiting and retrying without restart...")
                time.sleep(self.default_backoff_seconds)
                try:
                    self.driver.get("https://www.coupang.com/")
                except Exception:
                    pass

    # ---------------------------------------------------------------------
    # 현재 페이지에서 상위 N개의 상품 링크 추출 (공통 로직)
    # ---------------------------------------------------------------------
    def _extract_top_product_links_from_current_page(self, limit: int) -> List[str]:
        anchors = self.driver.find_elements(By.CSS_SELECTOR, "a.search-product-link")
        urls: List[str] = []
        seen: Set[str] = set()
        for a in anchors:
            href = a.get_attribute("href") or ""
            if not href:
                continue
            full = self._full_url(href)
            if not self._looks_like_product_url(full):
                continue
            if full in seen:
                continue
            seen.add(full)
            urls.append(full)
            if len(urls) >= limit:
                break
        return urls

    # ---------------------------------------------------------------------
    # 검색 기반 경로: 하위 카테고리명으로 검색 결과 진입 후 상위 N 추출
    # ---------------------------------------------------------------------
    def get_top_product_urls_via_search(self, subcategory_name: str, limit: int = 10) -> List[str]:
        # 홈 웜업 후 검색 결과 페이지로 직접 접근
        self._warm_up_home()
        q = quote_plus(subcategory_name)
        search_url = (
            f"https://www.coupang.com/np/search?q={q}&listSize=60&sorter=saleCountDesc"
        )
        try:
            self._log("Open search:", search_url)
            self.driver.get(search_url)
        except WebDriverException:
            self._handle_block_and_retry(search_url)

        # 403 감지 시 재시도
        try:
            if self._is_access_denied_page(self.driver.page_source or ""):
                self._log("Access denied on search page.")
                if self.restart_on_block and not self.debugger_address:
                    self.restart_driver_with_backoff()
                else:
                    time.sleep(self.default_backoff_seconds)
                self._warm_up_home()
                self.driver.get(search_url)
        except Exception:
            pass

        try:
            self._wait(20).until(
                EC.presence_of_element_located((By.CSS_SELECTOR, "a.search-product-link"))
            )
        except TimeoutException:
            return []

        # 스크롤 안정화
        try:
            for pos in (0.3, 0.6, 1.0):
                self.driver.execute_script(
                    "window.scrollTo(0, document.body.scrollHeight * arguments[0]);",
                    pos,
                )
                self._random_sleep()
        except Exception:
            pass

        return self._extract_top_product_links_from_current_page(limit)

    # ---------------------------------------------------------------------
    # 카테고리 URL + 검색 경로 병행 시도 진입점
    # ---------------------------------------------------------------------
    def get_top_product_urls_with_fallback(
        self, subcategory_name: str, category_url: str, limit: int = 10
    ) -> List[str]:
        # 1) 홈 웜업 → 카테고리 URL 시도
        self._warm_up_home()
        urls: List[str] = []
        try:
            self._log("Open category:", category_url)
            self.driver.get(category_url)
        except WebDriverException:
            self._handle_block_and_retry(category_url)

        try:
            # 403 감지 시 홈 웜업 후 재시도
            if self._is_access_denied_page(self.driver.page_source or ""):
                self._log("Access denied on category page.")
                if self.restart_on_block and not self.debugger_address:
                    self.restart_driver_with_backoff()
                else:
                    time.sleep(self.default_backoff_seconds)
                self._warm_up_home()
                self.driver.get(category_url)
        except Exception:
            pass

        # 목록 대기 후 스크롤 → 링크 추출
        try:
            self._wait(20).until(
                EC.presence_of_element_located((By.CSS_SELECTOR, "a.search-product-link"))
            )
            try:
                for pos in (0.3, 0.6, 1.0):
                    self.driver.execute_script(
                        "window.scrollTo(0, document.body.scrollHeight * arguments[0]);",
                        pos,
                    )
                    self._random_sleep()
            except Exception:
                pass
            urls = self._extract_top_product_links_from_current_page(limit)
        except TimeoutException:
            urls = []

        # 2) 카테고리 경로 실패 시, 검색 경로로 대체
        if not urls:
            urls = self.get_top_product_urls_via_search(subcategory_name, limit=limit)

        return urls

    @staticmethod
    def _normalize_date(date_text: str) -> Optional[str]:
        text = (date_text or "").strip()
        if not text:
            return None
        try:
            dt = date_parser.parse(text, yearfirst=True, dayfirst=False, fuzzy=True)
            return dt.strftime("%Y-%m-%d")
        except Exception:
            return None

    @staticmethod
    def _extract_rating_from_element(root_element) -> Optional[float]:
        # 가능한 여러 패턴 시도
        # 1) style width: 80%; -> 4.0
        try:
            star_bar = root_element.find_element(By.CSS_SELECTOR, "[class*='star']")
            style = star_bar.get_attribute("style") or ""
            if "width:" in style:
                # width: 80%;
                try:
                    pct_str = style.split("width:")[-1].split("%")
                    pct_val = float(pct_str[0].replace("%", "").strip())
                    return round((pct_val / 100.0) * 5.0, 1)
                except Exception:
                    pass
            # 2) aria-label="5점 만점에 4점" 유형
            aria_label = star_bar.get_attribute("aria-label") or ""
            if "5" in aria_label:
                # 숫자만 추출
                import re

                m = re.search(r"([0-9]+\.?[0-9]?)", aria_label)
                if m:
                    val = float(m.group(1))
                    # 5점 만점 문구이면 범위 보정
                    return max(0.0, min(5.0, val))
        except Exception:
            pass
        # 3) 텍스트 기반 점수 (예: 4.5)
        try:
            amount = root_element.find_element(By.CSS_SELECTOR, "[class*='star'] em, em.rating")
            val = amount.text.strip()
            if val:
                return max(0.0, min(5.0, float(val)))
        except Exception:
            pass
        return None

    def _open_reviews_section_if_needed(self) -> None:
        # 리뷰 탭/섹션 진입 시도 (다양한 DOM 케이스 대응)
        self._random_sleep()
        # 스크롤 다운으로 리뷰 섹션 로드 유도
        try:
            self.driver.execute_script("window.scrollTo(0, document.body.scrollHeight * 0.7);")
        except Exception:
            pass
        self._random_sleep()
        
        # 리뷰 탭/버튼 클릭 시도
        candidates = [
            "a[href*='#prod-review']",
            "button[aria-controls*='prod-review']",
            "a.sdp-review__count",
            "a[data-tab-name='review']",
        ]
        for css in candidates:
            try:
                el = self.driver.find_element(By.CSS_SELECTOR, css)
                ActionChains(self.driver).move_to_element(el).pause(0.2).click(el).perform()
                self._random_sleep()
                break
            except Exception:
                continue

    # ---------------------------------------------------------------------
    # 상위 10개 상품 URL 추출
    # ---------------------------------------------------------------------
    def get_top_product_urls(self, category_url: str, limit: int = 10) -> List[str]:
        try:
            self._log("Open category (legacy):", category_url)
            self.driver.get(category_url)
        except WebDriverException:
            # 403 등 비정상 상황 대응
            self._handle_block_and_retry(category_url)

        # 403/차단 페이지 감지 → 백오프 후 재시도
        try:
            page_html = (self.driver.page_source or "")
            if self._is_access_denied_page(page_html):
                self._log("Access denied on legacy category page.")
                if self.restart_on_block and not self.debugger_address:
                    self.restart_driver_with_backoff()
                else:
                    time.sleep(self.default_backoff_seconds)
                self.driver.get(category_url)
        except Exception:
            pass

        # 목록 페이지 로드 대기 및 스크롤로 로드 유도
        try:
            self._wait(20).until(EC.presence_of_element_located((By.CSS_SELECTOR, "a.search-product-link")))
        except TimeoutException:
            return []

        try:
            # 초반/중간/끝 스크롤로 로딩 안정화
            self.driver.execute_script("window.scrollTo(0, document.body.scrollHeight * 0.3);")
            self._random_sleep()
            self.driver.execute_script("window.scrollTo(0, document.body.scrollHeight * 0.6);")
            self._random_sleep()
            self.driver.execute_script("window.scrollTo(0, document.body.scrollHeight);")
        except Exception:
            pass
        self._random_sleep()

        return self._extract_top_product_links_from_current_page(limit)

    # ---------------------------------------------------------------------
    # 상품 리뷰 크롤링
    # ---------------------------------------------------------------------
    def _get_product_name(self) -> str:
        candidates = [
            "h2.prod-buy-header__title",
            "h1.prod-buy-header__title",
            "div.prod-buy-header__title",
            "meta[property='og:title']",
        ]
        for css in candidates:
            try:
                if css.startswith("meta["):
                    el = self.driver.find_element(By.CSS_SELECTOR, css)
                    content = el.get_attribute("content")
                    if content:
                        return content.strip()
                else:
                    el = self.driver.find_element(By.CSS_SELECTOR, css)
                    text = el.text.strip()
                    if text:
                        return text
            except Exception:
                continue
        return ""

    def crawl_product_reviews(self, product_url: str, max_review_pages: int = 5) -> List[ReviewRecord]:
        try:
            self._log("Open product:", product_url)
            self.driver.get(product_url)
        except WebDriverException:
            self._handle_block_and_retry(product_url)

        # 403/차단 페이지 감지 → 백오프 후 재시도
        try:
            page_html = (self.driver.page_source or "")
            if self._is_access_denied_page(page_html):
                self._log("Access denied on product page.")
                if self.restart_on_block and not self.debugger_address:
                    self.restart_driver_with_backoff()
                else:
                    time.sleep(self.default_backoff_seconds)
                self.driver.get(product_url)
        except Exception:
            pass

        # 리뷰 섹션 진입/로드
        self._open_reviews_section_if_needed()

        product_name = self._get_product_name()

        # 리뷰 리스트가 등장할 때까지 대기 (최초 1회)
        try:
            self._wait(20).until(
                EC.presence_of_element_located((By.CSS_SELECTOR, ".sdp-review__article__list"))
            )
        except TimeoutException:
            # 리뷰가 없거나 섹션 표시 불가
            return []

        extracted: List[ReviewRecord] = []
        pages_visited = 0
        seen_text_date: Set[Tuple[str, str]] = set()

        while pages_visited < max_review_pages:
            self._random_sleep()
            review_items = self.driver.find_elements(By.CSS_SELECTOR, ".sdp-review__article__list")

            for item in review_items:
                # 리뷰 텍스트
                try:
                    text_el = item.find_element(By.CSS_SELECTOR, ".sdp-review__article__list__review__content")
                    review_text = (text_el.text or "").strip()
                except NoSuchElementException:
                    review_text = ""

                if not review_text:
                    continue  # 텍스트 없는 리뷰 제외

                # 날짜
                try:
                    date_el = item.find_element(By.CSS_SELECTOR, ".sdp-review__article__list__info__product-info__reg-date")
                    normalized_date = self._normalize_date(date_el.text)
                except NoSuchElementException:
                    normalized_date = None

                if not normalized_date:
                    # 날짜 없는 경우는 스킵(고유키 구성 불가)
                    continue

                # 평점
                rating_val = self._extract_rating_from_element(item)

                # 중복 제거 (product_url + review_text + review_date 기준)
                dedup_key = (review_text, normalized_date)
                if dedup_key in seen_text_date:
                    continue
                seen_text_date.add(dedup_key)

                extracted.append(
                    ReviewRecord(
                        product_name=product_name,
                        product_url=product_url,
                        review_text=review_text,
                        review_date=normalized_date,
                        rating=rating_val,
                    )
                )

            # 다음 페이지로 이동 시도
            try:
                next_btn = self.driver.find_element(By.CSS_SELECTOR, "button.sdp-review__article__page__next")
                # disabled 여부 확인
                disabled_attr = next_btn.get_attribute("disabled")
                is_disabled_class = "disabled" in (next_btn.get_attribute("class") or "").lower()
                if disabled_attr or is_disabled_class:
                    break
                # 클릭 안정화: scrollIntoView + 약간 위로 오프셋
                try:
                    self.driver.execute_script("arguments[0].scrollIntoView(true);", next_btn)
                    self.driver.execute_script("window.scrollBy(0, -120);")
                except Exception:
                    pass
                ActionChains(self.driver).move_to_element(next_btn).pause(0.2).click(next_btn).perform()
                pages_visited += 1
                self._wait(10).until(EC.presence_of_element_located((By.CSS_SELECTOR, ".sdp-review__article__list")))
            except (NoSuchElementException, ElementClickInterceptedException, TimeoutException, StaleElementReferenceException):
                break

        return extracted

    # ---------------------------------------------------------------------
    # 전체 실행
    # ---------------------------------------------------------------------
    def run(self, max_products_per_subcategory: int = 10, max_review_pages: int = 5) -> None:
        try:
            for top_category_key, sub_map in CATEGORIES.items():
                all_records: List[ReviewRecord] = []
                seen_keys: Set[Tuple[str, str, str]] = set()  # (product_url, review_text, review_date)

                for sub_name, sub_url in sub_map.items():
                    product_urls = self.get_top_product_urls_with_fallback(
                        subcategory_name=sub_name,
                        category_url=sub_url,
                        limit=max_products_per_subcategory,
                    )
                    for p_url in product_urls:
                        try:
                            records = self.crawl_product_reviews(p_url, max_review_pages=max_review_pages)
                            for r in records:
                                key = (r.product_url, r.review_text, r.review_date)
                                if key in seen_keys:
                                    continue
                                seen_keys.add(key)
                                all_records.append(r)
                        except WebDriverException:
                            # 403/차단 등 발생 시 백오프 후 재시도
                            self._handle_block_and_retry(p_url)
                            continue

                # CSV 저장
                if all_records:
                    df = pd.DataFrame([
                        {
                            "product_name": r.product_name,
                            "product_url": r.product_url,
                            "review_text": r.review_text,
                            "review_date": r.review_date,
                            "rating": r.rating if r.rating is not None else "",
                        }
                        for r in all_records
                    ])
                    output_name = f"{top_category_key}.csv"
                    df.to_csv(output_name, index=False, encoding="utf-8-sig")
                    print(f"Saved {len(df)} rows -> {output_name}")
                else:
                    print(f"No records for {top_category_key}")
        finally:
            self.safe_quit()


def parse_args(argv: Optional[Iterable[str]] = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Coupang Review Crawler")
    parser.add_argument("--headless", action="store_true", help="Run Chrome in headless mode")
    parser.add_argument("--max-products", type=int, default=10, help="Top-N product URLs per subcategory")
    parser.add_argument("--max-review-pages", type=int, default=5, help="Max review pages per product")
    parser.add_argument("--delay-min", type=float, default=2.0, help="Min random delay seconds")
    parser.add_argument("--delay-max", type=float, default=5.0, help="Max random delay seconds")
    # 403 회피용 옵션
    parser.add_argument("--user-data-dir", type=str, default=None, help="Chrome user data dir to reuse profile")
    parser.add_argument("--profile-directory", type=str, default=None, help="Chrome profile directory name (e.g., 'Default')")
    parser.add_argument("--user-agent", type=str, default=None, help="Custom User-Agent string")
    # 디버그/재시작 옵션
    parser.add_argument("--keep-browser-on-exit", action="store_true", help="Keep browser window open on exit")
    parser.add_argument("--backoff-seconds", type=int, default=60, help="Default backoff seconds when blocked")
    parser.add_argument("--verbose", action="store_true", help="Enable verbose logging")
    parser.add_argument("--debugger-address", type=str, default=None, help="Attach to existing Chrome (e.g., 127.0.0.1:9222)")
    parser.add_argument("--no-restart-on-block", action="store_true", help="Do not restart driver on block; wait and retry")
    parser.add_argument("--max-restarts", type=int, default=3, help="Max driver restarts when blocked")
    return parser.parse_args(list(argv) if argv is not None else None)


def main() -> None:
    args = parse_args()
    crawler = CoupangReviewCrawler(
        headless=args.headless,
        min_delay_seconds=args.delay_min,
        max_delay_seconds=args.delay_max,
        chrome_user_data_dir=args.user_data_dir,
        chrome_profile_directory=args.profile_directory,
        user_agent=args.user_agent,
        keep_browser_on_exit=args.keep_browser_on_exit,
        backoff_seconds=args.backoff_seconds,
        verbose=args.verbose,
        debugger_address=args.debugger_address,
        restart_on_block=not args.no_restart_on_block,
        max_restarts=args.max_restarts,
    )
    crawler.run(
        max_products_per_subcategory=args.max_products,
        max_review_pages=args.max_review_pages,
    )


if __name__ == "__main__":
    main()


