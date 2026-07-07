"""Async SQLAlchemy engine oluşturma ve yaşam döngüsü yönetimi.

Tek bir engine singleton'ı süreç ömrü boyunca yeniden kullanılır (her istek
için yeni engine açmak pahalıdır ve connection pool'un işlevini boşa
çıkarır). Bkz. Belge 02, madde 7 ve Belge 01, madde 10 (PgBouncer notu).
"""

from __future__ import annotations

from sqlalchemy.ext.asyncio import AsyncEngine, create_async_engine

from bist_shared.config import get_settings

_engine: AsyncEngine | None = None


def create_engine_from_url(database_url: str, *, echo: bool = False) -> AsyncEngine:
    """Verilen bağlantı adresinden yeni, bağımsız bir async engine oluşturur.

    Testlerde (ör. SQLite ile) veya birden fazla veritabanına bağlanılması
    gereken özel senaryolarda singleton'ı atlamak için kullanılır.
    """
    return create_async_engine(
        database_url,
        echo=echo,
        pool_pre_ping=True,
        pool_size=10,
        max_overflow=20,
        pool_recycle=1800,
    )


def get_engine() -> AsyncEngine:
    """Uygulama ayarlarından türetilen, süreç genelinde paylaşılan engine'i döner."""
    global _engine
    if _engine is None:
        settings = get_settings()
        _engine = create_engine_from_url(settings.database_url, echo=False)
    return _engine


async def dispose_engine() -> None:
    """Mevcut singleton engine'i kapatır ve referansı sıfırlar.

    Uygulama kapanışında (``backend`` ``lifespan`` shutdown adımı) çağrılır;
    açık connection pool'un düzgün biçimde serbest bırakılmasını sağlar.
    """
    global _engine
    if _engine is not None:
        await _engine.dispose()
        _engine = None


__all__ = ["create_engine_from_url", "get_engine", "dispose_engine"]
