"""Uçtan uca entegrasyon testi: DB → normalize → validate → feature → score → explain.

Bu test, ``shared``, ``database``, ``collectors`` ve ``ai_engine``
modüllerinin **gerçekten birlikte** çalıştığını doğrular. Gerçek
PostgreSQL/Redis/dış API gerektirmez: veritabanı katmanı için SQLite
(aiosqlite), veri kaynağı için sabit (fixture) ham veri kullanılır — bu,
modüller arası sözleşmelerin (Domain ↔ ORM, normalize → validate → repository
→ features → scoring) bozulmadığını doğrulayan bir **contract/integration**
testidir (bkz. Belge 10, madde 9 — kök ``tests/integration``).
"""

from __future__ import annotations

import sys
from collections.abc import AsyncIterator
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

import numpy as np
import pandas as pd
import pytest
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine
from sqlalchemy.pool import StaticPool

# Monorepo paketleri editable kurulu değilse de doğrudan çalışabilmesi için
# src/ dizinlerini yola ekle (gerçek kurulumda gerekmez).
_ROOT = Path(__file__).resolve().parents[2]
for _pkg_src in ("shared/src", "database/src", "collectors/src", "ai_engine/src"):
    _path = str(_ROOT / _pkg_src)
    if _path not in sys.path:
        sys.path.insert(0, _path)

from bist_database.base import Base  # noqa: E402
from bist_database.models.instruments import Instrument, InstrumentType  # noqa: E402
from bist_database.session import create_session_factory  # noqa: E402
from collectors.interfaces import RawDataRecord  # noqa: E402
from collectors.normalizers import normalize_is_yatirim_price_bar  # noqa: E402
from collectors.validators import has_blocking_errors, validate_price_bar  # noqa: E402


@pytest.fixture
async def sqlite_session_factory() -> AsyncIterator[async_sessionmaker[AsyncSession]]:
    engine = create_async_engine(
        "sqlite+aiosqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool
    )
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    factory = create_session_factory(engine)
    yield factory
    await engine.dispose()


def _generate_raw_is_yatirim_bars(symbol: str, n: int, seed: int) -> list[RawDataRecord]:
    """İş Yatırım'ın ham (Türkçe ondalık ayraçlı) yanıt biçimini taklit eder."""
    rng = np.random.default_rng(seed)
    base_date = date(2025, 1, 1)
    close = 100.0
    records: list[RawDataRecord] = []
    for i in range(n):
        trade_date = base_date + timedelta(days=i)
        change = rng.normal(0.3, 1.5)
        close = max(close + change, 1.0)
        high = close + rng.uniform(0.5, 2)
        low = close - rng.uniform(0.5, 2)
        open_ = low + rng.uniform(0, 1) * (high - low)
        volume = int(rng.integers(500_000, 2_000_000))
        records.append(
            RawDataRecord(
                payload={
                    "symbol": symbol,
                    "HGDG_TARIH": trade_date.strftime("%d-%m-%Y"),
                    "HGDG_ACILIS": f"{open_:.2f}".replace(".", ","),
                    "HGDG_MAX": f"{high:.2f}".replace(".", ","),
                    "HGDG_MIN": f"{low:.2f}".replace(".", ","),
                    "HGDG_KAPANIS": f"{close:.2f}".replace(".", ","),
                    "HGDG_HACIM": str(volume),
                }
            )
        )
    return records


@pytest.mark.asyncio
async def test_end_to_end_collect_store_analyze(
    sqlite_session_factory: async_sessionmaker[AsyncSession],
) -> None:
    """Ham veri → normalize → validate → DB upsert → DB'den okuma → feature/score/explain."""
    from ai_engine.explainability.explainer import generate_explanation
    from ai_engine.features.registry import compute_price_features
    from ai_engine.scoring.engine import AIScoringEngine

    symbol = "THYAO"

    # 1) Enstrümanı önceden kaydet (referans bütünlüğü — bkz. Belge 08).
    async with sqlite_session_factory() as session:
        session.add(Instrument(symbol=symbol, name="Türk Hava Yolları", instrument_type=InstrumentType.STOCK))
        await session.commit()

    # 2) Ham veriyi üret, normalize et, doğrula (collectors pipeline'ının
    #    manuel/adım-adım hali — gerçek adapter/pipeline sınıfları Faz 3'te
    #    ayrıca test edilir; burada modüller arası SÖZLEŞME doğrulanır).
    raw_records = _generate_raw_is_yatirim_bars(symbol, n=260, seed=99)
    normalized_bars = []
    for record in raw_records:
        bar = normalize_is_yatirim_price_bar(record)
        issues = validate_price_bar(bar)
        assert not has_blocking_errors(issues), f"Beklenmeyen doğrulama hatası: {issues}"
        normalized_bars.append(bar)

    assert len(normalized_bars) == 260

    # 3) SQLite'a yaz — NOT: gerçek upsert (ON CONFLICT) PostgreSQL'e özgüdür;
    #    burada SQLite ile uyumlu, dialekt-bağımsız basit INSERT kullanılır
    #    (upsert'in kendisi PriceHistoryRepository testinde ayrıca, gerçek
    #    PostgreSQL'e karşı test edilmelidir — bkz. Belge 12, madde 13).
    from bist_database.models.price_history import PriceHistory

    async with sqlite_session_factory() as session:
        instrument_id = (
            await session.execute(select(Instrument.id).where(Instrument.symbol == symbol))
        ).scalar_one()
        now = datetime.now(timezone.utc)
        for bar in normalized_bars:
            session.add(
                PriceHistory(
                    instrument_id=instrument_id,
                    trade_date=bar["trade_date"],
                    open=bar["open"],
                    high=bar["high"],
                    low=bar["low"],
                    close=bar["close"],
                    volume=bar["volume"],
                    source=bar["source"],
                    created_at=now,
                )
            )
        await session.commit()

    # 4) DB'den geri oku (kronolojik sırada — bkz. walk_forward look-ahead koruması).
    async with sqlite_session_factory() as session:
        result = await session.execute(
            select(PriceHistory)
            .where(PriceHistory.instrument_id == instrument_id)
            .order_by(PriceHistory.trade_date.asc())
        )
        rows = result.scalars().all()

    assert len(rows) == 260

    ohlcv = pd.DataFrame(
        {
            "open": [float(r.open) for r in rows],
            "high": [float(r.high) for r in rows],
            "low": [float(r.low) for r in rows],
            "close": [float(r.close) for r in rows],
            "volume": [int(r.volume) for r in rows],
        }
    )

    # 5) ai_engine ile analiz et.
    features = compute_price_features(ohlcv)
    assert features.iloc[-1].notna().all()

    engine = AIScoringEngine()
    score = engine.score_instrument(features, matched_patterns=[])
    assert 0 <= score.ai_score <= 100

    explanation = generate_explanation(symbol, features, score, [])
    assert symbol in explanation
    assert "yatırım tavsiyesi değildir" in explanation

    print(f"\n[Entegrasyon Testi] {symbol}: AI Skoru={score.ai_score}, Güven={score.confidence_score}")
