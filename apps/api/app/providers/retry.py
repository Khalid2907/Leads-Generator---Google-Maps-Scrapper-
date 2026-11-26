"""Async retry with exponential backoff + full jitter, and token-bucket rate limiter."""

from __future__ import annotations

import asyncio
import random
import time
from collections.abc import Awaitable, Callable

from app.core.errors import ProviderError, ProviderRateLimitError


def parse_retry_after_seconds(header_value: str | None) -> float | None:
    if not header_value:
        return None
    try:
        seconds = float(header_value.strip())
    except ValueError:
        return None
    return max(0.0, min(60.0, seconds))


async def retry_with_backoff[T](
    operation: Callable[[], Awaitable[T]],
    *,
    max_attempts: int = 4,
    base_delay_s: float = 0.4,
    max_delay_s: float = 15.0,
    sleep_fn: Callable[[float], Awaitable[None]] = asyncio.sleep,
) -> T:
    """Execute ``operation`` retrying only when :class:`ProviderError` has ``retryable=True``."""
    attempt = 0
    while True:
        attempt += 1
        try:
            return await operation()
        except ProviderError as exc:
            if not exc.retryable or attempt >= max_attempts:
                raise
            retry_after: float | None = None
            if isinstance(exc, ProviderRateLimitError) and exc.details:
                raw_ra = exc.details.get("retry_after_s")
                if isinstance(raw_ra, int | float):
                    retry_after = float(raw_ra)
            exp_cap = min(max_delay_s, base_delay_s * (2 ** (attempt - 1)))
            delay = retry_after if retry_after is not None else random.uniform(base_delay_s * 0.5, exp_cap)  # noqa: S311
            await sleep_fn(delay)


class AsyncTokenBucket:
    """In-process async token-bucket rate limiter (interface ready for Redis swap in Phase 2)."""

    def __init__(self, rate_per_second: float, capacity: float | None = None) -> None:
        if rate_per_second <= 0:
            raise ValueError("rate_per_second must be positive")
        self.rate = rate_per_second
        self.capacity = capacity if capacity is not None else max(1.0, rate_per_second)
        self._tokens = self.capacity
        self._updated_at = time.monotonic()
        self._lock = asyncio.Lock()

    async def acquire(self, tokens: float = 1.0) -> float:
        """Acquire ``tokens`` and return the wait duration in seconds."""
        async with self._lock:
            now = time.monotonic()
            elapsed = max(0.0, now - self._updated_at)
            self._tokens = min(self.capacity, self._tokens + elapsed * self.rate)
            self._updated_at = now
            if self._tokens >= tokens:
                self._tokens -= tokens
                return 0.0
            deficit = tokens - self._tokens
            wait_s = deficit / self.rate
            self._tokens = 0.0
            self._updated_at = now + wait_s
        await asyncio.sleep(wait_s)
        return wait_s
