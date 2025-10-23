import time
import csv
from typing import Optional

from bs4 import BeautifulSoup
from selenium import webdriver
from selenium.webdriver.common.by import By
from selenium.webdriver.chrome.options import Options as ChromeOptions
from selenium.webdriver.chrome.service import Service as ChromeService
from selenium.common.exceptions import NoSuchElementException


# 참고한 글: 네이버 쇼핑 스마트스토어 리뷰 크롤링 (Selenium + BeautifulSoup)
# https://oujin.tistory.com/entry/%EB%84%A4%EC%9D%B4%EB%B2%84-%EC%87%BC%ED%95%91-%EC%8A%A4%EB%A7%88%ED%8A%B8%EC%8A%A4%ED%86%A0%EC%96%B4-%EB%A6%AC%EB%B7%B0-%ED%81%AC%EB%A1%A4%EB%A7%81-%ED%95%98%EB%8A%94-%EB%B0%A9%EB%B2%95-%EC%BD%94%EB%93%9C


# ============================= 사용자 수정 영역 =============================
# 1) 크롬 드라이버 경로: chromedriver.exe 경로. 비워두면 Selenium Manager가 자동으로 드라이버를 받습니다.
DRIVER_PATH: Optional[str] = None  # 예) r"C:\\path\\to\\chromedriver.exe"

# 2) 크롤링할 네이버 스마트스토어 상품 URL
URL: str = (
    "https://smartstore.naver.com/hs51987/products/8162039647?nl-query=%EC%82%BC%EC%84%B1+%EB%83%89%EC%9E%A5%EA%B3%A0&nl-ts-pid=jnEVelqVOZCssKx%2B8tlssssstxK-208870&NaPm=ct%3Dmh2wv6rs%7Cci%3Db3b046d328a451953ae6d8d8b8acd2ed49321bfe%7Ctr%3Dsls%7Csn%3D657990%7Chk%3D9960f0dde4e361da1568e70324e7e0c3dfbc94c7"
)

# 3) 리뷰 아이템을 감싸는 요소의 CSS 선택자 (F12로 확인 후 필요 시 변경)
#    기본값은 리뷰 영역(#REVIEW) 내 li를 긁어옵니다.
REVIEW_ITEM_SELECTOR: str = "#REVIEW li"

# 4) '다음' 버튼의 CSS 선택자 (F12로 확인 후 필요 시 변경)
#    기본값은 REVIEW 영역 내 '다음' aria-label을 가진 링크/버튼과 pagination_next를 포괄합니다.
NEXT_BUTTON_SELECTOR: str = (
    "#REVIEW a[aria-label*='다음'], #REVIEW button[aria-label*='다음'], .pagination_next"
)

# 5) 출력 파일명
OUTPUT_CSV: str = "reviews.csv"

# 6) 대기 시간(초)
SLEEP_SECONDS: float = 3.0

# 7) 헤드리스 모드
HEADLESS: bool = False
# =========================== 사용자 수정 영역 끝 ===========================


def create_driver() -> webdriver.Chrome:
    options = ChromeOptions()
    if HEADLESS:
        options.add_argument("--headless=new")
    options.add_argument("--disable-gpu")
    options.add_argument("--no-sandbox")
    options.add_argument("--disable-dev-shm-usage")
    options.add_argument("--window-size=1366,1200")
    options.add_argument("--lang=ko-KR")

    if DRIVER_PATH:
        service = ChromeService(executable_path=DRIVER_PATH)
        driver = webdriver.Chrome(service=service, options=options)
    else:
        # Selenium Manager 자동 다운로드 사용
        driver = webdriver.Chrome(options=options)

    return driver


def main() -> None:
    driver = create_driver()
    try:
        # 페이지 로드
        driver.get(URL)
        time.sleep(SLEEP_SECONDS)

        # CSV 파일로 저장
        with open(OUTPUT_CSV, "w", newline="", encoding="utf-8-sig") as f:
            writer = csv.writer(f)
            # 헤더 없이 텍스트만 저장 (필요하면 헤더 추가 가능)

            while True:
                # 페이지 로딩 대기
                time.sleep(SLEEP_SECONDS)

                # BeautifulSoup 객체 생성
                soup = BeautifulSoup(driver.page_source, "html.parser")

                # 리뷰를 담고 있는 HTML 요소 선택
                review_elements = soup.select(REVIEW_ITEM_SELECTOR)

                # 각 리뷰 요소에서 리뷰 텍스트 추출
                reviews = [el.get_text(strip=True) for el in review_elements]

                # 리뷰를 CSV 파일에 저장
                for review in reviews:
                    if review:
                        writer.writerow([review])

                # '다음' 버튼 요소 선택 및 상태 확인
                try:
                    next_button = driver.find_element(By.CSS_SELECTOR, NEXT_BUTTON_SELECTOR)
                except NoSuchElementException:
                    break

                # 비활성화 감지 (disabled/aria-disabled/class)
                disabled_attr = next_button.get_attribute("disabled")
                aria_disabled = next_button.get_attribute("aria-disabled")
                class_name = (next_button.get_attribute("class") or "").lower()
                if disabled_attr or aria_disabled == "true" or "disabled" in class_name:
                    break

                # '다음' 버튼 클릭
                try:
                    driver.execute_script("arguments[0].scrollIntoView(true);", next_button)
                except Exception:
                    pass
                next_button.click()

        print(f"Saved -> {OUTPUT_CSV}")
    finally:
        driver.quit()


if __name__ == "__main__":
    # 더블클릭 실행도 지원
    main()


