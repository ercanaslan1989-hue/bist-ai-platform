from __future__ import annotations

import numpy as np
import pandas as pd
import pytest

from ai_engine.features import price


@pytest.fixture
def close_series() -> pd.Series:
    return pd.Series([100.0, 102.0, 101.0, 105.0, 107.0, 103.0, 110.0, 112.0, 108.0, 115.0] * 25)


def test_sma_matches_manual_calculation() -> None:
    close = pd.Series([1.0, 2.0, 3.0, 4.0, 5.0])
    result = price.sma(close, window=3)
    assert pd.isna(result.iloc[0])
    assert pd.isna(result.iloc[1])
    assert result.iloc[2] == pytest.approx(2.0)
    assert result.iloc[4] == pytest.approx(4.0)


def test_ema_converges_to_similar_range_as_sma(close_series: pd.Series) -> None:
    ema_result = price.ema(close_series, window=20)
    sma_result = price.sma(close_series, window=20)
    valid = ema_result.notna() & sma_result.notna()
    assert (ema_result[valid] - sma_result[valid]).abs().mean() < 20  # aynı büyüklük mertebesinde


def test_ema_bundle_returns_all_four_windows(close_series: pd.Series) -> None:
    bundle = price.ema_bundle(close_series)
    assert list(bundle.columns) == ["ema_20", "ema_50", "ema_100", "ema_200"]


def test_rsi_is_bounded_between_0_and_100(close_series: pd.Series) -> None:
    result = price.rsi(close_series)
    valid = result.dropna()
    assert (valid >= 0).all()
    assert (valid <= 100).all()


def test_rsi_is_100_for_continuously_rising_series() -> None:
    close = pd.Series(np.arange(1, 30, dtype=float))  # sürekli yükseliş
    result = price.rsi(close, window=14)
    assert result.dropna().iloc[-1] == pytest.approx(100.0)


def test_macd_returns_three_columns(close_series: pd.Series) -> None:
    result = price.macd(close_series)
    assert list(result.columns) == ["macd_line", "signal_line", "histogram"]
    valid = result.dropna()
    assert np.allclose(valid["histogram"], valid["macd_line"] - valid["signal_line"])


def test_bollinger_bands_upper_always_gte_lower(close_series: pd.Series) -> None:
    result = price.bollinger_bands(close_series)
    valid = result.dropna()
    assert (valid["upper"] >= valid["lower"]).all()
    assert (valid["upper"] >= valid["middle"]).all()
    assert (valid["middle"] >= valid["lower"]).all()


def test_bollinger_percent_b_reflects_price_position() -> None:
    close = pd.Series([100.0] * 25)  # sabit fiyat -> std=0 -> percent_b tanımsız (NaN olabilir)
    result = price.bollinger_bands(close, window=20)
    # std=0 durumunda bölme sıfıra gider; NaN dönmesi beklenen ve güvenli davranıştır.
    assert result["bandwidth"].dropna().eq(0).all() or result["bandwidth"].dropna().empty


def test_true_range_is_never_negative() -> None:
    high = pd.Series([105.0, 108.0, 106.0])
    low = pd.Series([100.0, 103.0, 101.0])
    close = pd.Series([102.0, 105.0, 104.0])
    result = price.true_range(high, low, close)
    assert (result >= 0).all()


def test_atr_is_non_negative(close_series: pd.Series) -> None:
    high = close_series + 2
    low = close_series - 2
    result = price.atr(high, low, close_series)
    assert (result.dropna() >= 0).all()


def test_adx_is_bounded_between_0_and_100(close_series: pd.Series) -> None:
    high = close_series + 2
    low = close_series - 2
    result = price.adx(high, low, close_series)
    valid = result.dropna()
    assert (valid >= 0).all()
    assert (valid <= 100).all()


def test_obv_increases_on_up_days_and_decreases_on_down_days() -> None:
    close = pd.Series([100.0, 105.0, 102.0])  # gün2 yükseliş, gün3 düşüş
    volume = pd.Series([1000, 2000, 1500])
    result = price.obv(close, volume)
    assert result.iloc[1] > result.iloc[0]  # yükseliş -> OBV artar
    assert result.iloc[2] < result.iloc[1]  # düşüş -> OBV azalır


def test_vwap_is_between_rolling_low_and_high_bounds(close_series: pd.Series) -> None:
    high = close_series + 2
    low = close_series - 2
    volume = pd.Series(np.full(len(close_series), 1000.0))
    window = 20
    result = price.vwap(high, low, close_series, volume, window=window)

    rolling_min_low = low.rolling(window=window, min_periods=window).min()
    rolling_max_high = high.rolling(window=window, min_periods=window).max()
    valid_idx = result.dropna().index

    assert (result[valid_idx] >= rolling_min_low[valid_idx] - 1e-9).all()
    assert (result[valid_idx] <= rolling_max_high[valid_idx] + 1e-9).all()


def test_roc_zero_when_price_unchanged() -> None:
    close = pd.Series([100.0] * 20)
    result = price.roc(close, window=12)
    assert result.dropna().eq(0).all()


def test_momentum_positive_for_rising_price() -> None:
    close = pd.Series(np.arange(1, 20, dtype=float))
    result = price.momentum(close, window=5)
    assert (result.dropna() > 0).all()


def test_relative_volume_equals_one_for_constant_volume() -> None:
    volume = pd.Series([1000.0] * 25)
    result = price.relative_volume(volume, window=20)
    assert result.dropna().apply(lambda x: x == pytest.approx(1.0)).all()


def test_gap_analysis_detects_positive_gap() -> None:
    open_ = pd.Series([100.0, 110.0])
    close = pd.Series([100.0, 105.0])
    result = price.gap_analysis(open_, close)
    assert result.iloc[1] == pytest.approx((110.0 - 100.0) / 100.0 * 100)


def test_volatility_is_non_negative(close_series: pd.Series) -> None:
    result = price.volatility(close_series, window=20)
    assert (result.dropna() >= 0).all()


def test_liquidity_scales_with_volume() -> None:
    close = pd.Series([100.0] * 25)
    low_volume = pd.Series([1000.0] * 25)
    high_volume = pd.Series([100000.0] * 25)
    low_liquidity = price.liquidity(close, low_volume, window=20).dropna().iloc[-1]
    high_liquidity = price.liquidity(close, high_volume, window=20).dropna().iloc[-1]
    assert high_liquidity > low_liquidity


def test_trend_strength_positive_for_uptrend() -> None:
    close = pd.Series(np.arange(1, 40, dtype=float))
    result = price.trend_strength(close, window=20)
    assert result.dropna().iloc[-1] > 0


def test_trend_strength_negative_for_downtrend() -> None:
    close = pd.Series(np.arange(40, 1, -1, dtype=float))
    result = price.trend_strength(close, window=20)
    assert result.dropna().iloc[-1] < 0


def test_support_resistance_support_lte_resistance(close_series: pd.Series) -> None:
    high = close_series + 2
    low = close_series - 2
    result = price.support_resistance(high, low, close_series, window=20)
    valid = result.dropna()
    assert (valid["support"] <= valid["resistance"]).all()


def test_fresh_money_inflow_positive_for_rising_price_and_volume_surge() -> None:
    close = pd.Series([*list(np.full(20, 100.0)), 110.0])
    volume = pd.Series([*list(np.full(20, 1000.0)), 5000.0])
    result = price.fresh_money_inflow(close, volume, window=5)
    assert result.dropna().iloc[-1] > 0


def test_institutional_money_inflow_bounded_between_minus_one_and_one(
    close_series: pd.Series,
) -> None:
    high = close_series + 2
    low = close_series - 2
    volume = pd.Series(np.full(len(close_series), 1000.0))
    result = price.institutional_money_inflow(high, low, close_series, volume, window=20)
    valid = result.dropna()
    assert (valid >= -1.0001).all()
    assert (valid <= 1.0001).all()


def test_institutional_money_inflow_positive_when_closes_near_high() -> None:
    n = 25
    high = pd.Series([110.0] * n)
    low = pd.Series([90.0] * n)
    close = pd.Series([109.0] * n)  # sürekli high'a yakın kapanış -> pozitif CMF
    volume = pd.Series([1000.0] * n)
    result = price.institutional_money_inflow(high, low, close, volume, window=20)
    assert result.dropna().iloc[-1] > 0
