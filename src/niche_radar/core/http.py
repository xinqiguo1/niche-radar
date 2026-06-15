"""Rate-limited HTTP client with per-host throttling and backoff.

Ported from the original ``collectors/util.py``. The module-level ``_last_call``
global is gone: throttle state now lives on a ``RateLimiter`` instance so the client
is testable (inject a clock) and free of shared mutable state.
"""
from __future__ import annotations

import time
from typing import Callable, Optional

import requests

# Minimum seconds between requests to the same host. iTunes Search API is the
# tight one (~20 req/min official limit); Reddit RSS 429s aggressively on bursts.
DEFAULT_HOST_INTERVALS = {
    "itunes.apple.com": 3.2,
    "rss.marketingtools.apple.com": 1.0,
    "suggestqueries.google.com": 0.7,
    "apps.apple.com": 2.5,
    "www.reddit.com": 7.0,
}
DEFAULT_INTERVAL = 1.0

DEFAULT_UA = "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7)"


class RateLimiter:
    """Per-host minimum-interval throttle. Clock is injectable for tests."""

    def __init__(
        self,
        intervals: Optional[dict] = None,
        default: float = DEFAULT_INTERVAL,
        *,
        clock: Callable[[], float] = time.monotonic,
        sleep: Callable[[float], None] = time.sleep,
    ):
        self.intervals = dict(DEFAULT_HOST_INTERVALS if intervals is None else intervals)
        self.default = default
        self._clock = clock
        self._sleep = sleep
        self._last: dict[str, float] = {}

    def wait(self, host: str) -> None:
        interval = self.intervals.get(host, self.default)
        gap = interval - (self._clock() - self._last.get(host, 0.0))
        if gap > 0:
            self._sleep(gap)
        self._last[host] = self._clock()


def _host(url: str) -> str:
    return url.split("/")[2]


class HttpClient:
    """Throttled GET wrapper. Returns ``None`` on terminal failure so callers can
    skip an item instead of crashing — fragile free sources are expected to fail."""

    def __init__(
        self,
        *,
        limiter: Optional[RateLimiter] = None,
        user_agent: str = DEFAULT_UA,
        retries: int = 3,
        session: Optional[requests.Session] = None,
        sleep: Callable[[float], None] = time.sleep,
    ):
        self.limiter = limiter or RateLimiter()
        self.headers = {"User-Agent": user_agent}
        self.retries = retries
        self.session = session or requests.Session()
        self._sleep = sleep

    def _get(self, url: str, params: Optional[dict], timeout: int):
        host = _host(url)
        interval = self.limiter.intervals.get(host, self.limiter.default)
        for attempt in range(self.retries):
            self.limiter.wait(host)
            try:
                r = self.session.get(url, params=params, headers=self.headers, timeout=timeout)
                if r.status_code == 429 or r.status_code >= 500:
                    # Exponential backoff; Reddit needs a long floor on 429.
                    self._sleep(max(2 ** (attempt + 1) * interval, 1.0))
                    continue
                r.raise_for_status()
                # suggest endpoint omits charset; force utf-8 or non-Latin is mojibake.
                r.encoding = "utf-8"
                return r
            except requests.RequestException:
                if attempt == self.retries - 1:
                    return None
                self._sleep(2 ** (attempt + 1))
        return None

    def get_json(self, url: str, params: Optional[dict] = None, timeout: int = 20):
        r = self._get(url, params, timeout)
        if r is None:
            return None
        try:
            return r.json()
        except ValueError:
            return None

    def get_text(self, url: str, params: Optional[dict] = None, timeout: int = 30):
        r = self._get(url, params, timeout)
        return None if r is None else r.text
