"""Collector yanıtları için Redis tabanlı cache.

Aynı kaynak/parametre kombinasyonu için tekrar tekrar dış API çağrısı
yapılmasını önler (bkz. Belge 05 — hız sınırlama/nezaket ile birlikte
performans amaçlı ikinci bir katman).
"""

from __future__ import annotations

import hashlib
import json
from typing import Any, Protocol

from bist_shared.logging import get_logger

logger = get_logger(__name__)

#: Varsayılan cache geçerlilik süresi (saniye) — günlük veri toplama için
#: makul bir değer; kaynağa özel ihtiyaçlarda çağrı bazında override edilebilir.
DEFAULT_TTL_SECONDS = 3600


class ISimpleAsyncCache(Protocol):
    """``CollectorCache``'in ihtiyaç duyduğu minimal async Redis arayüzü."""

    async def get(self, key: str) -> str | bytes | None: ...

    async def set(self, key: str, value: str, ex: int | None = None) -> Any: ...


def build_cache_key(source_name: str, params: dict[str, Any]) -> str:
    """Kaynak adı + parametrelerden deterministik bir cache anahtarı üretir."""
    normalized = json.dumps(params, sort_keys=True, default=str)
    digest = hashlib.sha256(normalized.encode("utf-8")).hexdigest()[:32]
    return f"collectors:cache:{source_name}:{digest}"


class CollectorCache:
    """Redis üzerinde JSON serileştirilmiş collector yanıtlarını saklar."""

    def __init__(
        self, redis_client: ISimpleAsyncCache, *, ttl_seconds: int = DEFAULT_TTL_SECONDS
    ) -> None:
        self._redis = redis_client
        self._ttl_seconds = ttl_seconds

    async def get(self, source_name: str, params: dict[str, Any]) -> list[dict[str, Any]] | None:
        """Cache'de kayıt varsa deserialize edip döner, yoksa ``None`` döner."""
        key = build_cache_key(source_name, params)
        cached = await self._redis.get(key)
        if cached is None:
            return None
        try:
            value = cached.decode("utf-8") if isinstance(cached, bytes) else cached
            data: list[dict[str, Any]] = json.loads(value)
        except (json.JSONDecodeError, UnicodeDecodeError):
            logger.warning("cache_deserialize_failed", key=key)
            return None
        logger.info("cache_hit", source=source_name, key=key)
        return data

    async def set(
        self, source_name: str, params: dict[str, Any], records: list[dict[str, Any]]
    ) -> None:
        """Kayıtları JSON olarak serileştirip TTL ile cache'e yazar."""
        key = build_cache_key(source_name, params)
        payload = json.dumps(records, default=str)
        await self._redis.set(key, payload, ex=self._ttl_seconds)
        logger.info("cache_set", source=source_name, key=key, ttl_seconds=self._ttl_seconds)


__all__ = ["CollectorCache", "ISimpleAsyncCache", "build_cache_key", "DEFAULT_TTL_SECONDS"]
