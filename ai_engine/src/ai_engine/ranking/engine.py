"""Ranking Engine — birden fazla enstrümanı skorlarına göre sıralar.

Bkz. Faz 3 istek listesi. Bu motor bir "liste" üretir (ör. "AI skoru en
yüksek 20 hisse"); bu, herhangi bir hissenin alınması/satılması gerektiği
anlamına gelmez — yalnızca istatistiksel skorların karşılaştırmalı bir
sıralamasıdır (bkz. Belge 01, madde 1).
"""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass

from ai_engine.scoring.engine import ScoreResult


@dataclass(frozen=True, slots=True)
class RankedInstrument:
    """Sıralanmış bir enstrümanın kaydı."""

    rank: int
    symbol: str
    score: ScoreResult


class RankingEngine:
    """``ScoreResult`` sözlüklerinden sıralanmış listeler üretir."""

    def rank_by_ai_score(
        self,
        scores: dict[str, ScoreResult],
        *,
        min_confidence: float = 0.0,
        top_n: int | None = None,
    ) -> list[RankedInstrument]:
        """AI skoruna göre azalan sırada sıralar.

        Args:
            scores: ``{sembol: ScoreResult}`` eşlemesi.
            min_confidence: Bu eşiğin altındaki güven skoruna sahip
                enstrümanlar sıralamaya dahil edilmez (gürültü filtresi).
            top_n: Yalnızca ilk N sonucu döner (``None`` ise tümü).
        """
        return self.rank_by(
            scores,
            key_fn=lambda s: s.ai_score,
            filter_fn=lambda s: s.confidence_score >= min_confidence,
            top_n=top_n,
        )

    def rank_by(
        self,
        scores: dict[str, ScoreResult],
        *,
        key_fn: Callable[[ScoreResult], float],
        filter_fn: Callable[[ScoreResult], bool] | None = None,
        descending: bool = True,
        top_n: int | None = None,
    ) -> list[RankedInstrument]:
        """Genel amaçlı sıralama: herhangi bir skor alanına/fonksiyonuna göre sıralar."""
        filtered = {
            symbol: score
            for symbol, score in scores.items()
            if filter_fn is None or filter_fn(score)
        }
        ordered_symbols = sorted(filtered, key=lambda s: key_fn(filtered[s]), reverse=descending)

        if top_n is not None:
            ordered_symbols = ordered_symbols[:top_n]

        return [
            RankedInstrument(rank=idx + 1, symbol=symbol, score=filtered[symbol])
            for idx, symbol in enumerate(ordered_symbols)
        ]


__all__ = ["RankedInstrument", "RankingEngine"]
