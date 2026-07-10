"""Fiyat geçmişi ve yapısal olmayan (metin) veri modelleri.

Bkz. Belge 08, madde 3.5, 3.6.1.
"""

from __future__ import annotations

import enum
import uuid
from datetime import date, datetime

from sqlalchemy import (
    Date,
    DateTime,
    Enum,
    ForeignKey,
    Numeric,
    String,
    Text,
    UniqueConstraint,
    Uuid,
)
from sqlalchemy.orm import Mapped, mapped_column

from bist_database.base import Base


class PriceHistory(Base):
    """Günlük OHLCV (Açılış/Yüksek/Düşük/Kapanış/Hacim) kaydı."""

    __tablename__ = "price_history"
    __table_args__ = (
        UniqueConstraint("instrument_id", "trade_date", name="uq_price_history_instrument_date"),
    )

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    instrument_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("instruments.id", ondelete="CASCADE"), index=True
    )
    trade_date: Mapped[date] = mapped_column(Date, nullable=False, index=True)
    open: Mapped[float] = mapped_column(Numeric(18, 4), nullable=False)
    high: Mapped[float] = mapped_column(Numeric(18, 4), nullable=False)
    low: Mapped[float] = mapped_column(Numeric(18, 4), nullable=False)
    close: Mapped[float] = mapped_column(Numeric(18, 4), nullable=False)
    volume: Mapped[int] = mapped_column(nullable=False)
    source: Mapped[str] = mapped_column(String(50), nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)

    def __repr__(self) -> str:  # pragma: no cover
        return f"PriceHistory(instrument_id={self.instrument_id}, trade_date={self.trade_date})"


class TextSourceType(str, enum.Enum):
    """Metin kaynağı türü (bkz. Belge 08, madde 3.6.1)."""

    KAP = "kap"
    NEWS = "news"
    SOCIAL_MEDIA = "social_media"


class RawTextItem(Base):
    """Haber/KAP bildirimi/sosyal medya gönderisi gibi yapısal olmayan veri."""

    __tablename__ = "raw_text_items"

    id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=uuid.uuid4)
    instrument_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("instruments.id", ondelete="SET NULL"), nullable=True
    )
    source_type: Mapped[TextSourceType] = mapped_column(
        Enum(TextSourceType, name="text_source_type"), nullable=False, index=True
    )
    source_name: Mapped[str] = mapped_column(String(100), nullable=False)
    published_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, index=True
    )
    raw_content: Mapped[str] = mapped_column(Text, nullable=False)
    language: Mapped[str] = mapped_column(String(10), default="tr", nullable=False)
    processed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)

    def __repr__(self) -> str:  # pragma: no cover
        return (
            f"RawTextItem(source_type={self.source_type.value}, source_name={self.source_name!r})"
        )


__all__ = ["PriceHistory", "TextSourceType", "RawTextItem"]
