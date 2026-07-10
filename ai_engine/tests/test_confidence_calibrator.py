from __future__ import annotations

import random
from datetime import date

import pytest

from ai_engine.accuracy.confidence_calibrator import (
    ConfidenceCalibrator,
    wilson_adjusted_confidence,
)
from ai_engine.accuracy.models import PredictionRecord


def _well_calibrated_records(n: int = 500, seed: int = 1) -> list[PredictionRecord]:
    rng = random.Random(seed)
    records = []
    for _ in range(n):
        conf = rng.uniform(0, 100)
        actual = rng.random() < (conf / 100)  # güven == gerçek olasılık (mükemmel kalibrasyon)
        records.append(
            PredictionRecord(
                symbol="TEST",
                prediction_date=date(2026, 1, 1),
                target_column="target_3d_5pct",
                predicted_probability=0.9,
                confidence_score=conf,
                actual_outcome=actual,
            )
        )
    return records


def _overconfident_records(n: int = 500, seed: int = 42) -> list[PredictionRecord]:
    rng = random.Random(seed)
    records = []
    for _ in range(n):
        conf = rng.uniform(0, 100)
        true_accuracy = (conf / 100) * 0.7  # kasıtlı %30 overconfidence
        actual = rng.random() < true_accuracy
        records.append(
            PredictionRecord(
                symbol="TEST",
                prediction_date=date(2026, 1, 1),
                target_column="target_3d_5pct",
                predicted_probability=0.9,
                confidence_score=conf,
                actual_outcome=actual,
            )
        )
    return records


def test_build_report_produces_bins_covering_all_records() -> None:
    records = _well_calibrated_records(n=200)
    report = ConfidenceCalibrator().build_report(records)
    assert sum(b.sample_size for b in report.bins) == 200


def test_well_calibrated_scenario_has_low_ece() -> None:
    records = _well_calibrated_records()
    report = ConfidenceCalibrator().build_report(records)
    assert report.expected_calibration_error < 0.10


def test_overconfident_scenario_is_detected() -> None:
    records = _overconfident_records()
    report = ConfidenceCalibrator().build_report(records)
    assert report.is_overconfident_overall is True
    assert report.expected_calibration_error > 0.05


def test_calibration_gap_sign_indicates_overconfidence() -> None:
    records = _overconfident_records()
    report = ConfidenceCalibrator().build_report(records)
    high_confidence_bins = [b for b in report.bins if b.bin_lower >= 70]
    assert all(b.calibration_gap > 0 for b in high_confidence_bins)


def test_suggest_recalibration_map_returns_bin_accuracy_lookup() -> None:
    records = _overconfident_records()
    calibrator = ConfidenceCalibrator()
    report = calibrator.build_report(records)
    recal_map = calibrator.suggest_recalibration_map(report)
    assert len(recal_map) == len(report.bins)
    for value in recal_map.values():
        assert 0 <= value <= 100


def test_brier_score_perfect_predictions_is_zero() -> None:
    records = [
        PredictionRecord(
            symbol="TEST",
            prediction_date=date(2026, 1, 1),
            target_column="t",
            predicted_probability=1.0,
            confidence_score=100,
            actual_outcome=True,
        ),
        PredictionRecord(
            symbol="TEST",
            prediction_date=date(2026, 1, 1),
            target_column="t",
            predicted_probability=0.0,
            confidence_score=100,
            actual_outcome=False,
        ),
    ]
    assert ConfidenceCalibrator().brier_score(records) == pytest.approx(0.0)


def test_brier_score_worst_case_is_one() -> None:
    records = [
        PredictionRecord(
            symbol="TEST",
            prediction_date=date(2026, 1, 1),
            target_column="t",
            predicted_probability=1.0,
            confidence_score=100,
            actual_outcome=False,
        ),
    ]
    assert ConfidenceCalibrator().brier_score(records) == pytest.approx(1.0)


def test_brier_score_empty_list_is_zero() -> None:
    assert ConfidenceCalibrator().brier_score([]) == 0.0


def test_wilson_adjusted_confidence_is_more_conservative_than_raw_rate() -> None:
    raw_rate = 9 / 10
    adjusted = wilson_adjusted_confidence(9, 10)
    assert adjusted < raw_rate


def test_wilson_adjusted_confidence_zero_n_returns_zero() -> None:
    assert wilson_adjusted_confidence(0, 0) == 0.0


def test_wilson_adjusted_confidence_converges_with_large_sample() -> None:
    # Büyük örneklemde Wilson-ayarlı değer, ham orana çok daha yakın olmalı.
    small_gap = (9 / 10) - wilson_adjusted_confidence(9, 10)
    large_gap = (900 / 1000) - wilson_adjusted_confidence(900, 1000)
    assert large_gap < small_gap
