from __future__ import annotations

import random
from datetime import date, timedelta

import pytest

from ai_engine.accuracy.drift_detector import DriftDetector
from ai_engine.accuracy.models import PredictionRecord


def _make_records(
    n: int,
    *,
    early_success_prob: float,
    late_success_prob: float,
    seed: int = 3,
    stable_features: bool = False,
) -> list[PredictionRecord]:
    rng = random.Random(seed)
    base_date = date(2026, 1, 1)
    records = []
    for i in range(n):
        prob = early_success_prob if i < n // 2 else late_success_prob
        actual = rng.random() < prob
        if stable_features:
            trend = rng.uniform(40, 60)  # her iki dönemde de aynı dağılım
        else:
            trend = rng.uniform(40, 60) if i < n // 2 else rng.uniform(10, 30)
        records.append(
            PredictionRecord(
                symbol="TEST",
                prediction_date=base_date + timedelta(days=i),
                target_column="target_3d_5pct",
                predicted_probability=0.7,
                confidence_score=60,
                actual_outcome=actual,
                component_scores={"trend_score": trend},
            )
        )
    return records


def test_detect_flags_significant_performance_decline() -> None:
    records = _make_records(600, early_success_prob=0.75, late_success_prob=0.40)
    report = DriftDetector(split_ratio=0.5).detect(records, feature_names=("trend_score",))

    assert report.has_significant_drift is True
    assert len(report.declining_metrics) > 0


def test_detect_does_not_flag_stable_performance() -> None:
    records = _make_records(
        600, early_success_prob=0.6, late_success_prob=0.6, seed=99, stable_features=True
    )
    report = DriftDetector(split_ratio=0.5).detect(records, feature_names=("trend_score",))
    assert report.has_significant_drift is False


def test_detect_flags_feature_distribution_shift() -> None:
    records = _make_records(600, early_success_prob=0.75, late_success_prob=0.40)
    report = DriftDetector(split_ratio=0.5).detect(records, feature_names=("trend_score",))
    shifted = report.shifted_features
    assert len(shifted) == 1
    assert shifted[0].feature_name == "trend_score"
    assert abs(shifted[0].z_score) > 2.0


def test_detect_reports_correct_baseline_and_recent_sizes() -> None:
    records = _make_records(600, early_success_prob=0.6, late_success_prob=0.5)
    report = DriftDetector(split_ratio=0.5).detect(records)
    assert report.baseline_size == 300
    assert report.recent_size == 300


def test_detect_with_no_feature_names_skips_feature_drift() -> None:
    records = _make_records(200, early_success_prob=0.6, late_success_prob=0.6)
    report = DriftDetector().detect(records)
    assert report.feature_drifts == []


def test_split_ratio_out_of_range_raises() -> None:
    with pytest.raises(ValueError):
        DriftDetector(split_ratio=1.5)
    with pytest.raises(ValueError):
        DriftDetector(split_ratio=0.0)


def test_detect_is_deterministic() -> None:
    records = _make_records(400, early_success_prob=0.7, late_success_prob=0.4)
    detector = DriftDetector()
    report1 = detector.detect(records, feature_names=("trend_score",))
    report2 = detector.detect(records, feature_names=("trend_score",))
    assert [m.recent_value for m in report1.metric_drifts] == [
        m.recent_value for m in report2.metric_drifts
    ]
