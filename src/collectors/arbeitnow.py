"""Collector for the free Arbeitnow public job board API.

Arbeitnow aggregates English- and German-language tech and analytics listings
primarily from German employers (via ATS feeds) with full HTML descriptions.
Per Arbeitnow's terms, source links are preserved and request volume stays modest.
"""

from __future__ import annotations

import logging
import re
from datetime import datetime, timezone
from typing import Any

from bs4 import BeautifulSoup

from src.collectors.base import RateLimitedSession
from src.config import ARBEITNOW_API_URL, ARBEITNOW_MAX_PAGES

# Keep data/analytics/BI/AI/SQL postings from Arbeitnow's general job feed
DATA_ROLE_PATTERN = re.compile(
    r"\b("
    r"data\s*(analyst|scientist|engineer|architect|analytics|science|manager|lead|specialist|consultant|intern|werkstudent)|"
    r"daten\s*(analyst|ingenieur|wissenschaftler|bankentwickler|management)|"
    r"business\s*(analyst|intelligence)|"
    r"\bbi\s*(analyst|developer|engineer|consultant|specialist|lead)|"
    r"power\s*bi|tableau|looker|qlik|dbt|"
    r"sql\s*(developer|entwickler|analyst|engineer)|"
    r"machine\s*learning|\bml\s*engineer|\bmlops|"
    r"ai\s*(engineer|scientist|specialist|researcher|developer|analyst)|"
    r"artificial\s*intelligence|künstliche\s*intelligenz|"
    r"analytics\s*(engineer|analyst|manager|intern|lead|specialist)|"
    r"quantitative\s*analyst|pricing\s*analyst|product\s*analyst|marketing\s*analyst|"
    r"werkstudent.{0,30}(data|analytics|bi|ai|sql|daten)|"
    r"praktik.{0,30}(data|analytics|bi|ai|sql|daten)|"
    r"intern.{0,30}(data|analytics|bi|ai|sql)"
    r")\b",
    re.IGNORECASE,
)


def _strip_html(raw_html: str) -> str:
    if not raw_html:
        return ""
    soup = BeautifulSoup(raw_html, "html.parser")
    text = soup.get_text(separator=" ", strip=True)
    return re.sub(r"\s+", " ", text).strip()


class ArbeitnowCollector:
    """Fetches paginated postings from Arbeitnow and retains data/analytics roles."""

    def __init__(
        self,
        api_url: str = ARBEITNOW_API_URL,
        max_pages: int = ARBEITNOW_MAX_PAGES,
        keep_all_german_tech: bool = False,
        logger: logging.Logger | None = None,
    ) -> None:
        self.api_url = api_url
        self.max_pages = max(1, max_pages)
        self.keep_all_german_tech = keep_all_german_tech
        self.logger = logger or logging.getLogger(__name__)
        self.client = RateLimitedSession(min_delay=0.5, logger=self.logger)

    def _normalize_item(self, item: dict[str, Any], collection_date: str) -> dict[str, Any]:
        slug = str(item.get("slug") or "").strip()
        created_ts = item.get("created_at")
        posting_date = None
        if isinstance(created_ts, (int, float)) and created_ts > 0:
            posting_date = datetime.fromtimestamp(created_ts, tz=timezone.utc).date().isoformat()

        job_types = item.get("job_types") or []
        tags = item.get("tags") or []
        desc_text = _strip_html(str(item.get("description") or ""))

        emp_type = "Unknown"
        jt_joined = " ".join(str(t) for t in job_types).lower()
        if "werkstudent" in jt_joined or "working student" in jt_joined:
            emp_type = "Working Student"
        elif "praktik" in jt_joined or "intern" in jt_joined:
            emp_type = "Internship"
        elif "vollzeit" in jt_joined or "full time" in jt_joined or "full-time" in jt_joined or "unbefristet" in jt_joined:
            emp_type = "Full-time"
        elif "teilzeit" in jt_joined or "part time" in jt_joined or "part-time" in jt_joined:
            emp_type = "Part-time"
        elif "freiberuflich" in jt_joined or "freelance" in jt_joined or "contract" in jt_joined:
            emp_type = "Contract"

        remote_hint = "Remote" if item.get("remote") else "Unknown"
        location = str(item.get("location") or "Unknown").strip() or "Unknown"

        return {
            "job_id": f"AN_{slug}" if slug else "",
            "job_title": str(item.get("title") or "").strip(),
            "query_role_hint": None,
            "company_name": str(item.get("company_name") or "Unknown").strip() or "Unknown",
            "industry": ", ".join(str(t) for t in tags[:2]) if tags else "Unknown",
            "city": location,
            "federal_state": "Unknown",
            "country": "Germany",
            "latitude": None,
            "longitude": None,
            "salary_min": None,
            "salary_max": None,
            "salary_average": None,
            "salary_currency": "EUR",
            "salary_period": "Unknown",
            "salary_raw_text": None,
            "employment_type": emp_type,
            "job_description": f"{desc_text} {' '.join(str(t) for t in tags)}".strip(),
            "job_posting_date": posting_date,
            "collection_date": collection_date,
            "job_url": str(item.get("url") or "").strip() or None,
            "data_source": "Arbeitnow",
            "remote_hint": remote_hint,
            "contract_duration": "Unknown",
            "is_sample_data": False,
        }

    def collect(self, max_jobs: int = 5000) -> list[dict[str, Any]]:
        """Walk Arbeitnow pages and filter for relevant data/analytics postings."""
        collection_date = datetime.now(timezone.utc).date().isoformat()
        records: list[dict[str, Any]] = []
        seen_slugs: set[str] = set()
        scanned = 0

        for page in range(1, self.max_pages + 1):
            if len(records) >= max_jobs:
                break
            payload = self.client.get_json(self.api_url, params={"page": page})
            if not payload:
                break
            items = payload.get("data") or []
            if not items:
                break

            page_kept = 0
            for item in items:
                scanned += 1
                slug = str(item.get("slug") or "").strip()
                if not slug or slug in seen_slugs:
                    continue
                seen_slugs.add(slug)

                title = str(item.get("title") or "")
                tags_text = " ".join(str(t) for t in (item.get("tags") or []))
                if not self.keep_all_german_tech and not DATA_ROLE_PATTERN.search(f"{title} {tags_text}"):
                    continue

                records.append(self._normalize_item(item, collection_date))
                page_kept += 1

            self.logger.info(
                "Arbeitnow page %d: scanned=%d, kept=%d, total_kept=%d",
                page,
                len(items),
                page_kept,
                len(records),
            )
            if not (payload.get("links") or {}).get("next"):
                break

        self.logger.info("Arbeitnow finished: scanned=%d, retained=%d data jobs.", scanned, len(records))
        return records

    def close(self) -> None:
        self.client.close()
