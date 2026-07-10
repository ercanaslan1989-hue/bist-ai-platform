from __future__ import annotations

from ai_engine.radar.opportunity_radar import OpportunityRadar, RadarCriteria
from ai_engine.scoring.engine import ScoreResult


def _score(
    ai_score: float,
    confidence_score: float,
    risk_score: float,
    matched_pattern_count: int = 1,
) -> ScoreResult:
    return ScoreResult(
        ai_score=ai_score,
        confidence_score=confidence_score,
        risk_score=risk_score,
        fresh_money_score=50,
        trend_score=50,
        volume_score=50,
        pattern_score=50,
        matched_pattern_count=matched_pattern_count,
    )


def test_scan_returns_only_instruments_meeting_all_criteria() -> None:
    scores = {
        "AAA": _score(80, 70, 30),  # tüm kriterleri karşılar
        "BBB": _score(60, 70, 30),  # ai_score düşük
        "CCC": _score(80, 20, 30),  # confidence düşük
        "DDD": _score(80, 70, 90),  # risk yüksek
    }
    radar = OpportunityRadar(
        RadarCriteria(min_ai_score=65, min_confidence_score=50, max_risk_score=70)
    )

    hits = radar.scan(scores)

    assert [h.symbol for h in hits] == ["AAA"]


def test_scan_sorts_hits_by_ai_score_descending() -> None:
    scores = {
        "AAA": _score(70, 70, 30),
        "BBB": _score(90, 70, 30),
        "CCC": _score(80, 70, 30),
    }
    radar = OpportunityRadar(
        RadarCriteria(min_ai_score=0, min_confidence_score=0, max_risk_score=100)
    )

    hits = radar.scan(scores)

    assert [h.symbol for h in hits] == ["BBB", "CCC", "AAA"]


def test_scan_reports_matched_criteria_labels() -> None:
    scores = {"AAA": _score(80, 70, 30)}
    radar = OpportunityRadar(
        RadarCriteria(min_ai_score=65, min_confidence_score=50, max_risk_score=70)
    )

    hits = radar.scan(scores)

    assert len(hits) == 1
    assert len(hits[0].matched_criteria) == 4


def test_scan_respects_min_pattern_count() -> None:
    scores = {"AAA": _score(80, 70, 30, matched_pattern_count=0)}
    radar = OpportunityRadar(RadarCriteria(min_pattern_count=1))

    hits = radar.scan(scores)

    assert hits == []


def test_scan_empty_scores_returns_empty_list() -> None:
    radar = OpportunityRadar()
    assert radar.scan({}) == []
