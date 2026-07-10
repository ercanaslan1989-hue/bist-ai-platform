from __future__ import annotations

import random
from datetime import date, timedelta

import pytest

from ai_engine.accuracy.engine import AccuracyEngine
from ai_engine.accuracy.models import PredictionRecord
from ai_engine.accuracy.strategy_comparison import Strategy


@pytest.fixture
def sample_records() -> list[PredictionRecord]:
    rng = random.Random(21)
    records = []
    base_date = date(2025, 1, 1)
    for i in range(300):
        trend = rng.uniform(0, 100)
        volume = rng.uniform(0, 100)
        pattern = rng.uniform(0, 100)
        fresh = rng.uniform(0, 100)
        risk = rng.uniform(0, 100)
        true_prob = min(max(0.3 + 0.004 * trend, 0.02), 0.98)
        actual = rng.random() < true_prob
        ai_score = min(max(30 + 0.4 * trend + 0.1 * volume, 0), 100)
        records.append(
            PredictionRecord(
                symbol=f"SYM{i % 5}",
                prediction_date=base_date + timedelta(days=i),
                target_column="target_3d_5pct",
                predicted_probability=ai_score / 100,
                confidence_score=rng.uniform(30, 90),
                actual_outcome=actual,
                component_scores={
                    "trend_score": trend,
                    "volume_score": volume,
                    "pattern_score": pattern,
                    "fresh_money_score": fresh,
                    "risk_score": risk,
                },
                matched_pattern_count=rng.randint(1, 10),
            )
        )
    return records


def test_generate_report_empty_records_returns_zeroed_report() -> None:
    report = AccuracyEngine().generate_report([])
    assert report.total_predictions == 0
    assert report.overall_accuracy == 0.0


def test_generate_report_basic_metrics_are_bounded(sample_records: list[PredictionRecord]) -> None:
    report = AccuracyEngine().generate_report(sample_records)
    assert report.total_predictions == len(sample_records)
    assert 0 <= report.overall_accuracy <= 1
    assert 0 <= report.overall_precision <= 1
    assert 0 <= report.overall_recall <= 1
    assert 0 <= report.overall_f1 <= 1


def test_generate_report_includes_error_analysis(sample_records: list[PredictionRecord]) -> None:
    report = AccuracyEngine().generate_report(sample_records)
    assert len(report.error_results) == sum(1 for r in sample_records if not r.is_correct)
    assert sum(report.error_distribution.values()) == len(report.error_results)


def test_generate_report_includes_calibration(sample_records: list[PredictionRecord]) -> None:
    report = AccuracyEngine().generate_report(sample_records)
    assert report.calibration_report is not None
    assert report.calibration_report.expected_calibration_error >= 0


def test_generate_report_skips_drift_and_signals_without_feature_names(
    sample_records: list[PredictionRecord],
) -> None:
    report = AccuracyEngine().generate_report(sample_records)
    assert report.drift_report is None
    assert report.top_signals == []


def test_generate_report_includes_drift_and_signals_with_feature_names(
    sample_records: list[PredictionRecord],
) -> None:
    report = AccuracyEngine().generate_report(
        sample_records,
        feature_names=("trend_score", "volume_score", "pattern_score", "fresh_money_score"),
    )
    assert report.drift_report is not None
    assert len(report.top_signals) > 0
    # trend_score, yapay veri setinde gerçek sinyal taşıyan feature'dır.
    assert "trend_score" in [s.feature_name for s in report.top_signals]


def test_generate_report_includes_strategy_comparison_when_requested(
    sample_records: list[PredictionRecord],
) -> None:
    challenger = Strategy(
        name="trend_agirlikli",
        weights={
            "trend_score": 0.6,
            "volume_score": 0.1,
            "pattern_score": 0.2,
            "fresh_money_score": 0.1,
        },
    )
    report = AccuracyEngine().generate_report(sample_records, challenger_strategies=[challenger])
    assert report.strategy_comparison is not None
    assert report.strategy_comparison.incumbent is not None


def test_summary_text_contains_key_sections(sample_records: list[PredictionRecord]) -> None:
    report = AccuracyEngine().generate_report(
        sample_records, feature_names=("trend_score", "volume_score")
    )
    summary = report.summary_text()
    assert "Toplam tahmin" in summary
    assert "Doğruluk" in summary
    assert "Kalibrasyon" in summary


def test_generate_report_is_deterministic(sample_records: list[PredictionRecord]) -> None:
    engine = AccuracyEngine()
    report1 = engine.generate_report(sample_records, feature_names=("trend_score",))
    report2 = engine.generate_report(sample_records, feature_names=("trend_score",))
    assert report1.overall_accuracy == report2.overall_accuracy
    assert report1.overall_f1 == report2.overall_f1
    assert report1.calibration_report is not None and report2.calibration_report is not None
    assert (
        report1.calibration_report.expected_calibration_error
        == report2.calibration_report.expected_calibration_error
    )
