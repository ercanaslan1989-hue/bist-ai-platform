"""Target Generator — ileriye dönük (forward-looking) hedef etiketleri üretir.

Bkz. Faz 3 istek listesi (madde 3): +1/+3/+5 gün ufuklarında %3/%5/%10
eşik değerleriyle ikili (binary) hedef etiketleri.

KRİTİK — Look-ahead bias uyarısı: Bu modülün ürettiği etiketler tanım
gereği geleceğe bakar (``close[t+horizon]``). Bu etiketler YALNIZCA model
eğitimi/pattern discovery için kullanılabilir; asla bir feature olarak
input'a dahil edilmemelidir ve serinin son ``horizon`` satırı için değer
üretilemez (NaN döner) — bkz. ``validation.walk_forward`` bu durumu
otomatik kontrol eder.
"""

from __future__ import annotations

from dataclasses import dataclass

import pandas as pd


@dataclass(frozen=True, slots=True)
class TargetSpec:
    """Tek bir hedef tanımı: ufuk (gün) + eşik (%)."""

    horizon_days: int
    threshold_pct: float

    @property
    def column_name(self) -> str:
        threshold_label = str(self.threshold_pct).replace(".", "_")
        return f"target_{self.horizon_days}d_{threshold_label}pct"


#: Faz 3'te istenen varsayılan ufuk/eşik kombinasyonları.
DEFAULT_HORIZONS: tuple[int, ...] = (1, 3, 5)
DEFAULT_THRESHOLDS: tuple[float, ...] = (3.0, 5.0, 10.0)


def generate_forward_return(close: pd.Series, horizon_days: int) -> pd.Series:
    """``horizon_days`` gün sonraki kapanışa göre ileriye dönük yüzde getiriyi hesaplar.

    Serinin son ``horizon_days`` satırı için ``NaN`` döner (henüz
    gerçekleşmemiş gelecek veri yok — bu NaN'lar kasıtlıdır, bir hata
    değildir).
    """
    future_close = close.shift(-horizon_days)
    return (future_close - close) / close.replace(0, pd.NA) * 100


def generate_binary_target(close: pd.Series, horizon_days: int, threshold_pct: float) -> pd.Series:
    """İleriye dönük getirinin ``threshold_pct`` eşiğini aşıp aşmadığını (1/0) döner.

    Eşik negatifse "düşüş" yönünde (``getiri <= threshold_pct``), pozitifse
    "yükseliş" yönünde (``getiri >= threshold_pct``) değerlendirme yapılır.
    """
    forward_return = generate_forward_return(close, horizon_days)
    if threshold_pct >= 0:
        binary = (forward_return >= threshold_pct).astype("float64")
    else:
        binary = (forward_return <= threshold_pct).astype("float64")
    # Kaynak NaN olan satırlarda (seri sonu) etiket de NaN kalmalıdır.
    return binary.where(forward_return.notna(), other=pd.NA)


def generate_all_targets(
    close: pd.Series,
    *,
    horizons: tuple[int, ...] = DEFAULT_HORIZONS,
    thresholds: tuple[float, ...] = DEFAULT_THRESHOLDS,
) -> pd.DataFrame:
    """Tüm ufuk × eşik kombinasyonları için hedef etiketlerini üretir.

    Returns:
        Her kolonu bir ``TargetSpec.column_name`` olan DataFrame (girdiyle
        aynı indeks).
    """
    targets = pd.DataFrame(index=close.index)
    for horizon in horizons:
        for threshold in thresholds:
            spec = TargetSpec(horizon_days=horizon, threshold_pct=threshold)
            targets[spec.column_name] = generate_binary_target(close, horizon, threshold)
    return targets


def list_target_specs(
    *,
    horizons: tuple[int, ...] = DEFAULT_HORIZONS,
    thresholds: tuple[float, ...] = DEFAULT_THRESHOLDS,
) -> list[TargetSpec]:
    """Üretilecek tüm ``TargetSpec`` kombinasyonlarını listeler."""
    return [
        TargetSpec(horizon_days=horizon, threshold_pct=threshold)
        for horizon in horizons
        for threshold in thresholds
    ]


__all__ = [
    "TargetSpec",
    "DEFAULT_HORIZONS",
    "DEFAULT_THRESHOLDS",
    "generate_forward_return",
    "generate_binary_target",
    "generate_all_targets",
    "list_target_specs",
]
