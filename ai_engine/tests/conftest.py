"""``ai_engine`` testleri için ortak pytest fixture'ları.

Gerçek piyasa verisi yerine, istatistiksel özellikleri bilinen (kontrollü)
sentetik OHLCV serileri kullanılır; bu, feature/scoring/pattern mantığının
rastgele piyasa gürültüsünden bağımsız, deterministik şekilde test
edilmesini sağlar.
"""

from __future__ import annotations

import numpy as np
import pandas as pd
import pytest


def make_synthetic_ohlcv(
    *, seed: int = 42, n: int = 300, drift: float = 0.1, volatility: float = 2.0
) -> pd.DataFrame:
    """Rastgele yürüyüş (random walk) tabanlı, gerçekçi bir OHLCV serisi üretir."""
    rng = np.random.default_rng(seed)
    close = 100 + np.cumsum(rng.normal(drift, volatility, n))
    close = np.maximum(close, 1.0)
    high = close + rng.uniform(0.5, 3, n)
    low = close - rng.uniform(0.5, 3, n)
    open_ = low + rng.uniform(0, 1, n) * (high - low)
    volume = rng.integers(100_000, 5_000_000, n)
    return pd.DataFrame(
        {"open": open_, "high": high, "low": low, "close": close, "volume": volume}
    )


@pytest.fixture
def synthetic_ohlcv() -> pd.DataFrame:
    """300 günlük, orta volatiliteli, hafif yükseliş trendli sentetik OHLCV."""
    return make_synthetic_ohlcv(seed=42, n=300, drift=0.1, volatility=2.0)


@pytest.fixture
def uptrend_ohlcv() -> pd.DataFrame:
    """Net yükseliş trendli sentetik OHLCV."""
    return make_synthetic_ohlcv(seed=11, n=300, drift=0.4, volatility=1.5)


@pytest.fixture
def short_ohlcv() -> pd.DataFrame:
    """Feature hesaplaması için yetersiz sayıda bar içeren OHLCV (edge-case testleri için)."""
    return make_synthetic_ohlcv(seed=1, n=10, drift=0.0, volatility=1.0)
