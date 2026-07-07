from __future__ import annotations

import pandas as pd
import pytest

from ai_engine.targets import (
    DEFAULT_HORIZONS,
    DEFAULT_THRESHOLDS,
    TargetSpec,
    generate_all_targets,
    generate_binary_target,
    generate_forward_return,
    list_target_specs,
)


@pytest.fixture
def close_series() -> pd.Series:
    return pd.Series([100, 102, 105, 103, 110, 108, 115, 120, 118, 125], dtype="float64")


def test_generate_forward_return_computes_correct_percentage(close_series: pd.Series) -> None:
    result = generate_forward_return(close_series, horizon_days=3)
    expected_first = (103 - 100) / 100 * 100
    assert result.iloc[0] == pytest.approx(expected_first)


def test_generate_forward_return_has_nan_tail(close_series: pd.Series) -> None:
    result = generate_forward_return(close_series, horizon_days=3)
    assert result.iloc[-3:].isna().all()
    assert result.iloc[:-3].notna().all()


def test_generate_binary_target_positive_threshold(close_series: pd.Series) -> None:
    result = generate_binary_target(close_series, horizon_days=3, threshold_pct=3.0)
    assert result.iloc[0] == 1.0  # %3 tam eşiği karşılıyor
    assert result.iloc[2] == 0.0  # (103->110)=%2.86 < %3


def test_generate_binary_target_negative_threshold_means_decline() -> None:
    close = pd.Series([100.0, 95.0, 110.0])
    result = generate_binary_target(close, horizon_days=1, threshold_pct=-3.0)
    assert result.iloc[0] == 1.0  # -5% <= -3% eşik karşılandı
    assert result.iloc[1] == 0.0  # +15.8% düşüş değil


def test_generate_binary_target_nan_where_forward_return_nan(close_series: pd.Series) -> None:
    result = generate_binary_target(close_series, horizon_days=3, threshold_pct=5.0)
    assert result.iloc[-1:].isna().all()


def test_generate_all_targets_produces_expected_column_count(close_series: pd.Series) -> None:
    result = generate_all_targets(close_series)
    assert result.shape[1] == len(DEFAULT_HORIZONS) * len(DEFAULT_THRESHOLDS)


def test_generate_all_targets_custom_horizons_and_thresholds(close_series: pd.Series) -> None:
    result = generate_all_targets(close_series, horizons=(1, 2), thresholds=(2.0,))
    assert result.shape[1] == 2
    assert "target_1d_2_0pct" in result.columns
    assert "target_2d_2_0pct" in result.columns


def test_target_spec_column_name_format() -> None:
    spec = TargetSpec(horizon_days=5, threshold_pct=10.0)
    assert spec.column_name == "target_5d_10_0pct"


def test_list_target_specs_returns_expected_count() -> None:
    specs = list_target_specs()
    assert len(specs) == len(DEFAULT_HORIZONS) * len(DEFAULT_THRESHOLDS)
    assert all(isinstance(s, TargetSpec) for s in specs)
