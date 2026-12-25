"""Shared HTTP session, retry logic, and polite rate limiting for collectors."""

from __future__ import annotations

import logging
import threading
import time
from typing import Any

import requests
from requests.adapters import HTTPAdapter
from urllib3.util.retry import Retry

from src.config import API_MAX_RETRIES, API_RATE_LIMIT_DELAY, API_REQUEST_TIMEOUT


class RateLimitedSession:
    """Thread-safe requests session with retries, backoff, and request spacing."""

    def __init__(
        self,
        headers: dict[str, str] | None = None,
        timeout: int = API_REQUEST_TIMEOUT,
        max_retries: int = API_MAX_RETRIES,
        min_delay: float = API_RATE_LIMIT_DELAY,
        logger: logging.Logger | None = None,
    ) -> None:
        self.timeout = timeout
        self.min_delay = max(0.0, min_delay)
        self.logger = logger or logging.getLogger(__name__)
        self._lock = threading.Lock()
        self._last_request_ts = 0.0

        self.session = requests.Session()
        default_headers = {
            "User-Agent": "GermanJobMarketAnalytics/1.0 (Portfolio Research Project; contact: local)",
            "Accept": "application/json",
        }
        if headers:
            default_headers.update(headers)
        self.session.headers.update(default_headers)

        retry_strategy = Retry(
            total=max_retries,
            backoff_factor=1.0,
            status_forcelist=[429, 500, 502, 503, 504],
            allowed_methods=["GET"],
            raise_on_status=False,
        )
        adapter = HTTPAdapter(max_retries=retry_strategy, pool_connections=8, pool_maxsize=8)
        self.session.mount("https://", adapter)
        self.session.mount("http://", adapter)

    def _wait_turn(self) -> None:
        if self.min_delay <= 0:
            return
        with self._lock:
            elapsed = time.monotonic() - self._last_request_ts
            if elapsed < self.min_delay:
                time.sleep(self.min_delay - elapsed)
            self._last_request_ts = time.monotonic()

    def get_json(
        self,
        url: str,
        params: dict[str, Any] | None = None,
        headers: dict[str, str] | None = None,
    ) -> dict[str, Any] | None:
        """Issue a GET request and return parsed JSON, or None on recoverable error."""
        self._wait_turn()
        try:
            response = self.session.get(
                url,
                params=params,
                headers=headers,
                timeout=self.timeout,
            )
            if response.status_code == 404:
                return None
            if response.status_code == 429:
                retry_after = int(response.headers.get("Retry-After", "5"))
                self.logger.warning("Rate limited (429) on %s; sleeping %ss", url, retry_after)
                time.sleep(min(retry_after, 30))
                response = self.session.get(url, params=params, headers=headers, timeout=self.timeout)
            response.raise_for_status()
            return response.json()
        except requests.RequestException as exc:
            self.logger.warning("Request failed for %s (%s): %s", url, params, exc)
            return None
        except ValueError as exc:
            self.logger.warning("Invalid JSON from %s: %s", url, exc)
            return None

    def close(self) -> None:
        self.session.close()
