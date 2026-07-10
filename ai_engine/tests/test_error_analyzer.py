from __future__ import annotations

from datetime import date

from ai_engine.accuracy.error_analyzer import ErrorAnalyzer
from ai_engine.accuracy.models import ErrorCategory, PredictionRecord


def _record(**overrides: object) -> PredictionRecord:
    defaults: dict[str, object] = {
        "symbol": "THYAO",
        "prediction_date": date(2026, 1, 1),
        "target_column": "target_3d_5pct",
        "predicted_probability": 0.7,
        "confidence_score": 50.0,
        "actual_outcome": False,
        "component_scores": {"trend_score": 55, "risk_score": 30, "volume_score": 40},
        "matched_pattern_count": 5,
    }
    defaults.update(overrides)
    return PredictionRecord(**defaults)  # type: ignore[arg-type]


def test_analyze_returns_none_for_correct_prediction() -> None:
    record = _record(predicted_probability=0.7, actual_outcome=True)
    assert ErrorAnalyzer().analyze(record) is None


def test_analyze_detects_overconfident_model() -> None:
    record = _record(confidence_score=85.0, actual_outcome=False)
    result = ErrorAnalyzer().analyze(record)
    assert result is not None
    assert result.category == ErrorCategory.OVERCONFIDENT_MODEL


def test_analyze_detects_low_data_quality() -> None:
    record = _record(confidence_score=40.0, matched_pattern_count=1, actual_outcome=False)
    result = ErrorAnalyzer().analyze(record)
    assert result is not None
    assert result.category == ErrorCategory.LOW_DATA_QUALITY


def test_analyze_detects_excessive_volatility() -> None:
    record = _record(
        confidence_score=40.0,
        matched_pattern_count=5,
        component_scores={"trend_score": 55, "risk_score": 80, "volume_score": 40},
        actual_outcome=False,
    )
    result = ErrorAnalyzer().analyze(record)
    assert result is not None
    assert result.category == ErrorCategory.EXCESSIVE_VOLATILITY


def test_analyze_detects_wrong_technical_signal_for_bullish_call() -> None:
    record = _record(
        predicted_probability=0.7,
        confidence_score=40.0,
        matched_pattern_count=5,
        component_scores={"trend_score": 20, "risk_score": 30, "volume_score": 40},
        actual_outcome=False,
    )
    result = ErrorAnalyzer().analyze(record)
    assert result is not None
    assert result.category == ErrorCategory.WRONG_TECHNICAL_SIGNAL


def test_analyze_detects_wrong_technical_signal_for_bearish_call() -> None:
    record = _record(
        predicted_probability=0.3,
        confidence_score=40.0,
        matched_pattern_count=5,
        component_scores={"trend_score": 80, "risk_score": 30, "volume_score": 40},
        actual_outcome=True,
    )
    result = ErrorAnalyzer().analyze(record)
    assert result is not None
    assert result.category == ErrorCategory.WRONG_TECHNICAL_SIGNAL


def test_analyze_detects_wrong_volume_signal() -> None:
    record = _record(
        predicted_probability=0.7,
        confidence_score=40.0,
        matched_pattern_count=5,
        component_scores={"trend_score": 55, "risk_score": 30, "volume_score": 80},
        actual_outcome=False,
    )
    result = ErrorAnalyzer().analyze(record)
    assert result is not None
    assert result.category == ErrorCategory.WRONG_VOLUME_SIGNAL


def test_analyze_falls_back_to_other_when_unclassifiable() -> None:
    record = _record(
        predicted_probability=0.7,
        confidence_score=40.0,
        matched_pattern_count=5,
        component_scores={"trend_score": 55, "risk_score": 30, "volume_score": 40},
        actual_outcome=False,
    )
    result = ErrorAnalyzer().analyze(record)
    assert result is not None
    assert result.category == ErrorCategory.OTHER


def test_analyze_batch_only_includes_failed_predictions() -> None:
    records = [
        _record(actual_outcome=True),  # doğru -> hariç
        _record(confidence_score=85.0, actual_outcome=False),
    ]
    results = ErrorAnalyzer().analyze_batch(records)
    assert len(results) == 1


def test_category_distribution_counts_all_categories() -> None:
    records = [
        _record(confidence_score=85.0, actual_outcome=False),
        _record(confidence_score=85.0, actual_outcome=False),
    ]
    results = ErrorAnalyzer().analyze_batch(records)
    distribution = ErrorAnalyzer().category_distribution(results)
    assert distribution[ErrorCategory.OVERCONFIDENT_MODEL] == 2
    assert set(distribution.keys()) == set(ErrorCategory)


def test_analysis_is_deterministic() -> None:
    record = _record(confidence_score=85.0, actual_outcome=False)
    analyzer = ErrorAnalyzer()
    result1 = analyzer.analyze(record)
    result2 = analyzer.analyze(record)
    assert result1 is not None and result2 is not None
    assert result1.category == result2.category
