"""ConfidenceCalibrator — güven skorlarının gerçek başarı oranıyla ne kadar
uyumlu olduğunu ölçer ve gerekirse yeniden kalibrasyon eşlemesi üretir.

Bkz. Faz 4 istek listesi, madde 3. Yöntem: standart "reliability diagram"
(güvenilirlik diyagramı) tekniğidir — tahminler güven skoruna göre
kovalara (bin) ayrılır, her kovadaki *gerçekleşen* başarı oranı, o
kovanın *ortalama beklenen* güveniyle karşılaştırılır.
"""

from __future__ import annotations

import math
from dataclasses import dataclass, field

from ai_engine.accuracy.models import PredictionRecord

#: Varsayılan güven kovaları (10'ar puanlık dilimler).
DEFAULT_BIN_EDGES: tuple[float, ...] = (0, 10, 20, 30, 40, 50, 60, 70, 80, 90, 100)


@dataclass(frozen=True, slots=True)
class CalibrationBin:
    """Tek bir güven aralığı (kova) için kalibrasyon özeti."""

    bin_lower: float
    bin_upper: float
    sample_size: int
    mean_predicted_confidence: float
    """Kovadaki tahminlerin ortalama beklenen güveni (0-1)."""
    observed_accuracy: float
    """Kovadaki tahminlerin gerçekleşen doğruluk oranı (0-1)."""

    @property
    def calibration_gap(self) -> float:
        """Pozitif değer: sistem OLDUĞUNDAN FAZLA güvenli; negatif: az güvenli."""
        return self.mean_predicted_confidence - self.observed_accuracy

    def is_well_calibrated(self, tolerance: float = 0.10) -> bool:
        return abs(self.calibration_gap) <= tolerance


@dataclass(slots=True)
class CalibrationReport:
    """Tüm kovalar üzerinden özetlenmiş kalibrasyon raporu."""

    bins: list[CalibrationBin] = field(default_factory=list)

    @property
    def expected_calibration_error(self) -> float:
        """Expected Calibration Error (ECE) — örneklem-ağırlıklı ortalama kalibrasyon farkı.

        0'a yakın değer iyi kalibrasyonu, büyük değer sistemin güven
        skorlarının gerçek doğrulukla uyuşmadığını gösterir.
        """
        total = sum(b.sample_size for b in self.bins)
        if total == 0:
            return 0.0
        return sum(b.sample_size * abs(b.calibration_gap) for b in self.bins) / total

    @property
    def is_overconfident_overall(self) -> bool:
        """Sistem genel olarak olduğundan fazla mı güvenli görünüyor?"""
        total = sum(b.sample_size for b in self.bins)
        if total == 0:
            return False
        weighted_gap = sum(b.sample_size * b.calibration_gap for b in self.bins) / total
        return weighted_gap > 0.05


class ConfidenceCalibrator:
    """Güven skorlarını değerlendirir ve (isteğe bağlı) yeniden kalibrasyon önerir."""

    def __init__(self, bin_edges: tuple[float, ...] = DEFAULT_BIN_EDGES) -> None:
        self._bin_edges = bin_edges

    def _bin_index(self, confidence_score: float) -> int:
        for i in range(len(self._bin_edges) - 1):
            upper = self._bin_edges[i + 1]
            if confidence_score <= upper or i == len(self._bin_edges) - 2:
                return i
        return len(self._bin_edges) - 2

    def build_report(self, records: list[PredictionRecord]) -> CalibrationReport:
        """Verilen kayıtlardan bir kalibrasyon raporu üretir."""
        n_bins = len(self._bin_edges) - 1
        buckets: list[list[PredictionRecord]] = [[] for _ in range(n_bins)]

        for record in records:
            idx = self._bin_index(record.confidence_score)
            buckets[idx].append(record)

        bins: list[CalibrationBin] = []
        for i, bucket in enumerate(buckets):
            if not bucket:
                continue
            mean_confidence = sum(r.confidence_score for r in bucket) / len(bucket) / 100
            accuracy = sum(1 for r in bucket if r.is_correct) / len(bucket)
            bins.append(
                CalibrationBin(
                    bin_lower=self._bin_edges[i],
                    bin_upper=self._bin_edges[i + 1],
                    sample_size=len(bucket),
                    mean_predicted_confidence=mean_confidence,
                    observed_accuracy=accuracy,
                )
            )
        return CalibrationReport(bins=bins)

    def suggest_recalibration_map(
        self, report: CalibrationReport
    ) -> dict[tuple[float, float], float]:
        """Her kova için "bu güven aralığına gerçekte ne kadar güvenilmeli"
        eşlemesini üretir.

        Bu, ``{(alt_sınır, üst_sınır): gerçek_gözlemlenen_doğruluk}``
        biçiminde bir arama tablosudur. **Otomatik uygulanmaz** — çağıran
        taraf isterse ``ScoreResult.confidence_score``'u bu tablo ile
        yeniden eşleyebilir (bkz. Faz 4 istek listesi, madde 3 — "gerekirse").
        """
        return {
            (b.bin_lower, b.bin_upper): round(b.observed_accuracy * 100, 2) for b in report.bins
        }

    def brier_score(self, records: list[PredictionRecord]) -> float:
        """Brier skoru — olasılık tahminlerinin genel kalibrasyon kalitesi.

        0'a yakın daha iyi (mükemmel kalibrasyon = 0); 1'e yakın kötü.
        """
        if not records:
            return 0.0
        total = sum(
            (record.predicted_probability - (1.0 if record.actual_outcome else 0.0)) ** 2
            for record in records
        )
        return total / len(records)


def wilson_adjusted_confidence(successes: int, n: int, *, z: float = 1.96) -> float:
    """Küçük örneklemler için Wilson-ayarlı, muhafazakar bir güven tahmini üretir.

    Ham oran (``successes/n``) yerine Wilson alt sınırını kullanmak,
    az veriyle desteklenen tahminlerin olduğundan fazla güvenli
    görünmesini önler (bkz. ``ai_engine.patterns.statistics.wilson_confidence_interval``
    ile aynı istatistiksel temel).
    """
    if n == 0:
        return 0.0
    p_hat = successes / n
    denominator = 1 + z**2 / n
    center = p_hat + z**2 / (2 * n)
    margin = z * math.sqrt((p_hat * (1 - p_hat) + z**2 / (4 * n)) / n)
    return max(0.0, (center - margin) / denominator)


__all__ = [
    "CalibrationBin",
    "CalibrationReport",
    "ConfidenceCalibrator",
    "wilson_adjusted_confidence",
    "DEFAULT_BIN_EDGES",
]
