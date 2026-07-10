"""WeightOptimizer — ``AIScoringEngine`` ağırlıklarını geçmiş sonuçlara göre değerlendirir.

Bkz. Faz 4 istek listesi, madde 4. **Ağırlık değişiklikleri yalnızca
raporlanır, otomatik uygulanmaz** — bu, istek listesindeki açık kural
gereğidir. ``ai_engine.scoring.engine.AIScoringEngine`` mevcut haliyle
tamamen değişmeden çalışmaya devam eder.
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from dataclasses import dataclass, field

from ai_engine.accuracy.confidence_calibrator import ConfidenceCalibrator
from ai_engine.accuracy.models import PredictionRecord
from ai_engine.scoring.engine import DEFAULT_WEIGHTS, AIScoringEngine

#: Denenecek varsayılan aday ağırlık kombinasyonları (trend/volume/pattern/fresh_money).
#: Her biri Faz 3'teki ``AIScoringEngine`` ağırlık şemasıyla birebir uyumludur.
DEFAULT_CANDIDATE_WEIGHTS: tuple[dict[str, float], ...] = (
    dict(DEFAULT_WEIGHTS),
    {"trend_score": 0.50, "volume_score": 0.15, "pattern_score": 0.20, "fresh_money_score": 0.15},
    {"trend_score": 0.20, "volume_score": 0.15, "pattern_score": 0.50, "fresh_money_score": 0.15},
    {"trend_score": 0.20, "volume_score": 0.40, "pattern_score": 0.25, "fresh_money_score": 0.15},
    {"trend_score": 0.25, "volume_score": 0.25, "pattern_score": 0.25, "fresh_money_score": 0.25},
    {"trend_score": 0.20, "volume_score": 0.20, "pattern_score": 0.20, "fresh_money_score": 0.40},
)


@dataclass(frozen=True, slots=True)
class WeightCandidateResult:
    """Bir ağırlık kombinasyonunun geçmiş veri üzerindeki performansı."""

    weights: Mapping[str, float]
    sample_size: int
    accuracy: float
    precision: float
    brier_score: float
    is_current_default: bool = False


@dataclass(slots=True)
class WeightOptimizationReport:
    """Tüm denenen ağırlık kombinasyonlarının karşılaştırmalı raporu."""

    candidates: list[WeightCandidateResult] = field(default_factory=list)

    @property
    def best_by_brier_score(self) -> WeightCandidateResult | None:
        """Brier skoru en düşük (en iyi kalibre) kombinasyon."""
        if not self.candidates:
            return None
        return min(self.candidates, key=lambda c: c.brier_score)

    @property
    def current_default(self) -> WeightCandidateResult | None:
        for c in self.candidates:
            if c.is_current_default:
                return c
        return None

    @property
    def improvement_over_default(self) -> float | None:
        """En iyi adayın, mevcut varsayılana göre Brier skorundaki iyileşmesi.

        Pozitif değer: en iyi aday mevcut varsayılandan daha iyi kalibre.
        """
        best = self.best_by_brier_score
        current = self.current_default
        if best is None or current is None:
            return None
        return current.brier_score - best.brier_score


class WeightOptimizer:
    """Aday ağırlık kombinasyonlarını geçmiş ``PredictionRecord`` verisiyle değerlendirir."""

    def __init__(self, *, calibrator: ConfidenceCalibrator | None = None) -> None:
        self._calibrator = calibrator or ConfidenceCalibrator()

    def evaluate_weights(
        self, records: Sequence[PredictionRecord], weights: Mapping[str, float]
    ) -> WeightCandidateResult:
        """Verilen ağırlık kombinasyonunu, kayıtlardaki bileşen skorlarını yeniden
        ağırlıklandırarak değerlendirir.

        Her kaydın ``component_scores`` alanındaki ham bileşen skorları
        (``trend_score``, ``volume_score``, ``pattern_score``,
        ``fresh_money_score``, ``risk_score``) alınıp verilen ağırlıklarla
        yeniden ``AIScoringEngine.compute_ai_score`` üzerinden birleştirilir;
        sonuç, gerçekleşen sonuçla (``actual_outcome``) karşılaştırılır.
        """
        engine = AIScoringEngine(weights=dict(weights))
        correct = 0
        true_positive = 0
        predicted_positive_count = 0
        brier_sum = 0.0
        evaluated = 0

        for record in records:
            components = record.component_scores
            required = {"trend_score", "volume_score", "pattern_score", "fresh_money_score"}
            if not required.issubset(components):
                continue  # bu kayıt yeniden puanlama için yetersiz veri içeriyor

            risk_score = components.get("risk_score", 0.0)
            new_ai_score = engine.compute_ai_score(components, risk_score=risk_score)
            predicted_positive = new_ai_score >= 50.0

            evaluated += 1
            if predicted_positive:
                predicted_positive_count += 1
                if record.actual_outcome:
                    true_positive += 1
            if predicted_positive == record.actual_outcome:
                correct += 1
            brier_sum += (new_ai_score / 100 - (1.0 if record.actual_outcome else 0.0)) ** 2

        if evaluated == 0:
            return WeightCandidateResult(
                weights=weights, sample_size=0, accuracy=0.0, precision=0.0, brier_score=1.0
            )

        accuracy = correct / evaluated
        precision = (
            (true_positive / predicted_positive_count) if predicted_positive_count > 0 else 0.0
        )
        brier = brier_sum / evaluated

        return WeightCandidateResult(
            weights=weights,
            sample_size=evaluated,
            accuracy=round(accuracy, 4),
            precision=round(precision, 4),
            brier_score=round(brier, 4),
        )

    def optimize(
        self,
        records: Sequence[PredictionRecord],
        *,
        candidate_weight_sets: Sequence[Mapping[str, float]] = DEFAULT_CANDIDATE_WEIGHTS,
    ) -> WeightOptimizationReport:
        """Tüm aday ağırlık kombinasyonlarını değerlendirip karşılaştırmalı rapor üretir.

        Bu metod hiçbir ağırlığı sisteme uygulamaz; yalnızca bir
        ``WeightOptimizationReport`` döner (bkz. modül docstring'i).
        """
        results: list[WeightCandidateResult] = []
        for i, weights in enumerate(candidate_weight_sets):
            result = self.evaluate_weights(records, weights)
            if weights == dict(DEFAULT_WEIGHTS):
                result = WeightCandidateResult(
                    weights=result.weights,
                    sample_size=result.sample_size,
                    accuracy=result.accuracy,
                    precision=result.precision,
                    brier_score=result.brier_score,
                    is_current_default=True,
                )
            results.append(result)
        return WeightOptimizationReport(candidates=results)


__all__ = [
    "WeightCandidateResult",
    "WeightOptimizationReport",
    "WeightOptimizer",
    "DEFAULT_CANDIDATE_WEIGHTS",
]
