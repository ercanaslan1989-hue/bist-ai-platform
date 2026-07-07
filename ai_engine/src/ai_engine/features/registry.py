"""Feature orkestratörü — tüm teknik göstergeleri tek bir DataFrame'de birleştirir.

Bkz. Belge 04, madde 13.1 (Feature katmanının veri türüne göre ayrıştırılması).
Bu modül yalnızca ``price`` (fiyat/hacim) feature grubunu birleştirir;
``fundamental``/``text`` feature grupları ileriki fazlarda eklendiğinde
aynı ``compute_price_features`` deseniyle genişletilecektir.
"""

from __future__ import annotations

import pandas as pd

from ai_engine.features import price

#: OHLCV DataFrame'inin sahip olması gereken zorunlu kolonlar.
REQUIRED_OHLCV_COLUMNS = ("open", "high", "low", "close", "volume")


def _validate_ohlcv(df: pd.DataFrame) -> None:
    missing = [col for col in REQUIRED_OHLCV_COLUMNS if col not in df.columns]
    if missing:
        raise ValueError(f"OHLCV DataFrame'inde eksik kolonlar: {missing}")
    if len(df) == 0:
        raise ValueError("Boş DataFrame ile feature hesaplanamaz.")


def compute_price_features(df: pd.DataFrame) -> pd.DataFrame:
    """Verilen OHLCV DataFrame'inden tüm fiyat/hacim tabanlı feature'ları hesaplar.

    Args:
        df: ``open``, ``high``, ``low``, ``close``, ``volume`` kolonlarını
            içeren, tarih artan sırada sıralanmış bir DataFrame.

    Returns:
        Girdiyle aynı indekse sahip, hesaplanan tüm feature kolonlarını
        içeren yeni bir DataFrame (orijinal OHLCV kolonları da korunur).
    """
    _validate_ohlcv(df)

    open_, high, low, close, volume = df["open"], df["high"], df["low"], df["close"], df["volume"]

    features = pd.DataFrame(index=df.index)
    features["open"] = open_
    features["high"] = high
    features["low"] = low
    features["close"] = close
    features["volume"] = volume

    features["sma_20"] = price.sma(close, 20)
    features = features.join(price.ema_bundle(close))
    features["rsi_14"] = price.rsi(close, 14)

    macd_df = price.macd(close)
    features["macd_line"] = macd_df["macd_line"]
    features["macd_signal"] = macd_df["signal_line"]
    features["macd_histogram"] = macd_df["histogram"]

    bb_df = price.bollinger_bands(close)
    features["bb_upper"] = bb_df["upper"]
    features["bb_middle"] = bb_df["middle"]
    features["bb_lower"] = bb_df["lower"]
    features["bb_bandwidth"] = bb_df["bandwidth"]
    features["bb_percent_b"] = bb_df["percent_b"]

    features["atr_14"] = price.atr(high, low, close, 14)
    features["adx_14"] = price.adx(high, low, close, 14)
    features["obv"] = price.obv(close, volume)
    features["vwap_20"] = price.vwap(high, low, close, volume, 20)
    features["roc_12"] = price.roc(close, 12)
    features["momentum_10"] = price.momentum(close, 10)
    features["relative_volume_20"] = price.relative_volume(volume, 20)
    features["gap_pct"] = price.gap_analysis(open_, close)
    features["volatility_20"] = price.volatility(close, 20)
    features["liquidity_20"] = price.liquidity(close, volume, 20)
    features["trend_strength_20"] = price.trend_strength(close, 20)

    sr_df = price.support_resistance(high, low, close, 20)
    features["support_20"] = sr_df["support"]
    features["resistance_20"] = sr_df["resistance"]
    features["distance_to_support_pct"] = sr_df["distance_to_support_pct"]
    features["distance_to_resistance_pct"] = sr_df["distance_to_resistance_pct"]

    features["fresh_money_inflow_5"] = price.fresh_money_inflow(close, volume, 5)
    features["institutional_money_inflow_20"] = price.institutional_money_inflow(
        high, low, close, volume, 20
    )

    return features


#: `compute_price_features` tarafından üretilen, OHLCV dışındaki feature kolon adları.
FEATURE_COLUMNS: tuple[str, ...] = (
    "sma_20",
    "ema_20",
    "ema_50",
    "ema_100",
    "ema_200",
    "rsi_14",
    "macd_line",
    "macd_signal",
    "macd_histogram",
    "bb_upper",
    "bb_middle",
    "bb_lower",
    "bb_bandwidth",
    "bb_percent_b",
    "atr_14",
    "adx_14",
    "obv",
    "vwap_20",
    "roc_12",
    "momentum_10",
    "relative_volume_20",
    "gap_pct",
    "volatility_20",
    "liquidity_20",
    "trend_strength_20",
    "support_20",
    "resistance_20",
    "distance_to_support_pct",
    "distance_to_resistance_pct",
    "fresh_money_inflow_5",
    "institutional_money_inflow_20",
)

__all__ = ["compute_price_features", "REQUIRED_OHLCV_COLUMNS", "FEATURE_COLUMNS"]
