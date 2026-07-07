"""Enstrüman (instrument) modelleri.

Bkz. Belge 08, madde 3.3 (Denetim Belgesi 12 revizyonu — enstrüman
genelleştirmesi). ``Instrument`` tüm varlık sınıflarının (hisse senedi, fon,
endeks) ortak temsilidir; ``StockDetail``/``FundDetail`` bunun türe özgü
uzantılarıdır (1:1 ilişki).
"""

from __future__ import annotations

import enum
import uuid
from datetime import date

from sqlalchemy import Boolean, Date, Enum, ForeignKey, String, Uuid
from sqlalchemy.orm import Mapped, mapped_column, relationship

from bist_database.base import Base, TimestampMixin, UUIDPrimaryKeyMixin


class InstrumentType(str, enum.Enum):
    """Genişletilebilir enstrüman türü (bkz. Belge 08, madde 3.3)."""

    STOCK = "stock"
    FUND = "fund"
    INDEX = "index"


class Instrument(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    """Genel enstrüman kaydı (hisse senedi, TEFAS fonu, endeks vb.)."""

    __tablename__ = "instruments"

    symbol: Mapped[str] = mapped_column(String(32), unique=True, nullable=False, index=True)
    name: Mapped[str] = mapped_column(String(255), nullable=False)
    instrument_type: Mapped[InstrumentType] = mapped_column(
        Enum(InstrumentType, name="instrument_type"), nullable=False, index=True
    )
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    listed_at: Mapped[date | None] = mapped_column(Date, nullable=True)

    stock_detail: Mapped["StockDetail | None"] = relationship(
        back_populates="instrument", uselist=False, cascade="all, delete-orphan"
    )
    fund_detail: Mapped["FundDetail | None"] = relationship(
        back_populates="instrument", uselist=False, cascade="all, delete-orphan"
    )

    def __repr__(self) -> str:  # pragma: no cover - basit temsil
        return f"Instrument(symbol={self.symbol!r}, type={self.instrument_type.value})"


class StockDetail(Base):
    """Hisse senedine özgü uzantı (bkz. Belge 08, madde 3.3.1)."""

    __tablename__ = "stock_details"

    instrument_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("instruments.id", ondelete="CASCADE"), primary_key=True
    )
    sector_name: Mapped[str | None] = mapped_column(String(100), nullable=True)
    isin: Mapped[str | None] = mapped_column(String(12), nullable=True)

    instrument: Mapped[Instrument] = relationship(back_populates="stock_detail")


class FundDetail(Base):
    """TEFAS yatırım fonuna özgü uzantı (bkz. Belge 08, madde 3.3.2 — ileriye dönük)."""

    __tablename__ = "fund_details"

    instrument_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("instruments.id", ondelete="CASCADE"), primary_key=True
    )
    fund_type: Mapped[str | None] = mapped_column(String(100), nullable=True)
    management_company: Mapped[str | None] = mapped_column(String(255), nullable=True)

    instrument: Mapped[Instrument] = relationship(back_populates="fund_detail")


__all__ = ["InstrumentType", "Instrument", "StockDetail", "FundDetail"]
