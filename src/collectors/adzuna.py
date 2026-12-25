"""Optional collector for the Adzuna Germany Job Search REST API.

Requires free API credentials from https://developer.adzuna.com/ set in `.env`:
    ADZUNA_APP_ID=...
    ADZUNA_APP_KEY=...
If credentials are missing, the collector logs a clear message and returns [].
"""

from __future__ import annotations

import logging
from datetime import datetime, timezone
from typing import Any

from src.collectors.base import RateLimitedSession
from src.config import (
    ADZUNA_APP_ID,
    ADZUNA_APP_KEY,
    ADZUNA_MAX_PAGES_PER_QUERY,
    ADZUNA_RESULTS_PER_PAGE,
    TARGET_JOB_ROLES,
)


class AdzunaCollector:
    """Collects German job postings with salary figures from Adzuna when configured."""

    BASE_URL = "https://api.adzuna.com/v1/api/jobs/de/search"

    def __init__(
        self,
        app_id: str = ADZUNA_APP_ID,
        app_key: str = ADZUNA_APP_KEY,
        max_pages: int = ADZUNA_MAX_PAGES_PER_QUERY,
        results_per_page: int = ADZUNA_RESULTS_PER_PAGE,
        logger: logging.Logger | None = None,
    ) -> None:
        self.app_id = app_id.strip()
        self.app_key = app_key.strip()
        self.max_pages = max(1, max_pages)
        self.results_per_page = min(max(10, results_per_page), 50)
        self.logger = logger or logging.getLogger(__name__)
        self.client = RateLimitedSession(min_delay=0.6, logger=self.logger)

    @property
    def is_configured(self) -> bool:
        return bool(self.app_id and self.app_key)

    def _normalize_item(self, item: dict[str, Any], role_hint: str, collection_date: str) -> dict[str, Any]:
        loc = item.get("location") or {}
        areas = loc.get("area") or []
        city = str(areas[-1]) if areas else "Unknown"
        state = str(areas[1]) if len(areas) >= 2 else "Unknown"

        s_min = item.get("salary_min")
        s_max = item.get("salary_max")
        s_avg = None
        if isinstance(s_min, (int, float)) and isinstance(s_max, (int, float)):
            s_avg = round((s_min + s_max) / 2.0, 2)
        elif isinstance(s_min, (int, float)):
            s_avg = float(s_min)
        elif isinstance(s_max, (int, float)):
            s_avg = float(s_max)

        created = item.get("created")
        posting_date = str(created)[:10] if created else None

        cat = (item.get("category") or {}).get("label") or "Unknown"
        company = (item.get("company") or {}).get("display_name") or "Unknown"

        return {
            "job_id": f"AZ_{item.get('id', '')}",
            "job_title": str(item.get("title") or "").strip(),
            "query_role_hint": role_hint,
            "company_name": str(company).strip() or "Unknown",
            "industry": str(cat).strip() or "Unknown",
            "city": city,
            "federal_state": state,
            "country": "Germany",
            "latitude": item.get("latitude"),
            "longitude": item.get("longitude"),
            "salary_min": s_min,
            "salary_max": s_max,
            "salary_average": s_avg,
            "salary_currency": "EUR",
            "salary_period": "Annual" if s_avg else "Unknown",
            "salary_raw_text": None,
            "employment_type": str(item.get("contract_time") or "Unknown").replace("_", " ").title(),
            "job_description": str(item.get("description") or "").strip(),
            "job_posting_date": posting_date,
            "collection_date": collection_date,
            "job_url": item.get("redirect_url"),
            "data_source": "Adzuna",
            "remote_hint": "Unknown",
            "contract_duration": str(item.get("contract_type") or "Unknown").replace("_", " ").title(),
            "is_sample_data": False,
        }

    def collect(self, roles: list[str] | None = None) -> list[dict[str, Any]]:
        if not self.is_configured:
            self.logger.info(
                "Adzuna skipped (ADZUNA_APP_ID / ADZUNA_APP_KEY not set in .env)."
            )
            return []

        collection_date = datetime.now(timezone.utc).date().isoformat()
        seen_ids: set[str] = set()
        records: list[dict[str, Any]] = []

        for role in roles or TARGET_JOB_ROLES:
            clean_query = role.replace(" - Data Analytics", "")
            for page in range(1, self.max_pages + 1):
                url = f"{self.BASE_URL}/{page}"
                params = {
                    "app_id": self.app_id,
                    "app_key": self.app_key,
                    "what": clean_query,
                    "results_per_page": self.results_per_page,
                    "content-type": "application/json",
                }
                payload = self.client.get_json(url, params=params)
                if not payload:
                    break
                results = payload.get("results") or []
                if not results:
                    break
                for item in results:
                    jid = str(item.get("id") or "")
                    if not jid or jid in seen_ids:
                        continue
                    seen_ids.add(jid)
                    records.append(self._normalize_item(item, role, collection_date))

        self.logger.info("Adzuna collected %d unique postings.", len(records))
        return records

    def close(self) -> None:
        self.client.close()
