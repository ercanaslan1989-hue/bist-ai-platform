"""Günlük Sürekli Değerlendirme — Faz 4 istek listesi, madde 8.

Bu modül, ``AccuracyEngine``'i günlük bir iş akışı olarak paketler:
incumbent stratejiyi challenger'larla karşılaştırır, performans trendini
hesaplar ve konsolide bir günlük rapor üretir. Bkz. Belge 06 (Scheduler
Mimarisi) — bu fonksiyon, ``collectors.jobs`` modülündeki desenle birebir
tutarlıdır ve scheduler modülü (ileriki faz) tarafından bir job olarak
tetiklenmek üzere tasarlanmıştır. **Hiçbir strateji/ağırlık burada otomatik
olarak uygulanmaz** — yalnızca rapor üretilir.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date

from ai_engine.accuracy.engine import AccuracyEngine, AccuracyReport
from ai_engine.accuracy.models import PredictionRecord
from ai_engine.accuracy.strategy_comparison import Strategy
from bist_shared.logging import get_logger

logger = get_logger(__name__)


@dataclass(frozen=True, slots=True)
class PerformanceTrendPoint:
    """Belirli bir tarih için özet performans değeri (trend hesaplaması için)."""

    as_of: date
    accuracy: float
    sample_size: int


def compute_performance_trend(
    records: list[PredictionRecord], *, window_days: int = 7
) -> list[PerformanceTrendPoint]:
    """Kayıtları ``window_days`` günlük periyotlara bölüp her periyodun
    doğruluk oranını hesaplar (bkz. Faz 4 istek listesi, madde 8 —
    "Model performans trendlerini hesapla").
    """
    if not records:
        return []

    sorted_records = sorted(records, key=lambda r: r.prediction_date)
    start = sorted_records[0].prediction_date
    end = sorted_records[-1].prediction_date

    points: list[PerformanceTrendPoint] = []
    window_start = start
    while window_start <= end:
        window_end = window_start.fromordinal(window_start.toordinal() + window_days)
        window_records = [
            r for r in sorted_records if window_start <= r.prediction_date < window_end
        ]
        if window_records:
            accuracy = sum(1 for r in window_records if r.is_correct) / len(window_records)
            points.append(
                PerformanceTrendPoint(
                    as_of=window_start, accuracy=round(accuracy, 4), sample_size=len(window_records)
                )
            )
        window_start = window_end

    return points


def run_daily_evaluation(
    records: list[PredictionRecord],
    *,
    engine: AccuracyEngine | None = None,
    feature_names: tuple[str, ...] = (),
    challenger_strategies: list[Strategy] | None = None,
    trend_window_days: int = 7,
) -> tuple[AccuracyReport, list[PerformanceTrendPoint]]:
    """Günlük değerlendirme job'unun giriş noktası.

    Scheduler (ileriki faz) bu fonksiyonu ``daily_accuracy_evaluation`` job'ı
    olarak tetikleyecektir (bkz. Belge 06, madde 5 — job kategorileri).
    Şu an için doğrudan çağrılabilir; job registry entegrasyonu Faz 5+'ta
    yapılacaktır (scheduler modülü henüz doldurulmadı).

    Returns:
        ``(accuracy_report, performance_trend)`` çifti.
    """
    active_engine = engine or AccuracyEngine()

    logger.info("daily_accuracy_evaluation_started", record_count=len(records))

    report = active_engine.generate_report(
        records,
        feature_names=feature_names,
        challenger_strategies=challenger_strategies,
    )
    trend = compute_performance_trend(records, window_days=trend_window_days)

    logger.info(
        "daily_accuracy_evaluation_completed",
        total_predictions=report.total_predictions,
        overall_accuracy=report.overall_accuracy,
        has_drift=report.has_drift,
        has_calibration_issue=report.has_calibration_issue,
    )

    return report, trend


__all__ = ["PerformanceTrendPoint", "compute_performance_trend", "run_daily_evaluation"]
