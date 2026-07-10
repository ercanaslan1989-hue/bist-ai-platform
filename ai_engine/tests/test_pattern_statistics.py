from __future__ import annotations

import pytest

from ai_engine.patterns.statistics import (
    f1_score,
    lift,
    precision,
    recall,
    two_proportion_z_test,
    wilson_confidence_interval,
    z_score,
)


def test_precision_basic() -> None:
    assert precision(80, 100) == pytest.approx(0.8)


def test_precision_zero_predicted_returns_zero() -> None:
    assert precision(0, 0) == 0.0


def test_recall_basic() -> None:
    assert recall(80, 200) == pytest.approx(0.4)


def test_recall_zero_actual_returns_zero() -> None:
    assert recall(0, 0) == 0.0


def test_f1_score_harmonic_mean() -> None:
    result = f1_score(0.8, 0.4)
    expected = 2 * 0.8 * 0.4 / (0.8 + 0.4)
    assert result == pytest.approx(expected)


def test_f1_score_zero_when_both_zero() -> None:
    assert f1_score(0.0, 0.0) == 0.0


def test_lift_greater_than_one_when_pattern_increases_target_rate() -> None:
    result = lift(
        count_pattern_and_target=71, count_pattern=100, count_target=500, total_count=1000
    )
    assert result == pytest.approx(0.71 / 0.5)


def test_lift_equals_one_when_independent() -> None:
    # pattern oranı == baz oran -> lift == 1
    result = lift(
        count_pattern_and_target=50, count_pattern=100, count_target=500, total_count=1000
    )
    assert result == pytest.approx(1.0)


def test_lift_zero_when_no_pattern_occurrences() -> None:
    assert lift(0, 0, 500, 1000) == 0.0


def test_wilson_confidence_interval_contains_point_estimate() -> None:
    lower, upper = wilson_confidence_interval(71, 100)
    assert 0.0 <= lower < 0.71 < upper <= 1.0


def test_wilson_confidence_interval_narrows_with_larger_sample() -> None:
    small_lower, small_upper = wilson_confidence_interval(71, 100)
    large_lower, large_upper = wilson_confidence_interval(710, 1000)
    assert (large_upper - large_lower) < (small_upper - small_lower)


def test_wilson_confidence_interval_handles_zero_n() -> None:
    assert wilson_confidence_interval(0, 0) == (0.0, 0.0)


def test_z_score_basic() -> None:
    assert z_score(75, 50, 10) == pytest.approx(2.5)


def test_z_score_zero_std_returns_zero() -> None:
    assert z_score(75, 50, 0) == 0.0


def test_two_proportion_z_test_detects_significant_difference() -> None:
    result = two_proportion_z_test(count1=71, n1=100, count2=50, n2=100)
    assert result.p_value < 0.05


def test_two_proportion_z_test_no_difference_high_p_value() -> None:
    result = two_proportion_z_test(count1=50, n1=100, count2=50, n2=100)
    assert result.p_value == pytest.approx(1.0, abs=1e-6)
    assert result.z_statistic == pytest.approx(0.0, abs=1e-6)


def test_two_proportion_z_test_handles_zero_sample_size() -> None:
    result = two_proportion_z_test(0, 0, 5, 10)
    assert result.p_value == 1.0
    assert result.z_statistic == 0.0
