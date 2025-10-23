# 🧭 Coupang Review Crawler PRD (for Cursor)

## 🎯 목적
쿠팡에서 지정된 **카테고리 페이지 URL**을 기반으로  
각 하위 카테고리의 **상위 10개 상품**에 대한 **리뷰 데이터를 수집**한다.  
텍스트가 없는 리뷰는 제외하며,  
대분류(`appliances`, `beauty`, `household`)별로 각각 하나의 CSV로 저장한다.

---

## 📁 출력 파일
| 대분류     | 출력 파일명      |
| ---------- | ---------------- |
| 가전디지털 | `appliances.csv` |
| 뷰티       | `beauty.csv`     |
| 생활용품   | `household.csv`  |

---

## 📊 CSV 포맷 (최소 5필드)
| 컬럼명         | 설명                       |
| -------------- | -------------------------- |
| `product_name` | 상품명                     |
| `product_url`  | 상품 상세페이지 URL        |
| `review_text`  | 리뷰 텍스트 (없으면 스킵)  |
| `review_date`  | 리뷰 작성일 (`YYYY-MM-DD`) |
| `rating`       | 별점 (0.0 ~ 5.0 범위)      |

---

## ⚙️ 동작 요약
1. 입력된 **카테고리 URL** 진입  
2. 목록 페이지에서 **상위 10개 상품의 URL 자동 추출** (`a.search-product-link`)  
3. 각 상품 페이지에서 리뷰 영역 파싱  
4. 텍스트가 있는 리뷰만 수집  
5. 결과를 대분류별 CSV로 저장  

---

## 🧩 기술 스택
- `Python 3.10+`
- `undetected-chromedriver`
- `selenium`
- `pandas`
- `python-dateutil`

---

## ⚠️ 크롤링 유의사항
출처: [티스토리: Selenium으로 쿠팡 상품 리뷰 크롤링하기 ①②](https://tjlog-tistory.tistory.com/102), (https://tjlog-tistory.tistory.com/103)

| 항목                 | 내용                                                                                                                                                                                                  |
| -------------------- | ----------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| **자동화 탐지 우회** | `undetected_chromedriver` 사용 필수 (`pip install undetected-chromedriver`)                                                                                                                           |
| **DOM 안정성**       | XPath 대신 CSS Selector 사용                                                                                                                                                                          |
| **주요 셀렉터**      | <br>상품 목록 → `a.search-product-link`<br>리뷰 본문 → `.sdp-review__article__list__review__content`<br>별점 → `[class*='star']`<br>날짜 → `.sdp-review__article__list__info__product-info__reg-date` |
| **페이지 전환**      | `button.sdp-review__article__page__next` 클릭 (스크롤+ActionChains 활용)                                                                                                                              |
| **Sleep 랜덤화**     | `time.sleep(random.uniform(2,5))`                                                                                                                                                                     |
| **403 차단 시**      | 브라우저 재기동 + 백오프 (60초 대기)                                                                                                                                                                  |
| **리뷰 필터**        | 텍스트가 없는 리뷰 제외, 중복 리뷰 제거 (`product_url+review_text+review_date` 기준)                                                                                                                  |

---

## 🧱 카테고리 구성 (이미 판매량순 정렬된 URL)

```python
CATEGORIES = {
    "appliances": {  # 가전디지털
        "TV": "https://www.coupang.com/np/categories/178456?listSize=60&sorter=saleCountDesc",
        "냉장고": "https://www.coupang.com/np/categories/403245?listSize=60&sorter=saleCountDesc",
        "세탁기/건조기": "https://www.coupang.com/np/categories/486733?listSize=60&sorter=saleCountDesc",
        "생활가전": "https://www.coupang.com/np/categories/178627?listSize=60&sorter=saleCountDesc",
        "청소기": "https://www.coupang.com/np/categories/413352?listSize=60&sorter=saleCountDesc",
        "계절가전": "https://www.coupang.com/np/categories/227812?listSize=60&sorter=saleCountDesc",
        "뷰티/헤어가전": "https://www.coupang.com/np/categories/333478?listSize=60&sorter=saleCountDesc",
        "주방가전": "https://www.coupang.com/np/categories/445736?listSize=60&sorter=saleCountDesc",
    },
    "beauty": {  # 뷰티
        "럭셔리뷰티": "https://www.coupang.com/np/campaigns/18530?listSize=60&sorter=saleCountDesc",
        "스킨케어": "https://www.coupang.com/np/categories/176530?listSize=60&sorter=saleCountDesc",
        "클렌징/필링": "https://www.coupang.com/np/categories/486551?listSize=60&sorter=saleCountDesc",
        "선케어/태닝": "https://www.coupang.com/np/categories/176563?listSize=60&sorter=saleCountDesc",
        "더마코스메틱": "https://www.coupang.com/np/campaigns/7642?listSize=60&sorter=saleCountDesc",
        "메이크업": "https://www.coupang.com/np/categories/176573?listSize=60&sorter=saleCountDesc",
        "향수": "https://www.coupang.com/np/categories/176598?listSize=60&sorter=saleCountDesc",
        "네일": "https://www.coupang.com/np/categories/176763?listSize=60&sorter=saleCountDesc",
    },
    "household": {  # 생활용품
        "헤어": "https://www.coupang.com/np/categories/123111?listSize=60&sorter=saleCountDesc",
        "바디/세안": "https://www.coupang.com/np/categories/509357?listSize=60&sorter=saleCountDesc",
        "구강/면도": "https://www.coupang.com/np/categories/114471?listSize=60&sorter=saleCountDesc",
        "욕실용품": "https://www.coupang.com/np/categories/419509?listSize=60&sorter=saleCountDesc",
    }
}
