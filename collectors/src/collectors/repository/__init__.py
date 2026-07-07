"""Collectors DB yazma (upsert) katmanı.

Bkz. Belge 05, madde 3 ve 9 (idempotent upsert). PostgreSQL'in
``INSERT ... ON CONFLICT DO UPDATE`` (upsert) özelliği kullanılır; aynı
toplama işleminin birden fazla kez çalıştırılması veri tekrarına yol açmaz.
"""

from __future__ import annotations

import uuid
from datetime import datetime, timezone
from typing import Any

from sqlalchemy import select
from sqlalchemy.dialects.postgresql import insert as pg_insert
from sqlalchemy.ext.asyncio import AsyncSession

from bist_database.models.instruments import Instrument, InstrumentType
from bist_database.models.price_history import PriceHistory, RawTextItem


class InstrumentLookupError(Exception):
    """Sembol için kayıtlı bir ``Instrument`` bulunamadığında fırlatılır."""

    def __init__(self, symbol: str) -> None:
        self.symbol = symbol
        super().__init__(f"Sembol için enstrüman kaydı bulunamadı: {symbol!r}")


class PriceHistoryRepository:
    """``price_history`` tablosuna idempotent (upsert) yazım yapar."""

    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def get_instrument_id_by_symbol(self, symbol: str) -> uuid.UUID:
        """Sembole karşılık gelen enstrüman ID'sini döner.

        Bulunamazsa ``InstrumentLookupError`` fırlatır (collector,
        enstrümanı önceden kaydetmeden fiyat verisi yazamaz — bu, referans
        bütünlüğünü uygulama katmanında da garanti eder).
        """
        stmt = select(Instrument.id).where(Instrument.symbol == symbol)
        result = await self._session.execute(stmt)
        instrument_id = result.scalar_one_or_none()
        if instrument_id is None:
            raise InstrumentLookupError(symbol)
        return instrument_id

    async def upsert_price_bars(self, bars: list[dict[str, Any]]) -> int:
        """Bir grup normalize edilmiş OHLCV kaydını idempotent biçimde yazar.

        Her kayıt ``symbol`` alanı içermelidir; enstrüman ID'sine bu
        üzerinden çözümlenir. ``(instrument_id, trade_date)`` çakışmasında
        mevcut kayıt güncellenir (upsert).

        Returns:
            Yazılan (insert veya update edilen) kayıt sayısı.
        """
        if not bars:
            return 0

        symbol_to_id: dict[str, uuid.UUID] = {}
        rows: list[dict[str, Any]] = []
        now = datetime.now(timezone.utc)

        for bar in bars:
            symbol = bar["symbol"]
            if symbol not in symbol_to_id:
                symbol_to_id[symbol] = await self.get_instrument_id_by_symbol(symbol)
            rows.append(
                {
                    "instrument_id": symbol_to_id[symbol],
                    "trade_date": bar["trade_date"],
                    "open": bar["open"],
                    "high": bar["high"],
                    "low": bar["low"],
                    "close": bar["close"],
                    "volume": bar["volume"],
                    "source": bar["source"],
                    "created_at": now,
                }
            )

        stmt = pg_insert(PriceHistory).values(rows)
        stmt = stmt.on_conflict_do_update(
            index_elements=["instrument_id", "trade_date"],
            set_={
                "open": stmt.excluded.open,
                "high": stmt.excluded.high,
                "low": stmt.excluded.low,
                "close": stmt.excluded.close,
                "volume": stmt.excluded.volume,
                "source": stmt.excluded.source,
            },
        )
        await self._session.execute(stmt)
        await self._session.flush()
        return len(rows)


class RawTextItemRepository:
    """``raw_text_items`` tablosuna yazım yapar (KAP/haber/sosyal medya)."""

    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def resolve_optional_instrument_id(self, symbol: str | None) -> uuid.UUID | None:
        """Sembol verilmişse enstrüman ID'sini çözer; verilmemişse ``None`` döner.

        Genel piyasa haberleri gibi belirli bir enstrümanla ilişkili olmayan
        kayıtlar için ``instrument_id`` NULL bırakılabilir (bkz. Belge 08,
        madde 3.6.1).
        """
        if symbol is None:
            return None
        stmt = select(Instrument.id).where(Instrument.symbol == symbol)
        result = await self._session.execute(stmt)
        return result.scalar_one_or_none()

    async def add_text_items(self, items: list[dict[str, Any]]) -> int:
        """Bir grup normalize edilmiş metin kaydını ekler (append-only)."""
        if not items:
            return 0

        now = datetime.now(timezone.utc)
        for item in items:
            instrument_id = await self.resolve_optional_instrument_id(item.get("symbol"))
            self._session.add(
                RawTextItem(
                    id=uuid.uuid4(),
                    instrument_id=instrument_id,
                    source_type=item["source_type"],
                    source_name=item["source_name"],
                    published_at=item["published_at"],
                    raw_content=item["raw_content"],
                    language=item.get("language", "tr"),
                    created_at=now,
                )
            )
        await self._session.flush()
        return len(items)


__all__ = ["InstrumentLookupError", "PriceHistoryRepository", "RawTextItemRepository"]
