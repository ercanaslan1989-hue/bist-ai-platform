"""``session_scope`` (Unit of Work) davranışının testleri: başarıda commit,
istisnada rollback yapılmalıdır (bkz. Belge 02, madde 7).
"""

from __future__ import annotations

import pytest
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncEngine, AsyncSession, async_sessionmaker
from sqlalchemy.orm import Mapped, mapped_column

from bist_database.base import Base
from bist_database.session import session_scope


class SampleCounterOrm(Base):
    __tablename__ = "sample_counters"

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    value: Mapped[int] = mapped_column(default=0)


class _BoomError(Exception):
    """Test amaçlı, kasıtlı olarak fırlatılan hata."""


@pytest.mark.asyncio
async def test_session_scope_commits_on_success(
    session_factory: async_sessionmaker[AsyncSession],
) -> None:
    async with session_scope(session_factory) as session:
        session.add(SampleCounterOrm(value=42))

    async with session_factory() as verify_session:
        result = await verify_session.execute(select(SampleCounterOrm))
        rows = result.scalars().all()

    assert len(rows) == 1
    assert rows[0].value == 42


@pytest.mark.asyncio
async def test_session_scope_rolls_back_on_exception(
    session_factory: async_sessionmaker[AsyncSession],
) -> None:
    with pytest.raises(_BoomError):
        async with session_scope(session_factory) as session:
            session.add(SampleCounterOrm(value=99))
            await session.flush()
            raise _BoomError("kasıtlı hata")

    async with session_factory() as verify_session:
        result = await verify_session.execute(select(SampleCounterOrm))
        rows = result.scalars().all()

    assert len(rows) == 0


@pytest.mark.asyncio
async def test_session_scope_yields_usable_session(
    session_factory: async_sessionmaker[AsyncSession],
) -> None:
    async with session_scope(session_factory) as session:
        assert isinstance(session, AsyncSession)


@pytest.mark.asyncio
async def test_sqlite_engine_fixture_is_async_engine(sqlite_engine: AsyncEngine) -> None:
    assert isinstance(sqlite_engine, AsyncEngine)
