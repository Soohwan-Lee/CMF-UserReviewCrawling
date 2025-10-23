from __future__ import annotations

import argparse
import os
import re
import sys
from typing import Iterable, Optional

import pandas as pd

from src.coupang_review_crawler import CoupangReviewCrawler, ReviewRecord


# 기본 대상 상품 URL (인자/환경변수 미제공 시 사용)
DEFAULT_PRODUCT_URL = (
    "https://www.coupang.com/vp/products/8261339936?itemId=23799489307&vendorItemId=90823426909&sourceType=CATEGORY&categoryId=403145&traceId=mh2vm6lf"
)


def parse_args(argv: Optional[Iterable[str]] = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Coupang Single Product Review Crawler")
    parser.add_argument(
        "url",
        nargs="?",
        help="Product URL (e.g., https://www.coupang.com/vp/products/...) ",
    )
    parser.add_argument(
        "--headless", action="store_true", help="Run Chrome in headless mode"
    )
    parser.add_argument(
        "--max-review-pages", type=int, default=5, help="Max review pages to crawl"
    )
    parser.add_argument(
        "--delay-min", type=float, default=2.0, help="Min random delay seconds"
    )
    parser.add_argument(
        "--delay-max", type=float, default=5.0, help="Max random delay seconds"
    )
    # 403 회피용 옵션
    parser.add_argument(
        "--user-data-dir",
        type=str,
        default=None,
        help="Chrome user data dir to reuse profile",
    )
    parser.add_argument(
        "--profile-directory",
        type=str,
        default=None,
        help="Chrome profile directory name (e.g., 'Default')",
    )
    parser.add_argument(
        "--user-agent", type=str, default=None, help="Custom User-Agent string"
    )
    # 디버그/재시작 옵션
    parser.add_argument(
        "--keep-browser-on-exit",
        action="store_true",
        help="Keep browser window open on exit",
    )
    parser.add_argument(
        "--backoff-seconds", type=int, default=60, help="Default backoff seconds when blocked"
    )
    parser.add_argument("--verbose", action="store_true", help="Enable verbose logging")
    parser.add_argument(
        "--debugger-address",
        type=str,
        default=None,
        help="Attach to existing Chrome (e.g., 127.0.0.1:9222)",
    )
    parser.add_argument(
        "--no-restart-on-block",
        action="store_true",
        help="Do not restart driver on block; wait and retry",
    )
    parser.add_argument(
        "--max-restarts", type=int, default=3, help="Max driver restarts when blocked"
    )
    parser.add_argument(
        "--output",
        type=str,
        default=None,
        help="Output CSV path. Defaults to reviews_{productId}.csv",
    )
    parser.add_argument(
        "--pause-for-login",
        action="store_true",
        help="Pause after opening home page to allow manual login (press Enter to continue)",
    )
    return parser.parse_args(list(argv) if argv is not None else None)


def infer_output_path(product_url: str) -> str:
    # /vp/products/{id}
    m = re.search(r"/vp/products/(\d+)", product_url)
    product_id = m.group(1) if m else "product"
    return f"reviews_{product_id}.csv"


def to_rows(records: list[ReviewRecord]) -> list[dict[str, object]]:
    return [
        {
            "product_name": r.product_name,
            "product_url": r.product_url,
            "review_text": r.review_text,
            "review_date": r.review_date,
            "rating": r.rating if r.rating is not None else "",
        }
        for r in records
    ]


def main() -> None:
    args = parse_args()
    # URL 우선순위: CLI positional -> ENV(COUPANG_PRODUCT_URL) -> DEFAULT_PRODUCT_URL
    url: str = args.url or os.environ.get("COUPANG_PRODUCT_URL") or DEFAULT_PRODUCT_URL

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

    try:
        # 홈 워밍업으로 차단 회피율 개선
        crawler._warm_up_home()

        if args.pause_for_login:
            try:
                input("Press Enter after completing manual login in the attached Chrome window...")
            except EOFError:
                pass

        records = crawler.crawl_product_reviews(url, max_review_pages=args.max_review_pages)

        if not records:
            print("No reviews extracted.")
            return

        df = pd.DataFrame(to_rows(records))
        output_path = args.output or infer_output_path(url)
        df.to_csv(output_path, index=False, encoding="utf-8-sig")
        print(f"Saved {len(df)} rows -> {output_path}")
    finally:
        crawler.safe_quit()


if __name__ == "__main__":
    main()


