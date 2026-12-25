"""Collector for the Bundesagentur für Arbeit Jobsuche REST API (pc/v6/jobs).

Uses the agency's public web-client key (`jobboerse-jobsuche`) against `/pc/v6/jobs`
and optionally fetches full job descriptions from `/pc/v4/jobdetails/{base64(refnr)}`.
Polite request spacing and retry logic are handled by `RateLimitedSession`.
"""

from __future__ import annotations

import base64
import logging
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import datetime, timezone
from typing import Any

from src.collectors.base import RateLimitedSession
from src.config import (
    API_MAX_WORKERS,
    BA_API_BASE_URL,
    BA_API_KEY,
    BA_FETCH_DETAILS,
    BA_MAX_PAGES_PER_QUERY,
    BA_PAGE_SIZE,
    BA_SEARCH_QUERIES,
)

# Map BA uppercase region tokens to canonical English federal state names
BA_REGION_MAP: dict[str, str] = {
    "BADEN_WUERTTEMBERG": "Baden-Württemberg",
    "BADEN-WUERTTEMBERG": "Baden-Württemberg",
    "BAYERN": "Bavaria",
    "BERLIN": "Berlin",
    "BRANDENBURG": "Brandenburg",
    "BREMEN": "Bremen",
    "HAMBURG": "Hamburg",
    "HESSEN": "Hesse",
    "NIEDERSACHSEN": "Lower Saxony",
    "MECKLENBURG_VORPOMMERN": "Mecklenburg-Western Pomerania",
    "MECKLENBURG-VORPOMMERN": "Mecklenburg-Western Pomerania",
    "NORDRHEIN_WESTFALEN": "North Rhine-Westphalia",
    "NORDRHEIN-WESTFALEN": "North Rhine-Westphalia",
    "RHEINLAND_PFALZ": "Rhineland-Palatinate",
    "RHEINLAND-PFALZ": "Rhineland-Palatinate",
    "SAARLAND": "Saarland",
    "SACHSEN": "Saxony",
    "SACHSEN_ANHALT": "Saxony-Anhalt",
    "SACHSEN-ANHALT": "Saxony-Anhalt",
    "SCHLESWIG_HOLSTEIN": "Schleswig-Holstein",
    "SCHLESWIG-HOLSTEIN": "Schleswig-Holstein",
    "THUERINGEN": "Thuringia",
}


class ArbeitsagenturCollector:
    """Collects German job postings from Bundesagentur für Arbeit."""

    def __init__(
        self,
        base_url: str = BA_API_BASE_URL,
        api_key: str = BA_API_KEY,
        page_size: int = BA_PAGE_SIZE,
        max_pages: int = BA_MAX_PAGES_PER_QUERY,
        fetch_details: bool = BA_FETCH_DETAILS,
        max_workers: int = API_MAX_WORKERS,
        max_detail_fetches: int = 800,
        logger: logging.Logger | None = None,
    ) -> None:
        self.base_url = base_url.rstrip("/")
        self.page_size = min(max(page_size, 10), 100)
        self.max_pages = max(1, max_pages)
        self.fetch_details = fetch_details
        self.max_workers = max(1, max_workers)
        self.max_detail_fetches = max(0, max_detail_fetches)
        self.logger = logger or logging.getLogger(__name__)
        self.client = RateLimitedSession(
            headers={"X-API-Key": api_key, "User-Agent": "Mozilla/5.0"},
            logger=self.logger,
        )

    def _search_page(
        self,
        query: str,
        page: int,
        angebotsart: int | None = None,
        wo: str | None = None,
    ) -> dict[str, Any] | None:
        params: dict[str, Any] = {
            "was": query,
            "page": page,
            "size": self.page_size,
        }
        if angebotsart is not None:
            params["angebotsart"] = angebotsart
        if wo:
            params["wo"] = wo
        return self.client.get_json(f"{self.base_url}/pc/v6/jobs", params=params)

    def _fetch_detail(self, refnr: str) -> dict[str, Any] | None:
        encoded = base64.b64encode(refnr.encode("utf-8")).decode("utf-8")
        return self.client.get_json(f"{self.base_url}/pc/v4/jobdetails/{encoded}")

    @staticmethod
    def _infer_employment_type(item: dict[str, Any]) -> str:
        art = str(item.get("stellenangebotsart") or "").upper()
        title = str(item.get("stellenangebotsTitel") or "").lower()
        if "werkstudent" in title or "working student" in title:
            return "Working Student"
        if "praktik" in title or "intern" in title or art == "PRAKTIKUM":
            return "Internship"
        if art == "AUSBILDUNG":
            return "Apprenticeship"
        if item.get("istGeringfuegigeBeschaeftigung"):
            return "Mini-Job"
        has_full = bool(item.get("arbeitszeitVollzeit"))
        has_part = any(
            bool(item.get(k))
            for k in (
                "arbeitszeitTeilzeitAbend",
                "arbeitszeitTeilzeitNachmittag",
                "arbeitszeitTeilzeitVormittag",
                "arbeitszeitTeilzeitFlexibel",
            )
        )
        if has_full and has_part:
            return "Full-time / Part-time"
        if has_full:
            return "Full-time"
        if has_part:
            return "Part-time"
        return "Unknown"

    def _normalize_item(
        self,
        item: dict[str, Any],
        default_role: str,
        collection_date: str,
        details: dict[str, Any] | None = None,
    ) -> dict[str, Any]:
        refnr = str(item.get("referenznummer") or "").strip()
        locations = item.get("stellenlokationen") or []
        loc0 = locations[0] if locations else {}
        addr = loc0.get("adresse") or {}

        region_raw = str(addr.get("region") or "").upper()
        state = BA_REGION_MAP.get(region_raw, region_raw.title() if region_raw else "Unknown")
        city = str(addr.get("ort") or "Unknown").strip() or "Unknown"

        description = ""
        industry = "Unknown"
        verguetung = str(item.get("verguetungsangabe") or "")
        if details:
            description = str(details.get("stellenangebotsBeschreibung") or "")
            industry = str(details.get("branche") or details.get("branchengruppe") or "Unknown")
            verguetung = str(details.get("verguetungsangabe") or verguetung)
            # Combine listed skills/traits when the API includes them
            berufe = details.get("alleBerufe") or []
            if berufe and not description:
                description = " ".join(str(b) for b in berufe)

        # Avoid fabricating salaries; preserve explicit BA text only when numeric range exists
        salary_raw = None if verguetung in {"", "KEINE_ANGABEN", "KEINE_ANGABE"} else verguetung
        remote_flag = "Remote / Hybrid (mentioned)" if item.get("homeofficemoeglich") else "Unknown"

        posting_date = (
            item.get("datumErsteVeroeffentlichung")
            or (item.get("veroeffentlichungszeitraum") or {}).get("von")
            or None
        )
        url = (
            item.get("externeURL")
            or (f"https://www.arbeitsagentur.de/jobsuche/jobdetail/{refnr}" if refnr else None)
        )

        # Keep BA's occupation label as lightweight description context when details aren't fetched
        if not description:
            fallback_parts = [
                str(item.get("stellenangebotsTitel") or ""),
                str(item.get("hauptberuf") or ""),
                " ".join(str(b) for b in (item.get("alleBerufe") or [])),
            ]
            if salary_raw:
                fallback_parts.append(f"Salary: {salary_raw}")
            description = " | ".join(p for p in fallback_parts if p)

        return {
            "job_id": f"BA_{refnr}" if refnr else "",
            "job_title": str(item.get("stellenangebotsTitel") or "").strip(),
            "query_role_hint": default_role,
            "company_name": str(item.get("firma") or "Unknown").strip() or "Unknown",
            "industry": industry.strip() if industry else "Unknown",
            "city": city,
            "federal_state": state,
            "country": "Germany",
            "latitude": loc0.get("breite"),
            "longitude": loc0.get("laenge"),
            "salary_min": None,
            "salary_max": None,
            "salary_average": None,
            "salary_currency": "EUR",
            "salary_period": "Unknown",
            "salary_raw_text": salary_raw,
            "employment_type": self._infer_employment_type(item),
            "job_description": description,
            "job_posting_date": posting_date,
            "collection_date": collection_date,
            "job_url": url,
            "data_source": "Bundesagentur für Arbeit",
            "remote_hint": remote_flag,
            "contract_duration": str(item.get("vertragsdauer") or "Unknown"),
            "is_sample_data": False,
        }

    def collect(
        self,
        queries: list[tuple[str, str]] | None = None,
        target_count: int = 8000,
    ) -> list[dict[str, Any]]:
        """Query BA across configured search terms and return deduplicated raw records."""
        search_terms = queries or BA_SEARCH_QUERIES
        collection_date = datetime.now(timezone.utc).date().isoformat()
        seen_refs: dict[str, tuple[dict[str, Any], str]] = {}

        # Include standard jobs and internships/working-student postings
        for term, role_hint in search_terms:
            if len(seen_refs) >= target_count:
                break
            self.logger.info("BA search: '%s' (role hint: %s)", term, role_hint)
            for page in range(1, self.max_pages + 1):
                payload = self._search_page(query=term, page=page)
                if not payload:
                    break
                items = payload.get("ergebnisliste") or []
                if not items:
                    break

                added = 0
                for item in items:
                    refnr = str(item.get("referenznummer") or "").strip()
                    if not refnr or refnr in seen_refs:
                        continue
                    seen_refs[refnr] = (item, role_hint)
                    added += 1

                max_results = int(payload.get("maxErgebnisse") or 0)
                if page * self.page_size >= max_results or added == 0 and len(items) < self.page_size:
                    break

            self.logger.info("BA cumulative unique refs: %d", len(seen_refs))

        # Optional enrichment with full job descriptions (capped for polite API usage)
        details_map: dict[str, dict[str, Any]] = {}
        if self.fetch_details and seen_refs and self.max_detail_fetches > 0:
            refs_to_fetch = list(seen_refs.keys())[: self.max_detail_fetches]
            self.logger.info(
                "Fetching full BA job descriptions for %d listings (workers=%d)...",
                len(refs_to_fetch),
                self.max_workers,
            )
            with ThreadPoolExecutor(max_workers=self.max_workers) as pool:
                future_map = {pool.submit(self._fetch_detail, ref): ref for ref in refs_to_fetch}
                done_count = 0
                for fut in as_completed(future_map):
                    ref = future_map[fut]
                    try:
                        res = fut.result()
                        if res:
                            details_map[ref] = res
                    except Exception as exc:  # noqa: BLE001
                        self.logger.debug("Detail fetch error for %s: %s", ref, exc)
                    done_count += 1
                    if done_count % 200 == 0:
                        self.logger.info("BA detail progress: %d/%d", done_count, len(refs_to_fetch))

        records = [
            self._normalize_item(item, role_hint, collection_date, details_map.get(refnr))
            for refnr, (item, role_hint) in seen_refs.items()
        ]
        self.logger.info(
            "Collected %d unique BA jobs (%d with full descriptions).",
            len(records),
            len(details_map),
        )
        return records

    def close(self) -> None:
        self.client.close()
