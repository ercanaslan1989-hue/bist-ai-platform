from __future__ import annotations

import numpy as np
import pandas as pd
import pytest

from ai_engine.validation.walk_forward import (
    LookAheadBiasError,
    WalkForwardValidator,
    assert_chronological_order,
    assert_no_index_overlap,
    assert_train_precedes_test,
    expanding_window_split,
    rolling_window_split,
)


def test_assert_chronological_order_passes_for_sorted_dates() -> None:
    dates = pd.Series(pd.date_range("2020-01-01", periods=100))
    assert_chronological_order(dates)  # hata fırlatmamalı


def test_assert_chronological_order_raises_for_unsorted_dates() -> None:
    dates = pd.Series([pd.Timestamp("2020-01-05"), pd.Timestamp("2020-01-02")])
    with pytest.raises(LookAheadBiasError):
        assert_chronological_order(dates)


def test_assert_no_index_overlap_passes_for_disjoint_sets() -> None:
    assert_no_index_overlap(np.array([1, 2, 3]), np.array([4, 5, 6]))  # hata fırlatmamalı


def test_assert_no_index_overlap_raises_for_overlapping_sets() -> None:
    with pytest.raises(LookAheadBiasError):
        assert_no_index_overlap(np.array([1, 2, 3]), np.array([3, 4, 5]))


def test_assert_train_precedes_test_passes_when_ordered() -> None:
    assert_train_precedes_test(np.array([1, 2, 3]), np.array([4, 5, 6]))  # hata fırlatmamalı


def test_assert_train_precedes_test_raises_when_out_of_order() -> None:
    with pytest.raises(LookAheadBiasError):
        assert_train_precedes_test(np.array([1, 2, 10]), np.array([5, 6, 7]))


def test_rolling_window_split_produces_fixed_size_windows() -> None:
    folds = list(rolling_window_split(100, train_size=50, test_size=10, step=10))
    assert len(folds) > 0
    for fold in folds:
        assert len(fold.train_indices) == 50
        assert len(fold.test_indices) == 10
        assert_no_index_overlap(fold.train_indices, fold.test_indices)
        assert_train_precedes_test(fold.train_indices, fold.test_indices)


def test_rolling_window_split_rejects_invalid_params() -> None:
    with pytest.raises(ValueError):
        list(rolling_window_split(100, train_size=0, test_size=10, step=10))


def test_expanding_window_split_grows_train_size() -> None:
    folds = list(expanding_window_split(100, initial_train_size=40, test_size=10, step=10))
    assert len(folds) > 1
    assert len(folds[0].train_indices) < len(folds[-1].train_indices)
    for fold in folds:
        assert_no_index_overlap(fold.train_indices, fold.test_indices)
        assert_train_precedes_test(fold.train_indices, fold.test_indices)


def test_expanding_window_split_rejects_invalid_params() -> None:
    with pytest.raises(ValueError):
        list(expanding_window_split(100, initial_train_size=0, test_size=10, step=10))


def test_walk_forward_validator_detects_stable_pattern() -> None:
    rng = np.random.default_rng(1)
    n = 500
    condition = rng.uniform(0, 1, n) < 0.2
    target = pd.Series((rng.uniform(0, 1, n) < (0.3 + 0.4 * condition)).astype(float))
    pattern_mask = pd.Series(condition)

    validator = WalkForwardValidator()
    folds = expanding_window_split(n, initial_train_size=200, test_size=50, step=50)
    report = validator.validate_pattern(pattern_mask, target, folds)

    assert len(report.fold_results) > 0
    assert report.mean_test_precision > 0.4  # kalıcı örüntü, test'te de yüksek olmalı


def test_walk_forward_report_is_stable_property() -> None:
    rng = np.random.default_rng(2)
    n = 400
    pattern_mask = pd.Series(rng.uniform(0, 1, n) < 0.3)
    # Hedef, örüntüden tamamen bağımsız (gerçek bir örüntü yok) -> düşük drift beklenir
    target = pd.Series((rng.uniform(0, 1, n) < 0.4).astype(float))

    validator = WalkForwardValidator()
    folds = rolling_window_split(n, train_size=150, test_size=50, step=50)
    report = validator.validate_pattern(pattern_mask, target, folds)

    assert isinstance(report.is_stable, bool)


def test_walk_forward_report_empty_when_no_folds() -> None:
    validator = WalkForwardValidator()
    report = validator.validate_pattern(pd.Series([True, False]), pd.Series([1.0, 0.0]), iter([]))
    assert report.fold_results == []
    assert report.mean_test_precision == 0.0
    assert report.mean_precision_drift == 0.0
