from __future__ import annotations

from datetime import date

import numpy as np
import pytest

from ai_engine.accuracy.models import PredictionRecord
from ai_engine.accuracy.signal_analyzer import SignalAnalyzer


@pytest.fixture
def mixed_signal_records() -> list[PredictionRecord]:
    """good_signal gerçekten katkı sağlar, misleading_signal ters etkilidir,
    noise_signal tamamen gürültüdür."""
    rng = np.random.default_rng(9)
    records = []
    for _ in range(800):
        good = float(rng.uniform(0, 100))
        noise = float(rng.uniform(0, 100))
        misleading = float(rng.uniform(0, 100))
        true_prob = 0.3 + 0.005 * good - 0.003 * misleading
        true_prob = min(max(true_prob, 0.05), 0.95)
        actual = bool(rng.uniform(0, 1) < true_prob)
        records.append(
            PredictionRecord(
                symbol="TEST",
                prediction_date=date(2026, 1, 1),
                target_column="target_3d_5pct",
                predicted_probability=0.5,
                confidence_score=50,
                actual_outcome=actual,
                component_scores={
                    "good_signal": good,
                    "noise_signal": noise,
                    "misleading_signal": misleading,
                },
            )
        )
    return records


def test_analyze_returns_empty_list_for_empty_records() -> None:
    assert SignalAnalyzer().analyze([], ("good_signal",)) == []


def test_reliable_signals_identifies_genuinely_predictive_feature(
    mixed_signal_records: list[PredictionRecord],
) -> None:
    analyzer = SignalAnalyzer(min_support=20)
    reliable = analyzer.reliable_signals(
        mixed_signal_records, ("good_signal", "noise_signal", "misleading_signal")
    )
    names = [c.feature_name for c in reliable]
    assert "good_signal" in names


def test_misleading_signals_identifies_inverse_feature(
    mixed_signal_records: list[PredictionRecord],
) -> None:
    analyzer = SignalAnalyzer(min_support=20)
    misleading = analyzer.misleading_signals(
        mixed_signal_records, ("good_signal", "noise_signal", "misleading_signal")
    )
    names = [c.feature_name for c in misleading]
    assert "misleading_signal" in names


def test_noise_signal_is_neither_reliable_nor_misleading(
    mixed_signal_records: list[PredictionRecord],
) -> None:
    analyzer = SignalAnalyzer(min_support=20)
    contributions = analyzer.analyze(
        mixed_signal_records, ("good_signal", "noise_signal", "misleading_signal")
    )
    noise = next((c for c in contributions if c.feature_name == "noise_signal"), None)
    assert noise is not None
    assert noise.is_reliable_positive_signal is False
    assert noise.is_consistently_misleading is False


def test_rank_by_contribution_orders_by_effect_size(
    mixed_signal_records: list[PredictionRecord],
) -> None:
    analyzer = SignalAnalyzer(min_support=20)
    ranked = analyzer.rank_by_contribution(
        mixed_signal_records, ("good_signal", "noise_signal", "misleading_signal")
    )
    effect_sizes = [abs(c.best_pattern.lift - 1.0) for c in ranked]
    assert effect_sizes == sorted(effect_sizes, reverse=True)


def test_analyze_skips_records_missing_feature_values() -> None:
    records = [
        PredictionRecord(
            symbol="T",
            prediction_date=date(2026, 1, 1),
            target_column="t",
            predicted_probability=0.5,
            confidence_score=50,
            actual_outcome=True,
            component_scores={},  # feature yok
        )
    ]
    result = SignalAnalyzer().analyze(records, ("good_signal",))
    assert result == []
