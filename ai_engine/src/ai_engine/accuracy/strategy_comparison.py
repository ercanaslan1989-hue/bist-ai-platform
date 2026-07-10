"""StrategyComparisonEngine — farklı Scoring Engine ağırlık konfigürasyonlarını
karşılaştırır.

Bkz. Faz 4 istek listesi. Kullanıcının açık talebi gereği, sistemde var
olmayan bir ML "Champion-Challenger" modeli **taklit edilmez**; bunun
yerine, gerçekten var olan ``AIScoringEngine`` ağırlık konfigürasyonları
"strateji" olarak adlandırılıp karşılaştırılır. Mevcut varsayılan
konfigürasyon ("mevcut" / *incumbent*) her zaman karşılaştırmaya dahil
edilir; hiçbir strateji otomatik olarak sisteme uygulanmaz.
"""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass, field

from ai_engine.accuracy.confidence_calibrator import ConfidenceCalibrator
from ai_engine.accuracy.models import PredictionRecord
from ai_engine.accuracy.weight_optimizer import WeightCandidateResult, WeightOptimizer
from ai_engine.scoring.engine import DEFAULT_WEIGHTS


@dataclass(frozen=True, slots=True)
class Strategy:
    """Karşılaştırılacak tek bir isimlendirilmiş strateji tanımı."""

    name: str
    weights: Mapping[str, float]
    is_incumbent: bool = False
    """Mevcut üretimde çalışan (varsayılan) strateji mi?"""


#: Mevcut üretim stratejisi — ``ai_engine.scoring.engine.DEFAULT_WEIGHTS`` ile birebir aynı.
INCUMBENT_STRATEGY = Strategy(
    name="mevcut_varsayilan", weights=dict(DEFAULT_WEIGHTS), is_incumbent=True
)


@dataclass(frozen=True, slots=True)
class StrategyResult:
    """Bir stratejinin geçmiş veri üzerindeki değerlendirme sonucu."""

    strategy: Strategy
    performance: WeightCandidateResult
    expected_calibration_error: float


@dataclass(slots=True)
class StrategyComparisonReport:
    """Tüm stratejilerin karşılaştırmalı, sıralanmış raporu."""

    results: list[StrategyResult] = field(default_factory=list)

    @property
    def incumbent(self) -> StrategyResult | None:
        for r in self.results:
            if r.strategy.is_incumbent:
                return r
        return None

    @property
    def best_challenger(self) -> StrategyResult | None:
        """En düşük Brier skoruna sahip, incumbent OLMAYAN strateji."""
        challengers = [r for r in self.results if not r.strategy.is_incumbent]
        if not challengers:
            return None
        return min(challengers, key=lambda r: r.performance.brier_score)

    @property
    def recommendation(self) -> str:
        """İnsan tarafından okunabilir, **öneri niteliğinde** bir özet (uygulanmaz)."""
        incumbent = self.incumbent
        best = self.best_challenger
        if incumbent is None or best is None:
            return "Karşılaştırma için yeterli veri yok."

        gap = incumbent.performance.brier_score - best.performance.brier_score
        if gap <= 0.005:
            return (
                f"'{incumbent.strategy.name}' stratejisi hâlâ rekabetçi; "
                "anlamlı bir iyileşme adayı bulunamadı."
            )
        return (
            f"'{best.strategy.name}' stratejisi, mevcut varsayılana göre Brier "
            f"skorunda {gap:.4f} iyileşme gösteriyor (n={best.performance.sample_size}). "
            "Bu bir ÖNERİDİR — otomatik uygulanmamıştır, manuel değerlendirme gerekir."
        )


class StrategyComparisonEngine:
    """Adaylık stratejilerini (ağırlık konfigürasyonlarını) geçmiş veriyle karşılaştırır."""

    def __init__(
        self,
        *,
        weight_optimizer: WeightOptimizer | None = None,
        calibrator: ConfidenceCalibrator | None = None,
    ) -> None:
        self._optimizer = weight_optimizer or WeightOptimizer()
        self._calibrator = calibrator or ConfidenceCalibrator()

    def compare(
        self,
        records: list[PredictionRecord],
        challenger_strategies: list[Strategy],
        *,
        incumbent: Strategy = INCUMBENT_STRATEGY,
    ) -> StrategyComparisonReport:
        """Incumbent + tüm challenger stratejilerini değerlendirip sıralı rapor üretir."""
        all_strategies = [incumbent, *challenger_strategies]
        results: list[StrategyResult] = []

        calibration_report = self._calibrator.build_report(records)
        # NOT: Confidence Calibration, ağırlık stratejisinden bağımsızdır
        # (bkz. modül docstring'i — confidence_score, pattern istatistiklerinden
        # gelir, AIScoringEngine ağırlıklarından değil); bu nedenle ECE tüm
        # stratejiler için aynı temel veriden hesaplanır.
        ece = calibration_report.expected_calibration_error

        for strategy in all_strategies:
            performance = self._optimizer.evaluate_weights(records, strategy.weights)
            results.append(
                StrategyResult(
                    strategy=strategy, performance=performance, expected_calibration_error=ece
                )
            )

        results.sort(key=lambda r: r.performance.brier_score)
        return StrategyComparisonReport(results=results)


__all__ = [
    "Strategy",
    "INCUMBENT_STRATEGY",
    "StrategyResult",
    "StrategyComparisonReport",
    "StrategyComparisonEngine",
]
