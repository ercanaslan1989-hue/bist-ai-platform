"""Daily Ranking Pipeline — uçtan uca günlük analiz akışı.

Bkz. Faz 3 istek listesi. Bu pipeline; her enstrüman için feature
hesaplama → skorlama → sıralama → radar taraması → açıklama üretimini tek
bir çağrıda birleştirir. Scheduler modülü (ileriki faz), bu pipeline'ı
``generate_daily_report`` benzeri bir job olarak günlük tetikleyecektir
(bkz. Belge 06).
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date, datetime, timezone

import pandas as pd

from ai_engine.explainability.explainer import generate_explanation
from ai_engine.features.registry import compute_price_features
from ai_engine.patterns.discovery import PatternResult
from ai_engine.radar.opportunity_radar import OpportunityRadar, RadarHit
from ai_engine.ranking.engine import RankedInstrument, RankingEngine
from ai_engine.scoring.engine import AIScoringEngine, ScoreResult
from bist_shared.logging import get_logger

logger = get_logger(__name__)


@dataclass(slots=True)
class InstrumentReport:
    """Tek bir enstrüman için üretilen tam analiz sonucu."""

    symbol: str
    score: ScoreResult
    explanation: str


@dataclass(slots=True)
class DailyRankingReport:
    """Tüm enstrümanlar için üretilen günlük konsolide rapor."""

    generated_at: datetime
    instrument_reports: dict[str, InstrumentReport] = field(default_factory=dict)
    ranking: list[RankedInstrument] = field(default_factory=list)
    radar_hits: list[RadarHit] = field(default_factory=list)
    failed_symbols: dict[str, str] = field(default_factory=dict)

    @property
    def total_processed(self) -> int:
        return len(self.instrument_reports)

    @property
    def total_failed(self) -> int:
        return len(self.failed_symbols)


class DailyRankingPipeline:
    """Çoklu enstrüman için uçtan uca analiz akışını yürütür."""

    def __init__(
        self,
        *,
        scoring_engine: AIScoringEngine | None = None,
        ranking_engine: RankingEngine | None = None,
        radar: OpportunityRadar | None = None,
        min_bars_required: int = 200,
    ) -> None:
        self._scoring_engine = scoring_engine or AIScoringEngine()
        self._ranking_engine = ranking_engine or RankingEngine()
        self._radar = radar or OpportunityRadar()
        self._min_bars_required = min_bars_required

    def run(
        self,
        ohlcv_by_symbol: dict[str, pd.DataFrame],
        patterns_by_symbol: dict[str, list[PatternResult]] | None = None,
        *,
        top_n: int | None = None,
    ) -> DailyRankingReport:
        """Verilen tüm enstrümanlar için uçtan uca analiz yürütür.

        Args:
            ohlcv_by_symbol: ``{sembol: OHLCV DataFrame}`` eşlemesi.
            patterns_by_symbol: ``{sembol: [PatternResult, ...]}`` eşlemesi
                (her enstrüman için önceden keşfedilmiş, o enstrümanın
                güncel feature değerleriyle eşleşen örüntüler). ``None``
                ise pattern_score/confidence_score nötr (eşleşme yok)
                kabul edilir.
            top_n: Sıralamada döndürülecek azami enstrüman sayısı.
        """
        patterns_by_symbol = patterns_by_symbol or {}
        report = DailyRankingReport(generated_at=datetime.now(timezone.utc))
        scores: dict[str, ScoreResult] = {}

        for symbol, ohlcv in ohlcv_by_symbol.items():
            try:
                if len(ohlcv) < self._min_bars_required:
                    raise ValueError(
                        f"Yetersiz veri: {len(ohlcv)} bar mevcut, "
                        f"asgari {self._min_bars_required} bar gerekli."
                    )

                features = compute_price_features(ohlcv)
                matched_patterns = patterns_by_symbol.get(symbol, [])
                score = self._scoring_engine.score_instrument(features, matched_patterns)
                explanation = generate_explanation(symbol, features, score, matched_patterns)

                scores[symbol] = score
                report.instrument_reports[symbol] = InstrumentReport(
                    symbol=symbol, score=score, explanation=explanation
                )
            except Exception as exc:  # noqa: BLE001 - tek enstrüman hatası tüm pipeline'ı düşürmez
                logger.warning("daily_ranking_symbol_failed", symbol=symbol, error=str(exc))
                report.failed_symbols[symbol] = str(exc)

        report.ranking = self._ranking_engine.rank_by_ai_score(scores, top_n=top_n)
        report.radar_hits = self._radar.scan(scores)

        logger.info(
            "daily_ranking_completed",
            processed=report.total_processed,
            failed=report.total_failed,
            radar_hits=len(report.radar_hits),
        )
        return report


__all__ = ["InstrumentReport", "DailyRankingReport", "DailyRankingPipeline"]
