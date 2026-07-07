"""SQLAlchemy 2.0 declarative Base ve tüm domain modellerinin paylaştığı
ortak mixin sınıfları.

Kural (Belge 02, madde 7.1): Bu modüldeki sınıflar **kalıcılık detayıdır**;
Domain katmanı (backend'in ``domain/`` alt klasörleri) bu sınıfları asla
doğrudan import etmez, yalnızca repository implementasyonları eder.
"""

from __future__ import annotations

import uuid
from datetime import datetime

from sqlalchemy import DateTime, Uuid, func
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column


class Base(DeclarativeBase):
    """Tüm ORM modellerinin türediği temel sınıf."""


class UUIDPrimaryKeyMixin:
    """UUID birincil anahtar mixin'i.

    ``sqlalchemy.Uuid`` (SQLAlchemy 2.0) veritabanı diyalektinden bağımsızdır:
    PostgreSQL'de native ``UUID`` tipine, SQLite gibi test ortamlarında ise
    uyumlu bir temsile derlenir. Bu, Faz 1 denetiminde (Belge 12, madde 4)
    PK stratejisi için verilen gerekçeyle tutarlıdır — düşük/orta hacimli,
    dışa açık entity'ler UUID kullanır.
    """

    id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True), primary_key=True, default=uuid.uuid4
    )


class TimestampMixin:
    """``created_at`` / ``updated_at`` alanlarını otomatik yöneten mixin."""

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        onupdate=func.now(),
        nullable=False,
    )


__all__ = ["Base", "UUIDPrimaryKeyMixin", "TimestampMixin"]
