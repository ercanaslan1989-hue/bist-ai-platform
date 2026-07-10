"""Fiyat/hacim tabanlı teknik gösterge (feature) fonksiyonları.

Bkz. Belge 04, madde 4 (Feature Engineering Katmanı) ve Faz 3 istek listesi.
Tüm fonksiyonlar saf, yan etkisiz (pure) pandas/numpy fonksiyonlarıdır;
girdi olarak ``pandas.Series``/``pandas.DataFrame`` alır, aynı indeksle
hizalı çıktı döner. Hiçbir fonksiyon "al/sat" sinyali üretmez — yalnızca
sayısal gösterge değerleri hesaplar (bkz. Belge 01, madde 1).

Girdi sözleşmesi: ``close``/``high``/``low``/``volume`` serileri, tarih
artan sırada (en eski→en yeni) sıralanmış olmalıdır; aksi halde tüm
rolling/ewm hesaplamaları anlamsız olur (bkz. ``validation.walk_forward``
— look-ahead bias koruması bu sıralamaya dayanır).
"""

from __future__ import annotations

import numpy as np
import pandas as pd


def sma(close: pd.Series, window: int) -> pd.Series:
    """Basit Hareketli Ortalama (Simple Moving Average)."""
    return close.rolling(window=window, min_periods=window).mean()


def ema(close: pd.Series, window: int) -> pd.Series:
    """Üstel Hareketli Ortalama (Exponential Moving Average)."""
    return close.ewm(span=window, adjust=False, min_periods=window).mean()


def ema_bundle(close: pd.Series) -> pd.DataFrame:
    """Standart EMA setini (20/50/100/200) tek seferde hesaplar."""
    return pd.DataFrame(
        {
            "ema_20": ema(close, 20),
            "ema_50": ema(close, 50),
            "ema_100": ema(close, 100),
            "ema_200": ema(close, 200),
        }
    )


def rsi(close: pd.Series, window: int = 14) -> pd.Series:
    """Göreceli Güç Endeksi (Relative Strength Index) — Wilder yöntemi."""
    delta = close.diff()
    gain = delta.clip(lower=0)
    loss = -delta.clip(upper=0)
    avg_gain = gain.ewm(alpha=1 / window, min_periods=window, adjust=False).mean()
    avg_loss = loss.ewm(alpha=1 / window, min_periods=window, adjust=False).mean()
    rs = avg_gain / avg_loss.replace(0, np.nan)
    result = 100 - (100 / (1 + rs))
    # Kayıp sıfırsa (sürekli yükseliş) RSI 100 olmalıdır.
    result = result.where(avg_loss != 0, 100.0)
    return result


def macd(close: pd.Series, fast: int = 12, slow: int = 26, signal: int = 9) -> pd.DataFrame:
    """MACD (Moving Average Convergence Divergence).

    Returns:
        ``macd_line``, ``signal_line``, ``histogram`` kolonlarını içeren DataFrame.
    """
    ema_fast = ema(close, fast)
    ema_slow = ema(close, slow)
    macd_line = ema_fast - ema_slow
    signal_line = macd_line.ewm(span=signal, adjust=False, min_periods=signal).mean()
    histogram = macd_line - signal_line
    return pd.DataFrame(
        {"macd_line": macd_line, "signal_line": signal_line, "histogram": histogram}
    )


def bollinger_bands(close: pd.Series, window: int = 20, num_std: float = 2.0) -> pd.DataFrame:
    """Bollinger Bantları.

    Returns:
        ``upper``, ``middle``, ``lower``, ``bandwidth`` (bant genişliği,
        volatilite göstergesi), ``percent_b`` (fiyatın bant içindeki göreceli
        konumu, 0=alt bant, 1=üst bant).
    """
    middle = sma(close, window)
    std = close.rolling(window=window, min_periods=window).std()
    upper = middle + num_std * std
    lower = middle - num_std * std
    bandwidth = (upper - lower) / middle.replace(0, np.nan)
    percent_b = (close - lower) / (upper - lower).replace(0, np.nan)
    return pd.DataFrame(
        {
            "upper": upper,
            "middle": middle,
            "lower": lower,
            "bandwidth": bandwidth,
            "percent_b": percent_b,
        }
    )


def true_range(high: pd.Series, low: pd.Series, close: pd.Series) -> pd.Series:
    """Gerçek Aralık (True Range) — ATR'nin temel bileşeni."""
    prev_close = close.shift(1)
    ranges = pd.concat([high - low, (high - prev_close).abs(), (low - prev_close).abs()], axis=1)
    return ranges.max(axis=1)


def atr(high: pd.Series, low: pd.Series, close: pd.Series, window: int = 14) -> pd.Series:
    """Ortalama Gerçek Aralık (Average True Range) — volatilite göstergesi."""
    tr = true_range(high, low, close)
    return tr.ewm(alpha=1 / window, min_periods=window, adjust=False).mean()


def adx(high: pd.Series, low: pd.Series, close: pd.Series, window: int = 14) -> pd.Series:
    """Ortalama Yön Endeksi (Average Directional Index) — trend gücü göstergesi.

    Wilder'ın orijinal formülasyonu kullanılır: +DM/-DM → yumuşatılmış
    +DI/-DI → DX → ADX (DX'in yumuşatılmış ortalaması).
    """
    up_move = high.diff()
    down_move = -low.diff()

    plus_dm = pd.Series(
        np.where((up_move > down_move) & (up_move > 0), up_move, 0.0), index=high.index
    )
    minus_dm = pd.Series(
        np.where((down_move > up_move) & (down_move > 0), down_move, 0.0), index=high.index
    )

    tr = true_range(high, low, close)
    atr_smoothed = tr.ewm(alpha=1 / window, min_periods=window, adjust=False).mean()

    plus_di = 100 * (
        plus_dm.ewm(alpha=1 / window, min_periods=window, adjust=False).mean()
        / atr_smoothed.replace(0, np.nan)
    )
    minus_di = 100 * (
        minus_dm.ewm(alpha=1 / window, min_periods=window, adjust=False).mean()
        / atr_smoothed.replace(0, np.nan)
    )

    dx = 100 * (plus_di - minus_di).abs() / (plus_di + minus_di).replace(0, np.nan)
    return dx.ewm(alpha=1 / window, min_periods=window, adjust=False).mean()


def obv(close: pd.Series, volume: pd.Series) -> pd.Series:
    """Denge Hacmi (On-Balance Volume) — kümülatif hacim akış göstergesi."""
    direction = np.sign(close.diff().fillna(0))
    return (direction * volume).cumsum()


def vwap(
    high: pd.Series, low: pd.Series, close: pd.Series, volume: pd.Series, window: int = 20
) -> pd.Series:
    """Hacim Ağırlıklı Ortalama Fiyat (Rolling VWAP).

    Not: Klasik (gün içi) VWAP tek bir seans içindeki verilerle hesaplanır;
    günlük bar verisinde bu kavram karşılığı olarak burada ``window`` günlük
    hareketli (rolling) VWAP kullanılır — yaygın ve savunulabilir bir
    yaklaşımdır, ancak gün içi VWAP ile karıştırılmamalıdır.
    """
    typical_price = (high + low + close) / 3
    pv = typical_price * volume
    return pv.rolling(window=window, min_periods=window).sum() / volume.rolling(
        window=window, min_periods=window
    ).sum().replace(0, np.nan)


def roc(close: pd.Series, window: int = 12) -> pd.Series:
    """Değişim Oranı (Rate of Change), yüzde olarak."""
    return (close / close.shift(window) - 1) * 100


def momentum(close: pd.Series, window: int = 10) -> pd.Series:
    """Momentum — ``window`` gün önceki fiyata göre mutlak fark."""
    return close - close.shift(window)


def relative_volume(volume: pd.Series, window: int = 20) -> pd.Series:
    """Göreceli Hacim — güncel hacmin son ``window`` günlük ortalamaya oranı."""
    avg_volume = volume.rolling(window=window, min_periods=window).mean()
    return volume / avg_volume.replace(0, np.nan)


def gap_analysis(open_: pd.Series, close: pd.Series) -> pd.Series:
    """Açılış boşluğu (gap) — bugünkü açılışın dünkü kapanışa göre yüzde farkı."""
    prev_close = close.shift(1)
    return (open_ - prev_close) / prev_close.replace(0, np.nan) * 100


def volatility(close: pd.Series, window: int = 20, *, annualize: bool = True) -> pd.Series:
    """Getiri volatilitesi — rolling standart sapma (isteğe bağlı yıllıklaştırılmış)."""
    returns = close.pct_change()
    rolling_std = returns.rolling(window=window, min_periods=window).std()
    if annualize:
        return rolling_std * np.sqrt(252)
    return rolling_std


def liquidity(close: pd.Series, volume: pd.Series, window: int = 20) -> pd.Series:
    """Likidite — ortalama günlük işlem hacmi (TL cinsinden, ciro)."""
    turnover = close * volume
    return turnover.rolling(window=window, min_periods=window).mean()


def trend_strength(close: pd.Series, window: int = 20) -> pd.Series:
    """Trend gücü — ``window`` günlük pencerede normalize edilmiş doğrusal regresyon eğimi.

    Pozitif değer yükseliş trendini, negatif değer düşüş trendini; mutlak
    değerin büyüklüğü trendin gücünü gösterir (fiyat seviyesine göre
    normalize edilmiştir, böylece farklı fiyat seviyelerindeki hisseler
    karşılaştırılabilir).
    """

    def _slope(window_values: np.ndarray) -> float:
        if np.any(np.isnan(window_values)):
            return np.nan
        x = np.arange(len(window_values))
        slope = np.polyfit(x, window_values, 1)[0]
        mean_price = window_values.mean()
        return float(slope / mean_price * 100) if mean_price != 0 else np.nan

    return close.rolling(window=window, min_periods=window).apply(_slope, raw=True)


def support_resistance(
    high: pd.Series, low: pd.Series, close: pd.Series, window: int = 20
) -> pd.DataFrame:
    """Destek/Direnç seviyeleri — rolling min/max ve fiyatın bu seviyelere uzaklığı (%).

    Returns:
        ``support`` (rolling min low), ``resistance`` (rolling max high),
        ``distance_to_support_pct``, ``distance_to_resistance_pct``.
    """
    support = low.rolling(window=window, min_periods=window).min()
    resistance = high.rolling(window=window, min_periods=window).max()
    distance_to_support = (close - support) / close.replace(0, np.nan) * 100
    distance_to_resistance = (resistance - close) / close.replace(0, np.nan) * 100
    return pd.DataFrame(
        {
            "support": support,
            "resistance": resistance,
            "distance_to_support_pct": distance_to_support,
            "distance_to_resistance_pct": distance_to_resistance,
        }
    )


def fresh_money_inflow(close: pd.Series, volume: pd.Series, window: int = 5) -> pd.Series:
    """Yeni Para Girişi metriği.

    Formül: ``relative_volume(window) * getiri(window)``. Fikir: hem hacmin
    ortalamanın belirgin şekilde üzerine çıkması hem de fiyatın aynı dönemde
    yükselmesi, piyasaya "yeni para" girdiğinin bir göstergesi olarak
    yorumlanır. Pozitif ve büyük değerler güçlü yeni para girişini, negatif
    değerler ise hacimli düşüşü (olası çıkış) gösterir.
    """
    rel_vol = relative_volume(volume, window=window)
    period_return = close.pct_change(periods=window) * 100
    return rel_vol * period_return


def institutional_money_inflow(
    high: pd.Series, low: pd.Series, close: pd.Series, volume: pd.Series, window: int = 20
) -> pd.Series:
    """Kurumsal Para Girişi metriği — Chaikin Money Flow (CMF).

    Formül: ``CMF = sum(MFV) / sum(volume)`` burada
    ``MFV = ((close-low)-(high-close))/(high-low) * volume`` (Money Flow
    Volume). CMF, fiyatın gün içi aralığındaki kapanış konumunu hacimle
    ağırlıklandırarak kurumsal birikim (accumulation) / dağıtım
    (distribution) baskısını ölçen, yaygın kabul görmüş bir tekniktir.
    Değer aralığı yaklaşık [-1, 1]; pozitif değerler birikim baskısını
    gösterir.
    """
    range_ = (high - low).replace(0, np.nan)
    money_flow_multiplier = ((close - low) - (high - close)) / range_
    money_flow_volume = money_flow_multiplier * volume
    return money_flow_volume.rolling(window=window, min_periods=window).sum() / volume.rolling(
        window=window, min_periods=window
    ).sum().replace(0, np.nan)


__all__ = [
    "sma",
    "ema",
    "ema_bundle",
    "rsi",
    "macd",
    "bollinger_bands",
    "true_range",
    "atr",
    "adx",
    "obv",
    "vwap",
    "roc",
    "momentum",
    "relative_volume",
    "gap_analysis",
    "volatility",
    "liquidity",
    "trend_strength",
    "support_resistance",
    "fresh_money_inflow",
    "institutional_money_inflow",
]
