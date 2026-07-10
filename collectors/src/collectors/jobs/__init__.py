"""Scheduler'ın tetikleyeceği job giriş noktaları (bkz. Belge 06, madde 3).

Bu fonksiyonlar Faz 3'te bağımsız olarak çağrılabilir/test edilebilir;
Scheduler modülü (ileriki faz) bunları job adı üzerinden referans alacaktır.
"""

from __future__ import annotations

from datetime import date, timedelta

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from bist_database.models.instruments import Instrument, InstrumentType
from bist_shared.logging import get_logger
from collectors.normalizers import normalize_is_yatirim_price_bar
from collectors.pipelines import CollectionRunResult, PriceCollectionPipeline
from collectors.repository import PriceHistoryRepository
from collectors.sources.market_data.is_yatirim import IsYatirimPriceAdapter

logger = get_logger(__name__)


async def _get_active_stock_symbols(session: AsyncSession) -> list[str]:
    stmt = select(Instrument.symbol).where(
        Instrument.instrument_type == InstrumentType.STOCK,
        Instrument.is_active.is_(True),
    )
    result = await session.execute(stmt)
    return list(result.scalars().all())


async def collect_daily_prices(
    session: AsyncSession,
    *,
    as_of: date | None = None,
    lookback_days: int = 1,
    adapter: IsYatirimPriceAdapter | None = None,
) -> list[CollectionRunResult]:
    """Aktif tüm hisse senetleri için günlük fiyat verisini toplar.

    Bkz. Belge 06 — ``collect_daily_prices`` job'u. Scheduler tarafından her
    iş günü kapanış sonrası tetiklenmesi hedeflenir.
    """
    target_date = as_of or date.today()
    start_date = target_date - timedelta(days=lookback_days)

    owned_adapter = adapter is None
    active_adapter = adapter or IsYatirimPriceAdapter()
    repository = PriceHistoryRepository(session)
    pipeline = PriceCollectionPipeline(active_adapter, normalize_is_yatirim_price_bar, repository)

    symbols = await _get_active_stock_symbols(session)
    logger.info(
        "collect_daily_prices_started", symbol_count=len(symbols), as_of=target_date.isoformat()
    )

    results: list[CollectionRunResult] = []
    try:
        for symbol in symbols:
            result = await pipeline.run(symbol, start_date, target_date)
            results.append(result)
    finally:
        if owned_adapter:
            await active_adapter.aclose()

    failed = sum(1 for r in results if r.status == "failed")
    logger.info(
        "collect_daily_prices_completed",
        total=len(results),
        failed=failed,
        as_of=target_date.isoformat(),
    )
    return results


__all__ = ["collect_daily_prices"]
