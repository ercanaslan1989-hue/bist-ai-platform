"""``bist_database`` testleri için ortak pytest fixture'ları.

Üretimde PostgreSQL/asyncpg kullanılır; ancak generic altyapı kodunun
(engine/session/repository) SQLAlchemy diyalektinden bağımsız çalıştığını
doğrulamak için testlerde hafif bir SQLite + ``aiosqlite`` in-memory
veritabanı kullanılır (bkz. ``bist_database.base.UUIDPrimaryKeyMixin``
docstring'i — ``sqlalchemy.Uuid`` tipi bunun için kasıtlı olarak
diyalektten bağımsız seçilmiştir). Gerçek PostgreSQL'e karşı entegrasyon
testleri, kök ``tests/integration`` altında (Faz 3+) ayrıca yer alacaktır.
"""

from __future__ import annotations

from collections.abc import AsyncIterator

import pytest_asyncio
from sqlalchemy.ext.asyncio import (
    AsyncEngine,
    AsyncSession,
    async_sessionmaker,
    create_async_engine,
)
from sqlalchemy.pool import StaticPool

from bist_database.base import Base
from bist_database.session import create_session_factory


@pytest_asyncio.fixture
async def sqlite_engine() -> AsyncIterator[AsyncEngine]:
    """Her test için izole, bellek içi bir SQLite engine'i oluşturur."""
    engine = create_async_engine(
        "sqlite+aiosqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)

    yield engine

    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.drop_all)
    await engine.dispose()


@pytest_asyncio.fixture
def session_factory(sqlite_engine: AsyncEngine) -> async_sessionmaker[AsyncSession]:
    return create_session_factory(sqlite_engine)


@pytest_asyncio.fixture
async def db_session(
    session_factory: async_sessionmaker[AsyncSession],
) -> AsyncIterator[AsyncSession]:
    async with session_factory() as session:
        yield session
