from __future__ import annotations

from dataclasses import dataclass
from typing import List

import requests
from bs4 import BeautifulSoup


REQUEST_TIMEOUT_SECONDS = 15


# =========================
# Data Model
# =========================

@dataclass(frozen=True)
class PatentRecord:
    company: str
    representative: str
    classification: str
    filing_date: str

    def to_line(self, counter: int) -> str:
        return (
            f"{counter}: {self.company}; "
            f"{self.representative}; "
            f"{self.classification}; "
            f"{self.filing_date}"
        )


# =========================
# HTTP Layer
# =========================

def fetch_page(url: str) -> bytes:
    """Fetch raw content from a URL."""
    try:
        response = requests.get(url, timeout=REQUEST_TIMEOUT_SECONDS)
        response.raise_for_status()
        return response.content
    except requests.RequestException as exc:
        raise RuntimeError(f"Failed to fetch URL: {url}") from exc


# =========================
# XML Parsing (Core Logic)
# =========================

def _extract_text(soup: BeautifulSoup, tag_name: str) -> str:
    tag = soup.find(tag_name)
    return tag.get_text(strip=True) if tag else ""


def _extract_snm(soup: BeautifulSoup, tag_name: str) -> str:
    tag = soup.find(tag_name)
    if tag and tag.find("snm"):
        return tag.find("snm").get_text(strip=True)
    return ""


def _extract_nested_text(soup: BeautifulSoup, parent_tag: str, child_tag: str) -> str:
    parent = soup.find(parent_tag)
    if parent:
        child = parent.find(child_tag)
        if child:
            return child.get_text(strip=True)
    return ""


def parse_european_patent_document(xml_content: bytes) -> PatentRecord:
    """
    Parse relevant fields from a European patent XML document.
    """
    soup = BeautifulSoup(xml_content, "xml")

    return PatentRecord(
        company=_extract_snm(soup, "B711"),
        representative=_extract_snm(soup, "B741"),
        classification=_extract_text(soup, "B510EP")[:5],
        filing_date=_extract_nested_text(soup, "B220", "date"),
    )


# =========================
# Crawling Logic
# =========================

def crawl_links(url: str, pattern: str) -> List[str]:
    """
    Return all links from a page whose visible text matches the given pattern.
    """
    content = fetch_page(url)
    soup = BeautifulSoup(content, "html.parser")

    links = soup.find_all("a", string=pattern)
    return [link["href"] for link in links if link.has_attr("href")]


def crawl_patent_document(url: str, counter: int, output_file) -> None:
    """
    Fetch and parse a patent document, then write formatted output.
    """
    content = fetch_page(url)
    record = parse_european_patent_document(content)

    line = record.to_line(counter)

    output_file.write(line + "\n")
    print(line)