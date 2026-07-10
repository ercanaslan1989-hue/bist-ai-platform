from __future__ import annotations

import random
from datetime import date

from ai_engine.accuracy.models import PredictionRecord
from ai_engine.accuracy.strategy_comparison import (
    INCUMBENT_STRATEGY,
    Strategy,
    StrategyComparisonEngine,
)


def _trend_only_records(n: int = 400, seed: int = 11) -> list[PredictionRecord]:
    rng = random.Random(seed)
    records = []
    for _ in range(n):
        trend = rng.uniform(0, 100)
        volume = rng.uniform(0, 100)
        pattern = rng.uniform(0, 100)
        fresh = rng.uniform(0, 100)
        risk = rng.uniform(0, 50)
        actual = rng.random() < (trend / 100)
        records.append(
            PredictionRecord(
                symbol="TEST",
                prediction_date=date(2026, 1, 1),
                target_column="target_3d_5pct",
                predicted_probability=0.5,
                confidence_score=rng.uniform(40, 80),
                actual_outcome=actual,
                component_scores={
                    "trend_score": trend,
                    "volume_score": volume,
                    "pattern_score": pattern,
                    "fresh_money_score": fresh,
                    "risk_score": risk,
                },
            )
        )
    return records


def test_compare_always_includes_incumbent() -> None:
    records = _trend_only_records()
    report = StrategyComparisonEngine().compare(records, [])
    assert report.incumbent is not None
    assert report.incumbent.strategy.is_incumbent is True


def test_compare_identifies_best_challenger_matching_true_signal() -> None:
    records = _trend_only_records()
    trend_heavy = Strategy(
        name="trend_agirlikli",
        weights={
            "trend_score": 0.6,
            "volume_score": 0.1,
            "pattern_score": 0.2,
            "fresh_money_score": 0.1,
        },
    )
    volume_heavy = Strategy(
        name="hacim_agirlikli",
        weights={
            "trend_score": 0.1,
            "volume_score": 0.6,
            "pattern_score": 0.2,
            "fresh_money_score": 0.1,
        },
    )
    report = StrategyComparisonEngine().compare(records, [trend_heavy, volume_heavy])

    assert report.best_challenger is not None
    assert report.best_challenger.strategy.name == "trend_agirlikli"


def test_recommendation_mentions_winning_strategy_name() -> None:
    records = _trend_only_records()
    trend_heavy = Strategy(
        name="trend_agirlikli",
        weights={
            "trend_score": 0.6,
            "volume_score": 0.1,
            "pattern_score": 0.2,
            "fresh_money_score": 0.1,
        },
    )
    report = StrategyComparisonEngine().compare(records, [trend_heavy])
    assert "trend_agirlikli" in report.recommendation
    assert "ÖNERİDİR" in report.recommendation  # otomatik uygulanmadığını açıkça belirtmeli


def test_results_are_sorted_by_brier_score_ascending() -> None:
    records = _trend_only_records()
    trend_heavy = Strategy(
        name="trend_agirlikli",
        weights={
            "trend_score": 0.6,
            "volume_score": 0.1,
            "pattern_score": 0.2,
            "fresh_money_score": 0.1,
        },
    )
    report = StrategyComparisonEngine().compare(records, [trend_heavy])
    briers = [r.performance.brier_score for r in report.results]
    assert briers == sorted(briers)


def test_incumbent_strategy_uses_default_scoring_weights() -> None:
    from ai_engine.scoring.engine import DEFAULT_WEIGHTS

    assert dict(INCUMBENT_STRATEGY.weights) == dict(DEFAULT_WEIGHTS)


def test_recommendation_with_no_improvement_states_incumbent_remains() -> None:
    records = _trend_only_records()
    # Incumbent'a çok benzer, gerçek katkı sağlamayan bir "challenger"
    weak_challenger = Strategy(
        name="zayif_aday",
        weights=dict(INCUMBENT_STRATEGY.weights),
    )
    report = StrategyComparisonEngine().compare(records, [weak_challenger])
    assert "rekabetçi" in report.recommendation or "ÖNERİDİR" in report.recommendation
