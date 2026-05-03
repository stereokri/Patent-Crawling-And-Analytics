# European Patent Filing Analyzer

A toolkit for scraping European patent data and analyzing filing trends by company, with optional stock price correlation.

---

## Project Structure

```
.
├── crawl.py             # Entry point: runs the scraper against the EPO website
├── Scraper.py           # Scraper library (HTTP fetching and XML parsing)
├── PatentAnalytics.py   # Analyzes, ranks, and visualizes patent filing statistics
├── requirements.txt
└── playground/
    └── <YYYY>/          # Patent data files organized by year (output of crawl.py)
        └── YYYYMM.txt
```

> **Note:** A toy `playground/` directory is included in this repository with a reduced dataset covering 2015 and 2016. You can use it to try out `PatentAnalytics.py` immediately without running the scraper first.

---

## Requirements

```bash
pip install -r requirements.txt
```

---

## crawl.py

### What it does

`crawl.py` is the runnable entry point for scraping. It iterates over a range of months, fetches the EPO patent index for each one, and writes all discovered patents to `playground/<YYYY>/YYYYMM.txt`. Already-scraped months are skipped automatically.

### How to run

```bash
python crawl.py --start-date 201501 --end-date 201512
```

### Arguments

| Argument | Required | Default | Description |
|---|---|---|---|
| `--start-date` | Yes | — | Start month in `YYYYMM` format |
| `--end-date` | Yes | — | End month in `YYYYMM` format |
| `--directory` | No | `playground` | Output directory for scraped files |

---

## Scraper.py

### What it does

`Scraper.py` is the library underlying `crawl.py`. It handles HTTP fetching, HTML link extraction, and XML parsing of individual EPO patent documents. Each parsed patent is written as a line in the format:

```
<counter>: <company>; <representative>; <classification>; <filing_date>
```

You can import it directly if you need custom crawling logic:

```python
from Scraper import crawl_links, crawl_patent_document
```

### Key functions

| Function | Description |
|---|---|
| `fetch_page(url)` | Fetches raw HTML/XML content from a URL |
| `parse_european_patent_document(xml_content)` | Parses a patent XML document into a `PatentRecord` |
| `crawl_links(url, pattern)` | Finds all links on a page whose text matches a given pattern |
| `crawl_patent_document(url, counter, output_file)` | Fetches, parses, and writes a single patent record |

---

## PatentAnalytics.py

### What it does

`PatentAnalytics.py` reads the `.txt` files produced by the scraper and provides:

- A ranked table of the top companies by total patent filings
- Per-company filing statistics (mean and standard deviation per period)
- Detection of periods where a company filed unusually many patents
- Optional chart overlaying patent volume against normalized stock closing price

### Key functions

| Function | Description |
|---|---|
| `build_patent_table(...)` | Reads all patent files and builds a ranked company table |
| `calculate_period_stats(...)` | Computes mean and std dev of filings per period |
| `print_top_companies(...)` | Prints the top companies ranked by patent count |
| `print_overfiling_periods(...)` | Highlights periods exceeding mean + std dev |
| `plot_company_patents_vs_stock(...)` | Plots patent counts vs. normalized stock price |

### How to run

```bash
python PatentAnalytics.py \
  --start-date 201501 \
  --end-date 201612 \
  --period 3 \
  --limit 200 \
  --directory playground
```

### Arguments

| Argument | Required | Default | Description |
|---|---|---|---|
| `--start-date` | Yes | — | Analysis start date in `YYYYMM` format |
| `--end-date` | Yes | — | Analysis end date in `YYYYMM` format |
| `--period` | No | `3` | Grouping period in months (`1`, `3`, `4`, `6`, or `12`) |
| `--limit` | No | `200` | Number of top companies to consider |
| `--directory` | No | `playground` | Path to the directory containing patent `.txt` files |

### Interactive mode

After printing the ranking and overfiling report, the script enters an interactive loop:

```
Input company key to analyze, or 'e' to exit: siemens
Input company ticker: SIEGY
```

This plots patent filing volume against the normalized closing stock price for the given company and period.

### Company key format

Company keys are derived by stripping legal suffixes (e.g. `Inc`, `GmbH`, `Ltd`) and leading generic words (e.g. `The`, `International`, `National`) from the company name, then lowercasing. For example:

- `"The Boeing Company Ltd."` → `"boeing"`
- `"Siemens AG"` → `"siemens"`

Use the key shown in the printed ranking table when prompted.

---

## Example workflow

```bash
# 1. Install dependencies
pip install -r requirements.txt

# 2. Scrape patent data or skip this step to use the included toy playground
python crawl.py --start-date 201501 --end-date 201612

# 3. Analyze the data
python PatentAnalytics.py \
  --start-date 201501 \
  --end-date 201612 \
  --period 3 \
  --limit 100

# 4. When prompted, enter a company key and ticker to see the patent vs. stock chart
```