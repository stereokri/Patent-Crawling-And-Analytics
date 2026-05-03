"""
crawl.py — Entry point for scraping European Patent Office (EPO) patent filings.

Crawls the EPO weekly patent data index, downloads individual patent XML documents,
and writes structured records to playground/<YYYY>/YYYYMM.txt files ready for
analysis with PatentAnalytics.py.

Usage:
    python crawl.py --start-date 201501 --end-date 201512
    python crawl.py --start-date 201501 --end-date 201512 --directory my_data
"""

from __future__ import annotations

import argparse
import re
from pathlib import Path

from Scraper import crawl_links, crawl_patent_document


# EPO open data weekly index — lists links to patent XML files grouped by publication week
EPO_INDEX_BASE_URL = "https://data.epo.org/publication-server/rest/v1.0/publication-dates"

# Pattern matched against link text on the index page to identify patent document links
PATENT_LINK_PATTERN = re.compile(r"^\d{8}$")  # e.g. "20150107"


def date_range_months(start_date: str, end_date: str) -> list[str]:
    """Return a list of YYYYMM strings between start_date and end_date inclusive."""
    months = []
    year, month = int(start_date[:4]), int(start_date[4:])
    end_year, end_month = int(end_date[:4]), int(end_date[4:])

    while (year, month) <= (end_year, end_month):
        months.append(f"{year:04d}{month:02d}")
        month += 1
        if month > 12:
            month = 1
            year += 1

    return months


def output_path(base_directory: Path, yyyymm: str) -> Path:
    """Return the output file path for a given YYYYMM period."""
    year_dir = base_directory / yyyymm[:4]
    year_dir.mkdir(parents=True, exist_ok=True)
    return year_dir / f"{yyyymm}.txt"


def index_url_for_month(yyyymm: str) -> str:
    """Build the EPO index URL for a given YYYYMM month."""
    return f"{EPO_INDEX_BASE_URL}?date={yyyymm[:4]}-{yyyymm[4:]}"


def crawl_month(yyyymm: str, base_directory: Path) -> None:
    """Crawl all patent documents published in a given month and write to disk."""
    out_path = output_path(base_directory, yyyymm)

    if out_path.exists():
        print(f"[{yyyymm}] Already scraped, skipping ({out_path})")
        return

    print(f"[{yyyymm}] Fetching index ...")
    index_url = index_url_for_month(yyyymm)

    try:
        links = crawl_links(index_url, PATENT_LINK_PATTERN)
    except RuntimeError as exc:
        print(f"[{yyyymm}] Could not fetch index: {exc}")
        return

    if not links:
        print(f"[{yyyymm}] No patent links found.")
        return

    print(f"[{yyyymm}] Found {len(links)} patent links. Writing to {out_path} ...")

    with out_path.open("w", encoding="utf-8") as output_file:
        for counter, link in enumerate(links, start=1):
            try:
                crawl_patent_document(link, counter, output_file)
            except RuntimeError as exc:
                print(f"  [!] Skipping patent {counter}: {exc}")

    print(f"[{yyyymm}] Done.")


def parse_arguments() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Crawl EPO patent filings into structured text files."
    )
    parser.add_argument(
        "--start-date",
        required=True,
        help="Start month in YYYYMM format (e.g. 201501)",
    )
    parser.add_argument(
        "--end-date",
        required=True,
        help="End month in YYYYMM format (e.g. 201512)",
    )
    parser.add_argument(
        "--directory",
        type=Path,
        default=Path("playground"),
        help="Output directory for scraped data (default: playground)",
    )
    return parser.parse_args()


def main() -> None:
    args = parse_arguments()

    months = date_range_months(args.start_date, args.end_date)
    print(f"Crawling {len(months)} month(s) from {args.start_date} to {args.end_date}.")
    print(f"Output directory: {args.directory.resolve()}\n")

    for yyyymm in months:
        crawl_month(yyyymm, args.directory)

    print("\nAll done. Run PatentAnalytics.py to analyze the results.")


if __name__ == "__main__":
    main()