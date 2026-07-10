from __future__ import annotations

from datetime import date

from ai_engine.accuracy.models import ErrorCategory, PredictionRecord


def _make_record(
    predicted_probability: float, actual_outcome: bool, confidence: float = 50.0
) -> PredictionRecord:
    return PredictionRecord(
        symbol="THYAO",
        prediction_date=date(2026, 1, 1),
        target_column="target_3d_5pct",
        predicted_probability=predicted_probability,
        confidence_score=confidence,
        actual_outcome=actual_outcome,
    )


def test_predicted_positive_true_when_probability_above_half() -> None:
    record = _make_record(0.6, True)
    assert record.predicted_positive is True


def test_predicted_positive_false_when_probability_below_half() -> None:
    record = _make_record(0.4, True)
    assert record.predicted_positive is False


def test_is_correct_true_when_prediction_matches_outcome() -> None:
    record = _make_record(0.7, True)
    assert record.is_correct is True


def test_is_correct_false_when_prediction_does_not_match_outcome() -> None:
    record = _make_record(0.7, False)
    assert record.is_correct is False


def test_is_high_confidence_threshold() -> None:
    assert _make_record(0.6, True, confidence=70.0).is_high_confidence is True
    assert _make_record(0.6, True, confidence=69.9).is_high_confidence is False


def test_error_category_has_expected_members() -> None:
    expected = {
        "WRONG_TECHNICAL_SIGNAL",
        "WRONG_VOLUME_SIGNAL",
        "NEWS_IMPACT",
        "MACRO_IMPACT",
        "EXCESSIVE_VOLATILITY",
        "LOW_DATA_QUALITY",
        "OVERCONFIDENT_MODEL",
        "OTHER",
    }
    assert {member.name for member in ErrorCategory} == expected
