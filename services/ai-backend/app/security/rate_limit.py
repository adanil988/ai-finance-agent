"""Sliding-window in-memory rate limiter for abuse protection (FAZ 10/14)."""

import time
from collections import deque


class InMemoryRateLimiter:
    """Thread-safe-enough single-process sliding-window rate limiter."""

    def __init__(self) -> None:
        self._hits: dict[str, deque[float]] = {}

    def check(self, key: str, *, limit: int, window_seconds: int = 60) -> tuple[bool, int]:
        """Return ``(allowed, retry_after_seconds)``."""
        now = time.monotonic()
        cutoff = now - window_seconds
        bucket = self._hits.setdefault(key, deque())
        while bucket and bucket[0] <= cutoff:
            bucket.popleft()
        if len(bucket) >= limit:
            retry_after = max(1, int(bucket[0] + window_seconds - now))
            return False, retry_after
        bucket.append(now)
        return True, 0

    def reset(self) -> None:
        """Clear all recorded hits (for test isolation)."""
        self._hits.clear()
