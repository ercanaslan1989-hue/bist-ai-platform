from __future__ import annotations

import pytest

from collectors.retry import AsyncRateLimiter, MaxRetriesExceededError, async_retry


@pytest.mark.asyncio
async def test_async_retry_succeeds_on_first_try() -> None:
    call_count = 0

    @async_retry(max_attempts=3, base_delay_seconds=0.01)
    async def flaky() -> str:
        nonlocal call_count
        call_count += 1
        return "ok"

    result = await flaky()

    assert result == "ok"
    assert call_count == 1


@pytest.mark.asyncio
async def test_async_retry_succeeds_after_failures() -> None:
    call_count = 0

    @async_retry(max_attempts=3, base_delay_seconds=0.01)
    async def flaky() -> str:
        nonlocal call_count
        call_count += 1
        if call_count < 3:
            raise ConnectionError("geçici hata")
        return "ok"

    result = await flaky()

    assert result == "ok"
    assert call_count == 3


@pytest.mark.asyncio
async def test_async_retry_raises_after_max_attempts() -> None:
    call_count = 0

    @async_retry(max_attempts=2, base_delay_seconds=0.01)
    async def always_fails() -> str:
        nonlocal call_count
        call_count += 1
        raise ConnectionError("kalıcı hata")

    with pytest.raises(MaxRetriesExceededError) as exc_info:
        await always_fails()

    assert call_count == 2
    assert exc_info.value.attempts == 2


@pytest.mark.asyncio
async def test_async_retry_only_catches_specified_exceptions() -> None:
    @async_retry(max_attempts=3, base_delay_seconds=0.01, retry_on=(ConnectionError,))
    async def raises_value_error() -> None:
        raise ValueError("bu yeniden denenmemeli")

    with pytest.raises(ValueError):
        await raises_value_error()


@pytest.mark.asyncio
async def test_async_retry_can_reraise_last_error_on_exhaustion() -> None:
    call_count = 0

    @async_retry(max_attempts=2, base_delay_seconds=0.01, raise_last_error_on_exhaustion=True)
    async def always_fails() -> str:
        nonlocal call_count
        call_count += 1
        raise ConnectionError("kalıcı hata")

    with pytest.raises(ConnectionError, match="kalıcı hata"):
        await always_fails()

    assert call_count == 2


@pytest.mark.asyncio
async def test_rate_limiter_allows_sequential_calls() -> None:
    limiter = AsyncRateLimiter(max_concurrent=2, min_interval_seconds=0.01)

    async with limiter:
        pass
    async with limiter:
        pass


def test_rate_limiter_rejects_invalid_config() -> None:
    with pytest.raises(ValueError):
        AsyncRateLimiter(max_concurrent=0)
    with pytest.raises(ValueError):
        AsyncRateLimiter(min_interval_seconds=-1)
