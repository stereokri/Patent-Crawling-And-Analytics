from __future__ import annotations

import argparse
import math
import re
from dataclasses import dataclass, field
from pathlib import Path
from typing import Iterable

import matplotlib.pyplot as plt
import pandas as pd
import yfinance as yf
from matplotlib.ticker import MaxNLocator


COMPANY_SUFFIXES = {
    "inc", "spa", "gmbh", "zao", "incorporated", "corp", "co", "sa", "llc",
    "limited", "industry", "kg", "corporation", "srl", "ltd", "as", "se",
    "ag", "nvv", "bv",
}

GENERIC_COMPANY_WORDS = {
    "the", "china", "beijing", "guangdong", "international", "shenzhen",
    "general", "zhejiang", "total", "boston", "illinois", "national",
    "robert", "contemporary", "johnson", "university", "of", "nippon",
    "institut", "institute", "compagnie", "seoul",
}


@dataclass
class CompanyPatentStats:
    total_count: int = 0
    normalized_names: set[str] = field(default_factory=set)
    monthly_counts: list[int] = field(default_factory=list)


@dataclass(frozen=True)
class PeriodStats:
    mean: float
    std_dev: float


def normalize_company_name(name: str) -> str:
    """Normalize a company name for grouping."""
    cleaned = re.sub(r"[^a-zA-Z ]", "", name).lower()
    words = [word for word in cleaned.split() if word not in COMPANY_SUFFIXES]
    return " ".join(words)


def create_company_key(company_name: str) -> str:
    """
    Create a grouping key for company-name variants.

    Example:
        'The Boeing Company Ltd.' -> 'boeing'
    """
    words = normalize_company_name(company_name).split()

    index = 0
    while index < len(words) and words[index] in GENERIC_COMPANY_WORDS:
        index += 1

    return " ".join(words[: index + 1]) if words else ""


def extract_company_name(line: str) -> str | None:
    """
    Extract company name from a patent line.

    Expected format:
        counter: company; representative; classification; filing_date
    """
    match = re.match(r"^\s*\d+:\s*([^;]+)", line)
    return match.group(1).strip() if match else None


def month_count_inclusive(start_date: str, end_date: str) -> int:
    """Return number of months between YYYYMM dates, inclusive."""
    start_year, start_month = int(start_date[:4]), int(start_date[4:])
    end_year, end_month = int(end_date[:4]), int(end_date[4:])

    return (end_year - start_year) * 12 + (end_month - start_month) + 1


def add_months(date: str, months: int) -> str:
    """Add months to a YYYYMM date."""
    year, month = int(date[:4]), int(date[4:])

    month += months
    year += (month - 1) // 12
    month = (month - 1) % 12 + 1

    return f"{year:04d}{month:02d}"


def month_index(start_date: str, current_date: str) -> int:
    """Return zero-based month index of current_date relative to start_date."""
    return month_count_inclusive(start_date, current_date) - 1


def iter_patent_files(base_directory: Path, start_date: str, end_date: str) -> Iterable[Path]:
    """Yield patent files whose YYYYMM filename lies inside the requested date range."""
    start_year = int(start_date[:4])
    end_year = int(end_date[:4])

    for year in range(start_year, end_year + 1):
        year_dir = base_directory / str(year)

        if not year_dir.is_dir():
            continue

        for file_path in year_dir.rglob("*.txt"):
            file_date = file_path.stem[:6]

            if file_date.isdigit() and start_date <= file_date <= end_date:
                yield file_path


def build_patent_table(
    base_directory: Path,
    start_date: str,
    end_date: str,
    limit: int = 200,
) -> list[tuple[str, CompanyPatentStats]]:
    """
    Build a ranked table of companies by patent count.

    Each company stores:
    - total patent count
    - all normalized name variants
    - monthly patent counts
    """
    number_of_months = month_count_inclusive(start_date, end_date)
    companies: dict[str, CompanyPatentStats] = {}

    for file_path in iter_patent_files(base_directory, start_date, end_date):
        file_date = file_path.stem[:6]
        index = month_index(start_date, file_date)

        print(f"Examining: {file_path.name}")

        try:
            lines = file_path.read_text(encoding="utf-8").splitlines()
        except UnicodeDecodeError:
            lines = file_path.read_text(encoding="latin-1").splitlines()

        for line in lines:
            company_name = extract_company_name(line)

            if not company_name:
                continue

            key = create_company_key(company_name)

            if not key:
                continue

            if key not in companies:
                companies[key] = CompanyPatentStats(
                    monthly_counts=[0] * number_of_months
                )

            stats = companies[key]
            stats.total_count += 1
            stats.normalized_names.add(normalize_company_name(company_name))
            stats.monthly_counts[index] += 1

    return sorted(
        companies.items(),
        key=lambda item: item[1].total_count,
        reverse=True,
    )[:limit]


def calculate_period_stats(
    patent_table: list[tuple[str, CompanyPatentStats]],
    period_months: int,
) -> dict[str, PeriodStats]:
    """Calculate mean and standard deviation of patent filings per period."""
    result: dict[str, PeriodStats] = {}

    for company_key, company_stats in patent_table:
        monthly_counts = company_stats.monthly_counts

        period_totals = [
            sum(monthly_counts[i : i + period_months])
            for i in range(0, len(monthly_counts), period_months)
        ]

        mean = sum(period_totals) / len(period_totals)

        variance = sum((value - mean) ** 2 for value in period_totals) / len(period_totals)
        std_dev = math.sqrt(variance)

        result[company_key] = PeriodStats(mean=mean, std_dev=std_dev)

    return result


def print_top_companies(patent_table: list[tuple[str, CompanyPatentStats]]) -> None:
    """Print the top companies by patent count."""
    print(f"{'Company Key':<30} {'Count':>10} {'Name Variants'}")
    print("=" * 100)

    for company_key, stats in patent_table:
        variants = list(stats.normalized_names)[:3]
        suffix = "..." if len(stats.normalized_names) > 3 else ""

        print(f"{company_key:<30} {stats.total_count:>10} {variants}{suffix}")


def print_overfiling_periods(
    patent_table: list[tuple[str, CompanyPatentStats]],
    period_stats: dict[str, PeriodStats],
    start_date: str,
    period_months: int,
) -> None:
    """
    Print periods where patent filings exceed mean + standard deviation.
    """
    print("\nFirms exceeding usual patent filing volume:\n")

    for company_key, company_stats in patent_table:
        stats = period_stats[company_key]
        threshold = stats.mean + stats.std_dev
        found = False

        for i in range(0, len(company_stats.monthly_counts), period_months):
            period_total = sum(company_stats.monthly_counts[i : i + period_months])

            if period_total <= threshold:
                continue

            if not found:
                print(
                    f"{company_key}\n"
                    f"Mean: {stats.mean:.4f}, StdDev: {stats.std_dev:.4f}"
                )
                found = True

            period_start = add_months(start_date, i)

            if period_months == 1:
                print(f"{period_start}: {period_total}", end="; ")
            else:
                period_end = add_months(start_date, i + period_months - 1)
                print(f"{period_start}-{period_end}: {period_total}", end="; ")

        if found:
            print("\n")


def fetch_closing_prices(
    ticker: str,
    start_date: str,
    end_date: str,
    period_months: int,
) -> list[float]:
    """Fetch closing stock prices sampled every period_months."""
    start = pd.to_datetime(start_date, format="%Y%m")
    end = pd.to_datetime(end_date, format="%Y%m") + pd.offsets.MonthEnd(0)

    stock_data = yf.download(
        ticker,
        start=start,
        end=end + pd.Timedelta(days=1),
        progress=False,
        auto_adjust=True,
    )

    if stock_data.empty:
        return []

    monthly_prices = stock_data.resample("ME").last()["Close"]

    prices: list[float] = []
    for i in range(0, len(monthly_prices), period_months):
        value = monthly_prices.iloc[i]

        if hasattr(value, "iloc"):
            value = value.iloc[0]

        prices.append(float(value))

    return prices


def plot_company_patents_vs_stock(
    patent_table: list[tuple[str, CompanyPatentStats]],
    company_key: str,
    ticker: str,
    start_date: str,
    end_date: str,
    period_months: int,
) -> None:
    """Plot patent filing volume against normalized stock closing price."""
    company_stats = dict(patent_table).get(company_key)

    if not company_stats:
        print(f"Company key not found: {company_key}")
        return

    x_values = []
    patent_counts = []

    for i in range(0, len(company_stats.monthly_counts), period_months):
        x_values.append(add_months(start_date, i))
        patent_counts.append(sum(company_stats.monthly_counts[i : i + period_months]))

    closing_prices = fetch_closing_prices(ticker, start_date, end_date, period_months)

    if not closing_prices:
        print(f"No stock data found for ticker: {ticker}")
        return

    min_length = min(len(x_values), len(closing_prices), len(patent_counts))
    x_values = x_values[:min_length]
    patent_counts = patent_counts[:min_length]
    closing_prices = closing_prices[:min_length]

    if max(patent_counts) == 0:
        print("Cannot normalize stock prices because patent counts are all zero.")
        return

    normalization_factor = max(closing_prices) / max(patent_counts)
    normalized_prices = [price / normalization_factor for price in closing_prices]

    axis = plt.gca()
    axis.xaxis.set_major_locator(MaxNLocator(nbins=10))

    plt.xlabel("Date")
    plt.scatter(x_values, patent_counts, label="Number of patents")
    plt.plot(
        x_values,
        normalized_prices,
        label=f"Normalized closing price factor={normalization_factor:.2f}",
    )

    plt.legend(loc="upper center", bbox_to_anchor=(0.5, 1.15))
    plt.xticks(rotation=45)
    plt.tight_layout()
    plt.show()


def parse_arguments() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Analyze European patent filings by company."
    )

    parser.add_argument("--directory", type=Path, default=Path("playground"))
    parser.add_argument("--start-date", required=True, help="Start date in YYYYMM format")
    parser.add_argument("--end-date", required=True, help="End date in YYYYMM format")
    parser.add_argument("--period", type=int, default=3, choices=[1, 3, 4, 6, 12])
    parser.add_argument("--limit", type=int, default=200)

    return parser.parse_args()


def main() -> None:
    args = parse_arguments()

    patent_table = build_patent_table(
        base_directory=args.directory,
        start_date=args.start_date,
        end_date=args.end_date,
        limit=args.limit,
    )

    period_stats = calculate_period_stats(patent_table, args.period)

    print_top_companies(patent_table)
    print_overfiling_periods(
        patent_table,
        period_stats,
        args.start_date,
        args.period,
    )

    while True:
        company_key = input("Input company key to analyze, or 'e' to exit: ").strip()

        if company_key == "e":
            break

        ticker = input("Input company ticker: ").strip()

        plot_company_patents_vs_stock(
            patent_table=patent_table,
            company_key=company_key,
            ticker=ticker,
            start_date=args.start_date,
            end_date=args.end_date,
            period_months=args.period,
        )


if __name__ == "__main__":
    main()

