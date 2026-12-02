from collections.abc import Callable

import httpx
import pytest

from data_platform.sources.http import FetchError, PoliteClient


class FakeTime:
    """Deterministic clock: sleeping advances it instead of waiting."""

    def __init__(self) -> None:
        self.now = 0.0
        self.sleeps: list[float] = []

    def clock(self) -> float:
        return self.now

    def sleep(self, seconds: float) -> None:
        self.sleeps.append(seconds)
        self.now += seconds


def make_client(
    handler: Callable[[httpx.Request], httpx.Response], fake: FakeTime, **kwargs: float
) -> PoliteClient:
    return PoliteClient(
        transport=httpx.MockTransport(handler),
        sleep=fake.sleep,
        clock=fake.clock,
        **kwargs,  # type: ignore[arg-type]
    )


def test_returns_successful_response() -> None:
    client = make_client(lambda _: httpx.Response(200, content=b"ok"), FakeTime())

    assert client.get("https://example.test/a").content == b"ok"


def test_retries_temporary_errors_with_backoff() -> None:
    answers = iter([503, 503, 200])
    fake = FakeTime()
    # min_interval=0 isolates the backoff from the pause between requests.
    client = make_client(
        lambda _: httpx.Response(next(answers)), fake, backoff=1.0, min_interval=0.0
    )

    assert client.get("https://example.test/a").status_code == 200
    # Exponential backoff: 1s after the first failure, 2s after the second.
    assert fake.sleeps == [1.0, 2.0]


def test_gives_up_after_max_retries() -> None:
    calls: list[int] = []

    def handler(_: httpx.Request) -> httpx.Response:
        calls.append(1)
        return httpx.Response(503)

    client = make_client(handler, FakeTime(), max_retries=2)

    with pytest.raises(FetchError, match="after 3 attempts"):
        client.get("https://example.test/a")
    assert len(calls) == 3


def test_permanent_errors_are_not_retried() -> None:
    calls: list[int] = []

    def handler(_: httpx.Request) -> httpx.Response:
        calls.append(1)
        return httpx.Response(404)

    client = make_client(handler, FakeTime())

    with pytest.raises(FetchError, match="HTTP 404"):
        client.get("https://example.test/missing")
    assert len(calls) == 1


def test_network_errors_are_retried() -> None:
    attempts = iter([True, False])

    def handler(request: httpx.Request) -> httpx.Response:
        if next(attempts):
            raise httpx.ConnectError("boom", request=request)
        return httpx.Response(200)

    client = make_client(handler, FakeTime())

    assert client.get("https://example.test/a").status_code == 200


def test_waits_between_consecutive_requests() -> None:
    fake = FakeTime()
    client = make_client(lambda _: httpx.Response(200), fake, min_interval=2.0)

    client.get("https://example.test/a")
    client.get("https://example.test/b")

    assert fake.sleeps == [2.0]
