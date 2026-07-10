from __future__ import annotations

import random
from datetime import date

from ai_engine.accuracy.models import PredictionRecord
from ai_engine.accuracy.weight_optimizer import DEFAULT_CANDIDATE_WEIGHTS, WeightOptimizer
from ai_engine.scoring.engine import DEFAULT_WEIGHTS


def _trend_only_signal_records(n: int = 400, seed: int = 7) -> list[PredictionRecord]:
    """Yalnızca ``trend_score``'un gerçek sinyal taşıdığı, diğerlerinin gürültü
    olduğu sentetik veri seti — trend ağırlıklı stratejinin kazanması beklenir.
    """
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
                confidence_score=50,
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


def test_evaluate_weights_returns_zero_for_empty_records() -> None:
    result = WeightOptimizer().evaluate_weights([], dict(DEFAULT_WEIGHTS))
    assert result.sample_size == 0
    assert result.brier_score == 1.0


def test_evaluate_weights_skips_records_missing_required_components() -> None:
    records = [
        PredictionRecord(
            symbol="T",
            prediction_date=date(2026, 1, 1),
            target_column="t",
            predicted_probability=0.5,
            confidence_score=50,
            actual_outcome=True,
            component_scores={"trend_score": 50},  # eksik alanlar var
        )
    ]
    result = WeightOptimizer().evaluate_weights(records, dict(DEFAULT_WEIGHTS))
    assert result.sample_size == 0


def test_optimize_identifies_best_candidate_matching_true_signal() -> None:
    records = _trend_only_signal_records()
    report = WeightOptimizer().optimize(records)

    assert len(report.candidates) == len(DEFAULT_CANDIDATE_WEIGHTS)
    best = report.best_by_brier_score
    assert best is not None
    assert best.weights["trend_score"] >= 0.4


def test_optimize_marks_current_default_candidate() -> None:
    records = _trend_only_signal_records()
    report = WeightOptimizer().optimize(records)
    default_candidate = report.current_default
    assert default_candidate is not None
    assert default_candidate.weights == dict(DEFAULT_WEIGHTS)


def test_improvement_over_default_is_positive_when_challenger_wins() -> None:
    records = _trend_only_signal_records()
    report = WeightOptimizer().optimize(records)
    improvement = report.improvement_over_default
    assert improvement is not None
    assert improvement > 0


def test_optimize_is_deterministic_for_same_input() -> None:
    records = _trend_only_signal_records()
    optimizer = WeightOptimizer()
    report1 = optimizer.optimize(records)
    report2 = optimizer.optimize(records)
    brier1 = [c.brier_score for c in report1.candidates]
    brier2 = [c.brier_score for c in report2.candidates]
    assert brier1 == brier2
