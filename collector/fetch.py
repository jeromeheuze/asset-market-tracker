"""Polite fetcher: rate limit with jitter, exponential backoff, on-disk cache."""
import hashlib
import random
import time
from pathlib import Path

import httpx


class Blocked(Exception):
    """403/captcha-style block. Stop and report; never work around it."""


class Fetcher:
    def __init__(self, client: httpx.Client, cache_dir: Path, run_date: str,
                 min_interval: float = 2.0, jitter: float = 1.0, max_retries: int = 4,
                 sleep=time.sleep, clock=time.monotonic):
        self.client = client
        self.cache_dir = Path(cache_dir) / run_date
        self.min_interval = min_interval
        self.jitter = jitter
        self.max_retries = max_retries
        self._sleep = sleep
        self._clock = clock
        self._last = None
        self.requests_made = 0

    def _cache_path(self, url: str) -> Path:
        slug = "".join(c if c.isalnum() else "_" for c in url.split("://", 1)[-1])[:80]
        return self.cache_dir / f"{slug}-{hashlib.sha1(url.encode()).hexdigest()[:8]}.html"

    def _throttle(self):
        if self._last is not None:
            wait = self.min_interval + random.uniform(0, self.jitter) - (self._clock() - self._last)
            if wait > 0:
                self._sleep(wait)

    def get(self, url: str) -> str:
        path = self._cache_path(url)
        if path.exists():
            return path.read_text(encoding="utf-8")
        for attempt in range(self.max_retries + 1):
            self._throttle()
            resp = self.client.get(url)
            self._last = self._clock()
            self.requests_made += 1
            if resp.status_code == 200:
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_text(resp.text, encoding="utf-8")
                return resp.text
            if resp.status_code in (401, 403):
                raise Blocked(f"{resp.status_code} for {url}: blocked, stopping")
            if resp.status_code == 429 or resp.status_code >= 500:
                if attempt == self.max_retries:
                    break
                retry_after = resp.headers.get("Retry-After", "")
                delay = float(retry_after) if retry_after.isdigit() else 2 ** (attempt + 2)
                self._sleep(delay)
                continue
            raise RuntimeError(f"unexpected status {resp.status_code} for {url}")
        raise RuntimeError(f"giving up on {url} after {self.max_retries + 1} attempts")
