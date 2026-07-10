"""Dependency Injection (DI) sağlayıcıları.

FastAPI'nin ``Depends()`` mekanizması ile kullanılan, test ortamında kolayca
override edilebilen bağımlılık fonksiyonları burada tanımlanır (bkz. Belge
02, madde 3). Health-check gibi altyapısal bağımlılıklar (DB engine, Redis
client) bilinçli olarak ayrı, override edilebilir fonksiyonlar olarak
sunulur; böylece testler gerçek PostgreSQL/Redis'e ihtiyaç duymadan sahte
(fake) implementasyonlarla çalışabilir.
"""

from __future__ import annotations

from redis.asyncio import Redis
from sqlalchemy.ext.asyncio import AsyncEngine

from bist_database.engine import dispose_engine, get_engine
from bist_shared.config import Settings, get_settings

_redis_client: Redis | None = None  # type: ignore[type-arg]


def get_db_engine() -> AsyncEngine:
    """Süreç genelinde paylaşılan async SQLAlchemy engine'ini döner."""
    return get_engine()


async def dispose_db_engine() -> None:
    """Uygulama kapanışında (``lifespan`` shutdown) çağrılır."""
    await dispose_engine()


def get_redis_client() -> Redis:  # type: ignore[type-arg]
    """Süreç genelinde paylaşılan (singleton) async Redis istemcisini döner."""
    global _redis_client
    if _redis_client is None:
        settings: Settings = get_settings()
        _redis_client = Redis.from_url(settings.redis_url, decode_responses=True)
    return _redis_client


async def close_redis_client() -> None:
    """Uygulama kapanışında Redis bağlantısını serbest bırakır."""
    global _redis_client
    if _redis_client is not None:
        await _redis_client.aclose()
        _redis_client = None


__all__ = [
    "get_db_engine",
    "dispose_db_engine",
    "get_redis_client",
    "close_redis_client",
]
