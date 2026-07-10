"""Opportunity Radar — çoklu kritere göre dikkat çekici istatistiksel durumları tarar.

Bkz. Faz 3 istek listesi. "Fırsat" kelimesi burada **istatistiksel olarak
dikkat çekici bir durum** anlamındadır (yüksek AI skoru + yeterli güven +
kabul edilebilir risk); bu bir "al" sinyali değildir (bkz. Belge 01,
madde 1). Radar, yalnızca kriterleri karşılayan enstrümanları, hangi
kriterleri karşıladığını da belirterek listeler — nihai değerlendirme
kullanıcıya aittir.
"""

from __future__ import annotations

from dataclasses import dataclass, field

from ai_engine.scoring.engine import ScoreResult


@dataclass(frozen=True, slots=True)
class RadarCriteria:
    """Radar taramasında kullanılacak eşik değerleri.

    Varsayılanlar muhafazakar tutulmuştur (yüksek güven + orta-üzeri skor +
    kabul edilebilir risk); kullanım senaryosuna göre override edilebilir.
    """

    min_ai_score: float = 65.0
    min_confidence_score: float = 50.0
    max_risk_score: float = 70.0
    min_pattern_count: int = 1


@dataclass(frozen=True, slots=True)
class RadarHit:
    """Radar kriterlerini karşılayan bir enstrüman kaydı."""

    symbol: str
    score: ScoreResult
    matched_criteria: tuple[str, ...] = field(default_factory=tuple)


class OpportunityRadar:
    """Bir skor koleksiyonunu tarayarak kriterleri karşılayan enstrümanları bulur."""

    def __init__(self, criteria: RadarCriteria | None = None) -> None:
        self._criteria = criteria or RadarCriteria()

    def _evaluate(self, score: ScoreResult) -> tuple[bool, tuple[str, ...]]:
        checks: list[tuple[bool, str]] = [
            (
                score.ai_score >= self._criteria.min_ai_score,
                f"AI skoru >= {self._criteria.min_ai_score}",
            ),
            (
                score.confidence_score >= self._criteria.min_confidence_score,
                f"Güven skoru >= {self._criteria.min_confidence_score}",
            ),
            (
                score.risk_score <= self._criteria.max_risk_score,
                f"Risk skoru <= {self._criteria.max_risk_score}",
            ),
            (
                score.matched_pattern_count >= self._criteria.min_pattern_count,
                f"En az {self._criteria.min_pattern_count} örüntü eşleşmesi",
            ),
        ]
        all_passed = all(passed for passed, _ in checks)
        matched_labels = tuple(label for passed, label in checks if passed)
        return all_passed, matched_labels

    def scan(self, scores: dict[str, ScoreResult]) -> list[RadarHit]:
        """Tüm skorları tarar, kriterlerin **tümünü** karşılayanları döner."""
        hits: list[RadarHit] = []
        for symbol, score in scores.items():
            passed, matched_labels = self._evaluate(score)
            if passed:
                hits.append(RadarHit(symbol=symbol, score=score, matched_criteria=matched_labels))
        return sorted(hits, key=lambda h: h.score.ai_score, reverse=True)


__all__ = ["RadarCriteria", "RadarHit", "OpportunityRadar"]
