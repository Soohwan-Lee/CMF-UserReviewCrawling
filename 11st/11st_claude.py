"""
11번가 상품평 크롤링 프로그램 (개선 버전)
페이지 구조를 분석하고 리뷰를 수집합니다.
"""

import time
import csv
from selenium import webdriver
from selenium.webdriver.common.by import By
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC
from selenium.webdriver.chrome.options import Options
from selenium.common.exceptions import TimeoutException, NoSuchElementException
from datetime import datetime

class ReviewCrawler:
    def __init__(self, url):
        self.url = url
        self.reviews = []
        
    def setup_driver(self):
        """Selenium 드라이버 설정"""
        chrome_options = Options()
        # chrome_options.add_argument('--headless')  # 디버깅을 위해 주석 처리
        chrome_options.add_argument('--no-sandbox')
        chrome_options.add_argument('--disable-dev-shm-usage')
        chrome_options.add_argument('--disable-blink-features=AutomationControlled')
        chrome_options.add_argument('user-agent=Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36')
        chrome_options.add_argument('--disable-gpu')
        chrome_options.add_argument('--window-size=1920,1080')
        
        driver = webdriver.Chrome(options=chrome_options)
        return driver
    
    def analyze_page_structure(self, driver):
        """페이지 구조 분석 및 저장"""
        print("\n=== 페이지 구조 분석 중 ===")
        
        try:
            # 페이지 소스를 파일로 저장
            with open('page_source.html', 'w', encoding='utf-8') as f:
                f.write(driver.page_source)
            print("✓ 페이지 소스가 'page_source.html'에 저장되었습니다.")
            
            # iframe 확인
            iframes = driver.find_elements(By.TAG_NAME, 'iframe')
            print(f"\n✓ 발견된 iframe 개수: {len(iframes)}")
            
            for idx, iframe in enumerate(iframes):
                iframe_id = iframe.get_attribute('id')
                iframe_name = iframe.get_attribute('name')
                iframe_src = iframe.get_attribute('src')
                print(f"  iframe {idx+1}: id='{iframe_id}', name='{iframe_name}'")
                if iframe_src:
                    print(f"    src: {iframe_src[:100]}...")
            
        except Exception as e:
            print(f"페이지 구조 분석 중 오류: {e}")
    
    def find_review_iframe(self, driver):
        """리뷰가 있는 iframe 찾기"""
        print("\n=== iframe에서 리뷰 찾기 ===")
        
        iframes = driver.find_elements(By.TAG_NAME, 'iframe')
        
        for idx, iframe in enumerate(iframes):
            try:
                iframe_id = iframe.get_attribute('id') or f"iframe_{idx}"
                print(f"\niframe {idx+1} 확인 중... (id: {iframe_id})")
                
                # iframe으로 전환
                driver.switch_to.frame(iframe)
                time.sleep(2)
                
                # 리뷰 관련 요소 찾기
                review_keywords = ['review', 'comment', 'eval', '상품평', '리뷰', '평가']
                
                for keyword in review_keywords:
                    try:
                        # 다양한 방법으로 리뷰 찾기
                        elements = driver.find_elements(By.XPATH, f"//*[contains(@class, '{keyword}') or contains(@id, '{keyword}')]")
                        if elements:
                            print(f"  ✓ '{keyword}' 관련 요소 {len(elements)}개 발견!")
                            
                            # 첫 번째 요소의 HTML 일부 출력
                            if elements[0].text:
                                print(f"    내용 미리보기: {elements[0].text[:100]}...")
                            
                            return True  # iframe을 찾았으므로 여기서 리뷰 추출 시작
                            
                    except Exception as e:
                        continue
                
                # 원래 컨텍스트로 돌아가기
                driver.switch_to.default_content()
                
            except Exception as e:
                driver.switch_to.default_content()
                continue
        
        return False
    
    def scroll_and_click_reviews(self, driver):
        """리뷰 탭 찾아서 클릭"""
        print("\n=== 리뷰 탭 찾기 ===")
        
        try:
            # 여러 방법으로 리뷰 탭 찾기
            review_tab_selectors = [
                "//a[contains(text(), '상품평')]",
                "//button[contains(text(), '상품평')]",
                "//a[contains(text(), '리뷰')]",
                "//button[contains(text(), '리뷰')]",
                "//li[contains(@class, 'tab')]//a[contains(text(), '상품평')]",
                "//*[@id='detail_tab']//a[contains(text(), '상품평')]",
            ]
            
            for selector in review_tab_selectors:
                try:
                    elements = driver.find_elements(By.XPATH, selector)
                    for element in elements:
                        if element.is_displayed():
                            print(f"✓ 리뷰 탭 발견: {element.text}")
                            driver.execute_script("arguments[0].scrollIntoView(true);", element)
                            time.sleep(1)
                            driver.execute_script("arguments[0].click();", element)
                            time.sleep(3)
                            print("✓ 리뷰 탭 클릭 완료")
                            return True
                except Exception as e:
                    continue
            
            print("⚠ 리뷰 탭을 찾을 수 없습니다. 스크롤을 시도합니다.")
            # 페이지 중간까지 스크롤
            driver.execute_script("window.scrollTo(0, document.body.scrollHeight/2);")
            time.sleep(2)
            
        except Exception as e:
            print(f"리뷰 탭 찾기 중 오류: {e}")
        
        return False
    
    def extract_reviews_from_iframe(self, driver, max_reviews=8):
        """iframe 내부에서 리뷰 추출"""
        print("\n=== iframe에서 리뷰 추출 ===")
        
        iframes = driver.find_elements(By.TAG_NAME, 'iframe')
        
        for idx, iframe in enumerate(iframes):
            try:
                driver.switch_to.frame(iframe)
                time.sleep(2)
                
                # 다양한 리뷰 컨테이너 시도
                review_selectors = [
                    "//div[contains(@class, 'review')]//li",
                    "//ul[contains(@class, 'review')]//li",
                    "//div[@class='c-prd-review-item']",
                    "//div[contains(@class, 'prd-review')]",
                    "//li[contains(@class, 'review-item')]",
                    "//div[contains(@class, 'comment')]",
                    "//*[contains(@class, 'review_list')]//div",
                ]
                
                for selector in review_selectors:
                    try:
                        review_elements = driver.find_elements(By.XPATH, selector)
                        if len(review_elements) >= 3:  # 최소 3개 이상의 리뷰
                            print(f"✓ 리뷰 컨테이너 발견: {len(review_elements)}개 (셀렉터: {selector})")
                            
                            for i, review in enumerate(review_elements[:max_reviews], 1):
                                text = review.text.strip()
                                if len(text) > 20:  # 의미있는 내용이 있는지 확인
                                    review_data = {
                                        '번호': i,
                                        '작성자': self._extract_text(review, [".//span[contains(@class, 'name')]", ".//strong[contains(@class, 'user')]"]),
                                        '평점': self._extract_text(review, [".//span[contains(@class, 'star')]", ".//span[contains(@class, 'rating')]"]),
                                        '날짜': self._extract_text(review, [".//span[contains(@class, 'date')]", ".//time"]),
                                        '내용': text[:200] if len(text) > 200 else text  # 처음 200자
                                    }
                                    self.reviews.append(review_data)
                                    print(f"  리뷰 {i} 수집: {review_data['내용'][:50]}...")
                            
                            driver.switch_to.default_content()
                            return True
                            
                    except Exception as e:
                        continue
                
                driver.switch_to.default_content()
                
            except Exception as e:
                driver.switch_to.default_content()
                continue
        
        return False
    
    def _extract_text(self, element, selectors):
        """여러 셀렉터로 텍스트 추출 시도"""
        for selector in selectors:
            try:
                found = element.find_element(By.XPATH, selector)
                text = found.text.strip()
                if text:
                    return text
            except:
                continue
        return ""
    
    def extract_reviews_main_page(self, driver, max_reviews=8):
        """메인 페이지에서 직접 리뷰 추출"""
        print("\n=== 메인 페이지에서 리뷰 추출 ===")
        
        try:
            # 페이지 전체 스크롤하여 모든 콘텐츠 로드
            for i in range(3):
                driver.execute_script(f"window.scrollTo(0, document.body.scrollHeight/{3-i});")
                time.sleep(1)
            
            # 모든 텍스트가 있는 div 찾기
            all_divs = driver.find_elements(By.XPATH, "//div[string-length(text()) > 30]")
            print(f"✓ 긴 텍스트가 있는 div {len(all_divs)}개 발견")
            
            potential_reviews = []
            for div in all_divs:
                text = div.text.strip()
                # 리뷰처럼 보이는 텍스트 (30자 이상, 특정 키워드 포함)
                if len(text) > 30 and any(keyword in text for keyword in ['좋아', '배송', '제품', '구매', '추천', '만족']):
                    potential_reviews.append(text)
            
            print(f"✓ 리뷰로 보이는 텍스트 {len(potential_reviews)}개 발견")
            
            if potential_reviews:
                for i, review_text in enumerate(potential_reviews[:max_reviews], 1):
                    review_data = {
                        '번호': i,
                        '작성자': '미확인',
                        '평점': '미확인',
                        '날짜': '미확인',
                        '내용': review_text[:200] if len(review_text) > 200 else review_text
                    }
                    self.reviews.append(review_data)
                    print(f"  리뷰 {i} 수집: {review_text[:50]}...")
                
                return True
                
        except Exception as e:
            print(f"메인 페이지 리뷰 추출 오류: {e}")
        
        return False
    
    def save_to_csv(self, filename='11st_reviews.csv'):
        """CSV 파일로 저장"""
        if not self.reviews:
            print("\n❌ 저장할 리뷰가 없습니다.")
            return
        
        try:
            with open(filename, 'w', encoding='utf-8-sig', newline='') as f:
                fieldnames = ['번호', '작성자', '평점', '날짜', '내용']
                writer = csv.DictWriter(f, fieldnames=fieldnames)
                
                writer.writeheader()
                writer.writerows(self.reviews)
            
            print(f"\n✅ {len(self.reviews)}개의 리뷰가 '{filename}' 파일에 저장되었습니다.")
            
        except Exception as e:
            print(f"❌ CSV 저장 중 오류: {e}")
    
    def crawl(self, max_reviews=8):
        """메인 크롤링 함수"""
        print("=" * 60)
        print("11번가 상품평 크롤링 시작")
        print("=" * 60)
        print(f"URL: {self.url}")
        print(f"수집 목표: {max_reviews}개\n")
        
        driver = None
        try:
            # 드라이버 설정
            driver = self.setup_driver()
            print("✓ 브라우저 초기화 완료")
            
            # 페이지 로드
            driver.get(self.url)
            print("✓ 페이지 로드 완료")
            time.sleep(3)
            
            # 페이지 구조 분석
            self.analyze_page_structure(driver)
            
            # 리뷰 탭 클릭 시도
            self.scroll_and_click_reviews(driver)
            
            # 방법 1: iframe에서 리뷰 찾기
            if self.extract_reviews_from_iframe(driver, max_reviews):
                print("\n✓ iframe에서 리뷰 추출 성공!")
            
            # 방법 2: 메인 페이지에서 직접 찾기
            elif self.extract_reviews_main_page(driver, max_reviews):
                print("\n✓ 메인 페이지에서 리뷰 추출 성공!")
            
            else:
                print("\n⚠ 리뷰를 찾을 수 없습니다.")
                print("다음을 확인해주세요:")
                print("1. 'page_source.html' 파일을 열어서 리뷰 HTML 구조 확인")
                print("2. 브라우저 창에서 실제로 리뷰가 보이는지 확인")
                print("3. 로그인이 필요한 페이지인지 확인")
            
            # CSV 저장
            if self.reviews:
                timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
                filename = f'11st_reviews_{timestamp}.csv'
                self.save_to_csv(filename)
            
            # 사용자가 확인할 시간
            print("\n브라우저를 10초 후에 종료합니다...")
            time.sleep(10)
            
        except Exception as e:
            print(f"\n❌ 크롤링 중 오류 발생: {e}")
            import traceback
            traceback.print_exc()
            
        finally:
            if driver:
                driver.quit()
                print("\n✓ 브라우저 종료")


def main():
    # 크롤링할 상품 URL
    url = "https://www.11st.co.kr/products/6904555851?&trTypeCd=05&trCtgrNo=585021&checkCtlgPrd=true"
    
    # 크롤러 인스턴스 생성 및 실행
    crawler = ReviewCrawler(url)
    crawler.crawl(max_reviews=8)
    
    print("\n" + "=" * 60)
    print("크롤링 완료!")
    print("=" * 60)


if __name__ == "__main__":
    main()