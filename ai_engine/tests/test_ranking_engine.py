from __future__ import annotations

from ai_engine.ranking.engine import RankingEngine
from ai_engine.scoring.engine import ScoreResult


def _score(ai_score: float, confidence_score: float, risk_score: float = 30.0) -> ScoreResult:
    return ScoreResult(
        ai_score=ai_score,
        confidence_score=confidence_score,
        risk_score=risk_score,
        fresh_money_score=50,
        trend_score=50,
        volume_score=50,
        pattern_score=50,
    )


def test_rank_by_ai_score_orders_descending() -> None:
    scores = {"AAA": _score(80, 70), "BBB": _score(60, 40), "CCC": _score(90, 80)}
    ranker = RankingEngine()

    ranked = ranker.rank_by_ai_score(scores)

    assert [r.symbol for r in ranked] == ["CCC", "AAA", "BBB"]
    assert [r.rank for r in ranked] == [1, 2, 3]


def test_rank_by_ai_score_filters_by_min_confidence() -> None:
    scores = {"AAA": _score(80, 70), "BBB": _score(60, 40), "CCC": _score(90, 20)}
    ranker = RankingEngine()

    ranked = ranker.rank_by_ai_score(scores, min_confidence=50)

    assert [r.symbol for r in ranked] == ["AAA"]


def test_rank_by_ai_score_respects_top_n() -> None:
    scores = {f"SYM{i}": _score(float(i), 50) for i in range(10)}
    ranker = RankingEngine()

    ranked = ranker.rank_by_ai_score(scores, top_n=3)

    assert len(ranked) == 3
    assert ranked[0].symbol == "SYM9"


def test_rank_by_custom_key_function() -> None:
    scores = {"AAA": _score(80, 70, risk_score=90), "BBB": _score(60, 40, risk_score=10)}
    ranker = RankingEngine()

    ranked = ranker.rank_by(scores, key_fn=lambda s: s.risk_score, descending=False)

    assert ranked[0].symbol == "BBB"  # en düşük risk önce


def test_rank_by_empty_scores_returns_empty_list() -> None:
    ranker = RankingEngine()
    assert ranker.rank_by_ai_score({}) == []
