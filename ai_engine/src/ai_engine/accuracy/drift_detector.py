"""DriftDetector — zaman içinde sistem performansındaki düşüşü (drift) tespit eder.

Bkz. Faz 4 istek listesi, madde 5. Yöntem: kayıtlar kronolojik olarak erken
("baseline") ve güncel ("recent") dönemlere ayrılır; her metrik için iki
dönem arasındaki fark, ``ai_engine.patterns.statistics.two_proportion_z_test``
ile istatistiksel anlamlılık açısından test edilir (rastgele gürültüden mi
kaynaklanıyor, yoksa gerçek bir performans düşüşü mü?).
"""

from __future__ import annotations

import statistics as pystats
from dataclasses import dataclass, field

from ai_engine.accuracy.models import PredictionRecord
from ai_engine.patterns.statistics import two_proportion_z_test


@dataclass(frozen=True, slots=True)
class MetricDrift:
    """Tek bir metrik için baseline'a karşı güncel dönem karşılaştırması."""

    metric_name: str
    baseline_value: float
    recent_value: float
    p_value: float | None = None

    @property
    def delta(self) -> float:
        return self.recent_value - self.baseline_value

    def is_significant_decline(self, alpha: float = 0.05) -> bool:
        if self.p_value is None:
            return False
        return self.delta < 0 and self.p_value < alpha


@dataclass(slots=True)
class FeatureDistributionDrift:
    """Bir feature'ın baseline ve güncel dönem arasındaki dağılım kayması."""

    feature_name: str
    baseline_mean: float
    recent_mean: float
    baseline_std: float
    z_score: float

    @property
    def is_significant_shift(self) -> bool:
        """|z| > 2 kabaca %95 güven düzeyinde anlamlı bir kaymayı gösterir."""
        return abs(self.z_score) > 2.0


@dataclass(slots=True)
class DriftReport:
    """Tüm metrik ve feature drift bulgularının birleşik raporu."""

    baseline_size: int
    recent_size: int
    metric_drifts: list[MetricDrift] = field(default_factory=list)
    feature_drifts: list[FeatureDistributionDrift] = field(default_factory=list)

    @property
    def has_significant_drift(self) -> bool:
        metric_drift = any(m.is_significant_decline() for m in self.metric_drifts)
        feature_drift = any(f.is_significant_shift for f in self.feature_drifts)
        return metric_drift or feature_drift

    @property
    def declining_metrics(self) -> list[MetricDrift]:
        return [m for m in self.metric_drifts if m.is_significant_decline()]

    @property
    def shifted_features(self) -> list[FeatureDistributionDrift]:
        return [f for f in self.feature_drifts if f.is_significant_shift]


class DriftDetector:
    """Kronolojik kayıt dizisini baseline/recent dönemlere ayırıp drift analiz eder."""

    def __init__(self, *, split_ratio: float = 0.5) -> None:
        if not (0 < split_ratio < 1):
            raise ValueError("split_ratio (0, 1) aralığında olmalıdır.")
        self._split_ratio = split_ratio

    def _split(
        self, records: list[PredictionRecord]
    ) -> tuple[list[PredictionRecord], list[PredictionRecord]]:
        sorted_records = sorted(records, key=lambda r: r.prediction_date)
        split_point = int(len(sorted_records) * self._split_ratio)
        return sorted_records[:split_point], sorted_records[split_point:]

    def _precision(self, records: list[PredictionRecord]) -> tuple[int, int]:
        """(doğru pozitif, tahmin edilen pozitif) çiftini döner — precision hesaplamak için."""
        predicted_positive = [r for r in records if r.predicted_positive]
        true_positive = sum(1 for r in predicted_positive if r.actual_outcome)
        return true_positive, len(predicted_positive)

    def _hit_rate(self, records: list[PredictionRecord]) -> tuple[int, int]:
        """(doğru tahmin sayısı, toplam) çiftini döner."""
        correct = sum(1 for r in records if r.is_correct)
        return correct, len(records)

    def detect(
        self, records: list[PredictionRecord], *, feature_names: tuple[str, ...] = ()
    ) -> DriftReport:
        """Verilen kayıtlar üzerinden tam bir drift raporu üretir."""
        baseline, recent = self._split(records)

        metric_drifts: list[MetricDrift] = []

        if baseline and recent:
            # Hit Rate (genel doğruluk)
            b_correct, b_total = self._hit_rate(baseline)
            r_correct, r_total = self._hit_rate(recent)
            test_result = two_proportion_z_test(r_correct, r_total, b_correct, b_total)
            metric_drifts.append(
                MetricDrift(
                    metric_name="hit_rate",
                    baseline_value=b_correct / b_total if b_total else 0.0,
                    recent_value=r_correct / r_total if r_total else 0.0,
                    p_value=test_result.p_value,
                )
            )

            # Precision
            b_tp, b_pp = self._precision(baseline)
            r_tp, r_pp = self._precision(recent)
            precision_test = two_proportion_z_test(r_tp, max(r_pp, 1), b_tp, max(b_pp, 1))
            metric_drifts.append(
                MetricDrift(
                    metric_name="precision",
                    baseline_value=(b_tp / b_pp) if b_pp else 0.0,
                    recent_value=(r_tp / r_pp) if r_pp else 0.0,
                    p_value=precision_test.p_value,
                )
            )

            # Ortalama getiri yerine (gerçek getiri verisi bu katmanda yok) —
            # ortalama tahmin edilen olasılık ile gerçekleşen oran farkını izleriz.
            b_mean_prob = pystats.fmean(r.predicted_probability for r in baseline)
            r_mean_prob = pystats.fmean(r.predicted_probability for r in recent)
            metric_drifts.append(
                MetricDrift(
                    metric_name="mean_predicted_probability",
                    baseline_value=b_mean_prob,
                    recent_value=r_mean_prob,
                    p_value=None,
                )
            )

        feature_drifts: list[FeatureDistributionDrift] = []
        for feature_name in feature_names:
            baseline_values = [
                r.component_scores[feature_name]
                for r in baseline
                if feature_name in r.component_scores
            ]
            recent_values = [
                r.component_scores[feature_name]
                for r in recent
                if feature_name in r.component_scores
            ]
            if len(baseline_values) < 2 or len(recent_values) < 2:
                continue

            baseline_mean = pystats.fmean(baseline_values)
            baseline_std = pystats.stdev(baseline_values)
            recent_mean = pystats.fmean(recent_values)

            z = 0.0 if baseline_std == 0 else (recent_mean - baseline_mean) / baseline_std
            feature_drifts.append(
                FeatureDistributionDrift(
                    feature_name=feature_name,
                    baseline_mean=round(baseline_mean, 4),
                    recent_mean=round(recent_mean, 4),
                    baseline_std=round(baseline_std, 4),
                    z_score=round(z, 4),
                )
            )

        return DriftReport(
            baseline_size=len(baseline),
            recent_size=len(recent),
            metric_drifts=metric_drifts,
            feature_drifts=feature_drifts,
        )


__all__ = ["MetricDrift", "FeatureDistributionDrift", "DriftReport", "DriftDetector"]
