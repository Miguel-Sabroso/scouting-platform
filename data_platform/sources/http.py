"""A small HTTP client that is polite to the sites we download from.

- Waits a minimum interval between requests (never hammers a server).
- Retries temporary failures (timeouts, 429, 5xx) with exponential backoff.
- Fails fast on permanent errors (404, 403...): retrying them is pointless.
"""

import time
from collections.abc import Callable
from types import TracebackType
from typing import Self

import httpx

DEFAULT_USER_AGENT = "scouting-platform/0.1 (personal research project)"
RETRYABLE_STATUS = frozenset({429, 500, 502, 503, 504})


class FetchError(Exception):
    """A download failed and will not be retried."""


class PoliteClient:
    """Synchronous HTTP client with rate limiting and retries."""

    def __init__(
        self,
        *,
        min_interval: float = 2.0,
        max_retries: int = 3,
        backoff: float = 2.0,
        timeout: float = 30.0,
        transport: httpx.BaseTransport | None = None,
        sleep: Callable[[float], None] = time.sleep,
        clock: Callable[[], float] = time.monotonic,
    ) -> None:
        self._min_interval = min_interval
        self._max_retries = max_retries
        self._backoff = backoff
        self._sleep = sleep
        self._clock = clock
        self._last_request: float | None = None
        self._client = httpx.Client(
            timeout=timeout,
            transport=transport,
            headers={"User-Agent": DEFAULT_USER_AGENT},
            follow_redirects=True,
        )

    def get(self, url: str) -> httpx.Response:
        """GET `url`, retrying temporary failures. Raises FetchError otherwise."""
        last_problem = ""
        for attempt in range(self._max_retries + 1):
            self._wait_turn()
            try:
                response = self._client.get(url)
            except httpx.TransportError as exc:
                last_problem = f"{type(exc).__name__}: {exc}"
            else:
                if response.status_code in RETRYABLE_STATUS:
                    last_problem = f"HTTP {response.status_code}"
                elif response.is_error:
                    raise FetchError(f"HTTP {response.status_code} for {url}")
                else:
                    return response
            if attempt < self._max_retries:
                self._sleep(self._backoff * 2**attempt)
        raise FetchError(
            f"Giving up on {url} after {self._max_retries + 1} attempts: {last_problem}"
        )

    def _wait_turn(self) -> None:
        if self._last_request is not None:
            elapsed = self._clock() - self._last_request
            if elapsed < self._min_interval:
                self._sleep(self._min_interval - elapsed)
        self._last_request = self._clock()

    def close(self) -> None:
        self._client.close()

    def __enter__(self) -> Self:
        return self

    def __exit__(
        self,
        exc_type: type[BaseException] | None,
        exc: BaseException | None,
        tb: TracebackType | None,
    ) -> None:
        self.close()
