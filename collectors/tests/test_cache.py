from __future__ import annotations

import pytest

from collectors.cache import CollectorCache, build_cache_key


class FakeRedis:
    """``ISimpleAsyncCache`` protokolünü taklit eden bellek içi sahte Redis."""

    def __init__(self) -> None:
        self._store: dict[str, str] = {}

    async def get(self, key: str) -> str | None:
        return self._store.get(key)

    async def set(self, key: str, value: str, ex: int | None = None) -> None:
        self._store[key] = value


def test_build_cache_key_is_deterministic() -> None:
    key1 = build_cache_key("is_yatirim", {"symbol": "THYAO", "start": "2026-07-01"})
    key2 = build_cache_key("is_yatirim", {"symbol": "THYAO", "start": "2026-07-01"})
    assert key1 == key2


def test_build_cache_key_differs_by_params() -> None:
    key1 = build_cache_key("is_yatirim", {"symbol": "THYAO"})
    key2 = build_cache_key("is_yatirim", {"symbol": "GARAN"})
    assert key1 != key2


def test_build_cache_key_order_independent() -> None:
    key1 = build_cache_key("is_yatirim", {"a": 1, "b": 2})
    key2 = build_cache_key("is_yatirim", {"b": 2, "a": 1})
    assert key1 == key2


@pytest.mark.asyncio
async def test_cache_miss_returns_none() -> None:
    cache = CollectorCache(FakeRedis())
    result = await cache.get("is_yatirim", {"symbol": "THYAO"})
    assert result is None


@pytest.mark.asyncio
async def test_cache_set_then_get_returns_data() -> None:
    cache = CollectorCache(FakeRedis())
    records = [{"symbol": "THYAO", "close": 288.75}]

    await cache.set("is_yatirim", {"symbol": "THYAO"}, records)
    result = await cache.get("is_yatirim", {"symbol": "THYAO"})

    assert result == records


@pytest.mark.asyncio
async def test_cache_different_params_are_isolated() -> None:
    cache = CollectorCache(FakeRedis())
    await cache.set("is_yatirim", {"symbol": "THYAO"}, [{"symbol": "THYAO"}])

    result = await cache.get("is_yatirim", {"symbol": "GARAN"})

    assert result is None
