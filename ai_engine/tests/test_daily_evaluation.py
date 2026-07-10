from __future__ import annotations

import random
from datetime import date, timedelta

from ai_engine.accuracy.daily_evaluation import compute_performance_trend, run_daily_evaluation
from ai_engine.accuracy.models import PredictionRecord


def _make_records(n: int = 60, seed: int = 5) -> list[PredictionRecord]:
    rng = random.Random(seed)
    base = date(2026, 1, 1)
    records = []
    for i in range(n):
        actual = rng.random() < 0.6
        records.append(
            PredictionRecord(
                symbol="TEST",
                prediction_date=base + timedelta(days=i),
                target_column="target_3d_5pct",
                predicted_probability=0.6,
                confidence_score=55,
                actual_outcome=actual,
            )
        )
    return records


def test_compute_performance_trend_empty_records_returns_empty_list() -> None:
    assert compute_performance_trend([]) == []


def test_compute_performance_trend_produces_expected_window_count() -> None:
    records = _make_records(n=60)
    trend = compute_performance_trend(records, window_days=7)
    # 60 günlük veri, 7 günlük pencerelerle ~9 pencere üretmeli
    assert 7 <= len(trend) <= 9


def test_compute_performance_trend_accuracy_is_bounded() -> None:
    records = _make_records(n=60)
    trend = compute_performance_trend(records, window_days=7)
    for point in trend:
        assert 0 <= point.accuracy <= 1
        assert point.sample_size > 0


def test_compute_performance_trend_windows_are_chronological() -> None:
    records = _make_records(n=60)
    trend = compute_performance_trend(records, window_days=7)
    dates = [p.as_of for p in trend]
    assert dates == sorted(dates)


def test_run_daily_evaluation_returns_report_and_trend() -> None:
    records = _make_records(n=60)
    report, trend = run_daily_evaluation(records, trend_window_days=7)
    assert report.total_predictions == 60
    assert len(trend) > 0


def test_run_daily_evaluation_with_empty_records() -> None:
    report, trend = run_daily_evaluation([])
    assert report.total_predictions == 0
    assert trend == []


def test_run_daily_evaluation_is_deterministic() -> None:
    records = _make_records(n=60)
    report1, trend1 = run_daily_evaluation(records, trend_window_days=7)
    report2, trend2 = run_daily_evaluation(records, trend_window_days=7)
    assert report1.overall_accuracy == report2.overall_accuracy
    assert [p.accuracy for p in trend1] == [p.accuracy for p in trend2]
