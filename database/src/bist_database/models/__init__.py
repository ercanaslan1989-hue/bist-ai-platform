"""Somut SQLAlchemy domain modelleri.

Bkz. Belge 08. Faz 3 kapsamında ``instruments`` (enstrüman genelleştirmesi)
ve ``price_history``/``raw_text_items`` (toplanan veri) modelleri eklendi.
Bu modül, Alembic ``migrations/env.py`` içindeki ``target_metadata``
tarafından otomatik keşfedilmeleri için modelleri burada import eder.
"""

from bist_database.models.instruments import (
    FundDetail,
    Instrument,
    InstrumentType,
    StockDetail,
)
from bist_database.models.price_history import PriceHistory, RawTextItem, TextSourceType

__all__ = [
    "Instrument",
    "InstrumentType",
    "StockDetail",
    "FundDetail",
    "PriceHistory",
    "RawTextItem",
    "TextSourceType",
]

