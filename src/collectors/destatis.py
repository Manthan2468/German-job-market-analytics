"""Macroeconomic context fetcher for Destatis GENESIS-Online REST API.

Pulls reference metadata / status from Germany's Federal Statistical Office
(Data Licence Germany - Attribution 2.0). Never mixes macro counts with
individual job posting rows; saves macro snapshots to `data/raw/destatis_*.json`.
"""

from __future__ import annotations

import json
import logging
from typing import Any

from src.collectors.base import RateLimitedSession
from src.config import DESTATIS_API_BASE_URL, DESTATIS_PASSWORD, DESTATIS_USERNAME, RAW_DIR


class DestatisCollector:
    """Queries Destatis GENESIS-Online for German labor-market context metadata."""

    def __init__(
        self,
        base_url: str = DESTATIS_API_BASE_URL,
        username: str = DESTATIS_USERNAME,
        password: str = DESTATIS_PASSWORD,
        logger: logging.Logger | None = None,
    ) -> None:
        self.base_url = base_url.rstrip("/")
        self.username = username
        self.password = password
        self.logger = logger or logging.getLogger(__name__)
        self.client = RateLimitedSession(min_delay=0.5, logger=self.logger)

    def fetch_employment_tables_catalogue(self, search_term: str = "Erwerbstätige") -> dict[str, Any] | None:
        params: dict[str, Any] = {
            "selection": f"{search_term}*",
            "pagelength": 25,
            "language": "en",
        }
        if self.username and self.password:
            params["username"] = self.username
            params["password"] = self.password
        payload = self.client.get_json(f"{self.base_url}/catalogue/tables", params=params)
        if payload:
            out_path = RAW_DIR / "destatis_employment_catalogue.json"
            out_path.write_text(json.dumps(payload, indent=2, ensure_ascii=False), encoding="utf-8")
            self.logger.info("Saved Destatis catalogue metadata to %s", out_path)
        return payload

    def close(self) -> None:
        self.client.close()
