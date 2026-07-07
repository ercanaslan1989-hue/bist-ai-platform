from __future__ import annotations

import uuid
from datetime import date, datetime, timezone

import pytest
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from bist_database.models.instruments import Instrument, InstrumentType
from bist_database.models.price_history import PriceHistory, RawTextItem, TextSourceType


async def _create_instrument(session: AsyncSession, symbol: str = "THYAO") -> uuid.UUID:
    instrument = Instrument(symbol=symbol, name="Test Enstrüman", instrument_type=InstrumentType.STOCK)
    session.add(instrument)
    await session.flush()
    return instrument.id


@pytest.mark.asyncio
async def test_create_price_history_record(
    session_factory: async_sessionmaker[AsyncSession],
) -> None:
    async with session_factory() as session:
        instrument_id = await _create_instrument(session)
        session.add(
            PriceHistory(
                instrument_id=instrument_id,
                trade_date=date(2026, 7, 1),
                open=100.0,
                high=105.0,
                low=98.0,
                close=102.0,
                volume=1_000_000,
                source="is_yatirim",
                created_at=datetime.now(timezone.utc),
            )
        )
        await session.commit()

    async with session_factory() as verify_session:
        result = await verify_session.execute(select(PriceHistory))
        rows = result.scalars().all()
        assert len(rows) == 1
        assert rows[0].close == pytest.approx(102.0)


@pytest.mark.asyncio
async def test_price_history_unique_constraint_prevents_duplicate(
    session_factory: async_sessionmaker[AsyncSession],
) -> None:
    async with session_factory() as session:
        instrument_id = await _create_instrument(session)
        session.add(
            PriceHistory(
                instrument_id=instrument_id,
                trade_date=date(2026, 7, 1),
                open=100.0,
                high=105.0,
                low=98.0,
                close=102.0,
                volume=1000,
                source="is_yatirim",
                created_at=datetime.now(timezone.utc),
            )
        )
        await session.commit()

    with pytest.raises(Exception):  # noqa: B017
        async with session_factory() as session:
            session.add(
                PriceHistory(
                    instrument_id=instrument_id,
                    trade_date=date(2026, 7, 1),
                    open=999.0,
                    high=999.0,
                    low=999.0,
                    close=999.0,
                    volume=1,
                    source="is_yatirim",
                    created_at=datetime.now(timezone.utc),
                )
            )
            await session.commit()


@pytest.mark.asyncio
async def test_raw_text_item_allows_null_instrument_id(
    session_factory: async_sessionmaker[AsyncSession],
) -> None:
    async with session_factory() as session:
        session.add(
            RawTextItem(
                id=uuid.uuid4(),
                instrument_id=None,
                source_type=TextSourceType.NEWS,
                source_name="Anadolu Ajansı",
                published_at=datetime.now(timezone.utc),
                raw_content="Genel piyasa haberi.",
                language="tr",
                created_at=datetime.now(timezone.utc),
            )
        )
        await session.commit()

    async with session_factory() as verify_session:
        result = await verify_session.execute(select(RawTextItem))
        row = result.scalar_one()
        assert row.instrument_id is None
        assert row.source_type == TextSourceType.NEWS


@pytest.mark.asyncio
async def test_raw_text_item_with_instrument_id(
    session_factory: async_sessionmaker[AsyncSession],
) -> None:
    async with session_factory() as session:
        instrument_id = await _create_instrument(session, symbol="KAP_TEST")
        session.add(
            RawTextItem(
                id=uuid.uuid4(),
                instrument_id=instrument_id,
                source_type=TextSourceType.KAP,
                source_name="KAP",
                published_at=datetime.now(timezone.utc),
                raw_content="Şirkete özel bildirim.",
                language="tr",
                created_at=datetime.now(timezone.utc),
            )
        )
        await session.commit()

    async with session_factory() as verify_session:
        result = await verify_session.execute(
            select(RawTextItem).where(RawTextItem.source_type == TextSourceType.KAP)
        )
        row = result.scalar_one()
        assert row.instrument_id == instrument_id
