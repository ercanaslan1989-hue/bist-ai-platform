from __future__ import annotations

import pytest
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from bist_database.models.instruments import FundDetail, Instrument, InstrumentType, StockDetail


@pytest.mark.asyncio
async def test_create_stock_instrument_with_detail(
    session_factory: async_sessionmaker[AsyncSession],
) -> None:
    async with session_factory() as session:
        instrument = Instrument(
            symbol="THYAO",
            name="Türk Hava Yolları",
            instrument_type=InstrumentType.STOCK,
        )
        session.add(instrument)
        await session.flush()

        session.add(
            StockDetail(instrument_id=instrument.id, sector_name="Ulaştırma", isin="TRETHYA00019")
        )
        await session.commit()

    async with session_factory() as verify_session:
        result = await verify_session.execute(
            select(Instrument).where(Instrument.symbol == "THYAO")
        )
        fetched = result.scalar_one()
        assert fetched.instrument_type == InstrumentType.STOCK
        assert fetched.is_active is True


@pytest.mark.asyncio
async def test_create_fund_instrument_with_detail(
    session_factory: async_sessionmaker[AsyncSession],
) -> None:
    async with session_factory() as session:
        instrument = Instrument(symbol="AFA", name="Örnek Fon", instrument_type=InstrumentType.FUND)
        session.add(instrument)
        await session.flush()

        session.add(
            FundDetail(
                instrument_id=instrument.id,
                fund_type="Hisse Senedi Fonu",
                management_company="Örnek Portföy Yönetimi",
            )
        )
        await session.commit()

    async with session_factory() as verify_session:
        result = await verify_session.execute(select(Instrument).where(Instrument.symbol == "AFA"))
        fetched = result.scalar_one()
        assert fetched.instrument_type == InstrumentType.FUND


@pytest.mark.asyncio
async def test_instrument_symbol_must_be_unique(
    session_factory: async_sessionmaker[AsyncSession],
) -> None:
    async with session_factory() as session:
        session.add(
            Instrument(symbol="GARAN", name="Garanti BBVA", instrument_type=InstrumentType.STOCK)
        )
        await session.commit()

    with pytest.raises(Exception):  # noqa: B017 - IntegrityError alt sınıfı diyalekte göre değişir
        async with session_factory() as session:
            session.add(
                Instrument(
                    symbol="GARAN", name="Mükerrer Kayıt", instrument_type=InstrumentType.STOCK
                )
            )
            await session.commit()


@pytest.mark.asyncio
async def test_instrument_repr_contains_symbol_and_type(
    session_factory: async_sessionmaker[AsyncSession],
) -> None:
    instrument = Instrument(symbol="ASELS", name="Aselsan", instrument_type=InstrumentType.STOCK)
    representation = repr(instrument)
    assert "ASELS" in representation
    assert "stock" in representation
