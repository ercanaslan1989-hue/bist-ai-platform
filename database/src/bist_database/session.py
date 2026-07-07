"""Async SQLAlchemy session yönetimi (session factory + Unit of Work).

Bkz. Belge 02, madde 7 — Unit of Work deseni ile transaction sınırları açıkça
yönetilir: ``session_scope()`` başarıda commit, hatada rollback yapar.
"""

from __future__ import annotations

from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from sqlalchemy.ext.asyncio import AsyncEngine, AsyncSession, async_sessionmaker

from bist_database.engine import get_engine

_session_factory: async_sessionmaker[AsyncSession] | None = None


def create_session_factory(engine: AsyncEngine) -> async_sessionmaker[AsyncSession]:
    """Verilen engine'e bağlı yeni bir session factory oluşturur.

    ``expire_on_commit=False``: commit sonrası nesnelerin öznitelikleri
    hemen erişilebilir kalır (API yanıtı serileştirilirken ekstra sorgu
    tetiklenmesini önler).
    """
    return async_sessionmaker(bind=engine, expire_on_commit=False, autoflush=False)


def get_session_factory() -> async_sessionmaker[AsyncSession]:
    """Süreç genelinde paylaşılan (singleton) session factory'yi döner."""
    global _session_factory
    if _session_factory is None:
        _session_factory = create_session_factory(get_engine())
    return _session_factory


def reset_session_factory() -> None:
    """Singleton'ı sıfırlar (testlerde veya engine değiştiğinde kullanılır)."""
    global _session_factory
    _session_factory = None


@asynccontextmanager
async def session_scope(
    factory: async_sessionmaker[AsyncSession] | None = None,
) -> AsyncIterator[AsyncSession]:
    """Unit of Work: blok başarıyla biterse commit, istisna oluşursa rollback yapar.

    Örnek:
        async with session_scope() as session:
            await session.execute(...)
    """
    session_factory = factory or get_session_factory()
    async with session_factory() as session:
        try:
            yield session
            await session.commit()
        except Exception:
            await session.rollback()
            raise


async def get_db_session() -> AsyncIterator[AsyncSession]:
    """FastAPI ``Depends()`` ile kullanılacak async generator dependency'si."""
    async with session_scope() as session:
        yield session


__all__ = [
    "create_session_factory",
    "get_session_factory",
    "reset_session_factory",
    "session_scope",
    "get_db_session",
]
