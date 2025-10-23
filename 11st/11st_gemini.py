import time
import pandas as pd
from selenium import webdriver
from selenium.webdriver.chrome.service import Service
from selenium.webdriver.common.by import By
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC
from selenium.common.exceptions import TimeoutException, NoSuchElementException
import undetected_chromedriver as uc

def scrape_11st_reviews(url):
    """
    주어진 11번가 상품 페이지에서 사용자 리뷰를 크롤링하여 CSV 파일로 저장합니다.

    Args:
        url (str): 크롤링할 11번가 상품 페이지의 URL
    """
    # 1. 웹 드라이버 설정 (사람처럼 보이게 하기 위한 시작)
    # undetected_chromedriver를 사용하여 봇 탐지를 우회하고 안정적으로 실행합니다.
    options = uc.ChromeOptions()
    options.add_argument('--no-sandbox')
    options.add_argument('--disable-dev-shm-usage')
    options.add_argument('--disable-blink-features=AutomationControlled')
    
    driver = uc.Chrome(options=options)
    
    # 웹페이지가 완전히 로드될 때까지 기다릴 시간을 설정합니다.
    wait = WebDriverWait(driver, 10)
    
    print("🤖 크롬 브라우저를 실행합니다...")
    
    # 2. 웹페이지로 이동 및 상품 정보 가져오기
    driver.get(url)
    print(f"📦 상품 페이지로 이동 중: {url}")
    
    product_name = ""
    try:
        # 상품명이 나타날 때까지 최대 10초간 기다립니다.
        product_name_element = wait.until(EC.presence_of_element_located((By.CLASS_NAME, 'c_product_info_title')))
        product_name = product_name_element.text
        print(f"👍 상품명: '{product_name}'")
    except TimeoutException:
        print("❌ 상품명을 찾는 데 실패했습니다. 프로그램을 종료합니다.")
        driver.quit()
        return

    # 3. '리뷰' 탭 클릭하기
    try:
        # XPath를 사용하여 '리뷰' 탭을 정확히 찾아 클릭합니다.
        review_tab_xpath = "//a[contains(text(), '리뷰') and contains(@class, 'c_tab_anchor')]"
        review_tab = wait.until(EC.element_to_be_clickable((By.XPATH, review_tab_xpath)))
        
        # 다른 요소에 가려져 클릭이 안되는 경우를 대비해 JavaScript로 클릭을 실행합니다.
        driver.execute_script("arguments[0].click();", review_tab)
        print("🖱️ '리뷰' 탭을 클릭했습니다.")
        
        # 리뷰 섹션이 로딩될 때까지 잠시 기다려줍니다.
        time.sleep(3) 

    except TimeoutException:
        print("❌ '리뷰' 탭을 찾거나 클릭할 수 없습니다.")
        driver.quit()
        return

    # 4. 모든 리뷰 데이터 수집
    all_reviews_data = []
    page_num = 1

    while True:
        print(f"\n📄 {page_num}페이지 리뷰를 수집합니다...")
        try:
            # 현재 페이지의 리뷰 목록이 모두 로드될 때까지 기다립니다.
            review_list_xpath = "//ul[contains(@class, 'c_product_review_list')]"
            wait.until(EC.presence_of_element_located((By.XPATH, review_list_xpath)))
            
            reviews_on_page = driver.find_elements(By.XPATH, f"{review_list_xpath}/li")
            print(f"   - 현재 페이지에서 {len(reviews_on_page)}개의 리뷰를 발견했습니다.")

            for review in reviews_on_page:
                try:
                    # 각 리뷰로부터 작성자, 평점, 날짜, 본문 텍스트를 추출합니다.
                    author = review.find_element(By.CLASS_NAME, 'c_product_reviewer_id').text
                    rating_text = review.find_element(By.CLASS_NAME, 'c_seller_grade_num').text
                    rating = rating_text.replace('평점', '').strip()
                    date = review.find_element(By.CLASS_NAME, 'c_product_reviewer_date').text
                    
                    # 리뷰가 길어서 '더보기' 버튼이 있는 경우 클릭하여 전체 내용을 가져옵니다.
                    try:
                        more_button = review.find_element(By.CLASS_NAME, 'js_review_text_more')
                        driver.execute_script("arguments[0].click();", more_button)
                        time.sleep(0.5) # 내용이 펼쳐질 시간을 줍니다.
                    except NoSuchElementException:
                        pass # '더보기' 버튼이 없으면 그냥 넘어갑니다.

                    review_text = review.find_element(By.CLASS_NAME, 'c_product_review_text').text.strip()
                    
                    # 추출한 정보를 딕셔너리 형태로 저장합니다.
                    review_data = {
                        "product_name": product_name,
                        "product_url": url,
                        "author": author,
                        "rating": rating,
                        "date": date,
                        "review_text": review_text
                    }
                    all_reviews_data.append(review_data)

                except Exception as e:
                    print(f"   - ⚠️ 리뷰 1개를 처리하는 중 오류 발생: {e}")
                    continue
            
            # 5. 다음 페이지로 이동
            pagination = driver.find_element(By.CLASS_NAME, "c_pagination")
            next_page_button = pagination.find_element(By.XPATH, ".//a[contains(@class, 'c_pagination_btn_next')]")

            # '다음' 버튼이 비활성화 상태이면 마지막 페이지이므로 반복을 중단합니다.
            if 'c_pagination_btn_disabled' in next_page_button.get_attribute('class'):
                print("\n✅ 모든 페이지의 리뷰 수집을 완료했습니다.")
                break
            else:
                driver.execute_script("arguments[0].click();", next_page_button)
                page_num += 1
                time.sleep(3) # 다음 페이지 로딩을 위해 충분히 기다립니다.

        except TimeoutException:
            print("   - 리뷰 목록을 시간 내에 불러오지 못했습니다.")
            break
        except NoSuchElementException:
            print("\n✅ '다음' 버튼을 찾을 수 없습니다. 마지막 페이지로 판단합니다.")
            break
        except Exception as e:
            print(f"   - ❌ 페이지 처리 중 예상치 못한 오류 발생: {e}")
            break

    # 6. 브라우저 종료 및 CSV 파일 저장
    driver.quit()
    print("👋 브라우저를 종료했습니다.")

    if not all_reviews_data:
        print("수집된 리뷰가 없습니다. CSV 파일을 생성하지 않습니다.")
        return

    # 수집한 데이터를 pandas DataFrame으로 변환합니다.
    df = pd.DataFrame(all_reviews_data)
    
    # 파일명에 포함될 수 없는 특수문자를 제거합니다.
    safe_product_name = "".join(c for c in product_name if c.isalnum() or c in (' ', '-')).rstrip()
    filename = f"{safe_product_name}_reviews.csv"
    
    # CSV 파일로 저장합니다. encoding='utf-8-sig'는 Excel에서 한글이 깨지지 않게 합니다.
    df.to_csv(filename, index=False, encoding='utf-8-sig')
    print(f"\n🎉 총 {len(all_reviews_data)}개의 리뷰를 '{filename}' 파일로 저장했습니다!")


# --- 스크립트 실행 부분 ---
if __name__ == "__main__":
    # 여기에 리뷰를 수집할 11번가 상품의 URL을 입력하세요.
    target_url = "https://www.11st.co.kr/products/6904555851"
    scrape_11st_reviews(target_url)