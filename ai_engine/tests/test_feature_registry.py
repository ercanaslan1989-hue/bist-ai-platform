from __future__ import annotations

import pandas as pd
import pytest

from ai_engine.features.registry import (
    FEATURE_COLUMNS,
    REQUIRED_OHLCV_COLUMNS,
    compute_price_features,
)


def test_compute_price_features_returns_all_expected_columns(synthetic_ohlcv: pd.DataFrame) -> None:
    features = compute_price_features(synthetic_ohlcv)
    missing = [c for c in FEATURE_COLUMNS if c not in features.columns]
    assert missing == []


def test_compute_price_features_preserves_row_count(synthetic_ohlcv: pd.DataFrame) -> None:
    features = compute_price_features(synthetic_ohlcv)
    assert len(features) == len(synthetic_ohlcv)


def test_compute_price_features_last_row_has_no_nan_with_enough_history(
    synthetic_ohlcv: pd.DataFrame,
) -> None:
    features = compute_price_features(synthetic_ohlcv)
    last_row = features.iloc[-1]
    nan_columns = last_row[last_row.isna()].index.tolist()
    assert nan_columns == []


def test_compute_price_features_raises_on_missing_columns() -> None:
    df = pd.DataFrame({"open": [1, 2], "close": [1, 2]})
    with pytest.raises(ValueError, match="eksik kolonlar"):
        compute_price_features(df)


def test_compute_price_features_raises_on_empty_dataframe() -> None:
    df = pd.DataFrame(columns=list(REQUIRED_OHLCV_COLUMNS))
    with pytest.raises(ValueError, match="Boş"):
        compute_price_features(df)


def test_compute_price_features_rsi_bounded(synthetic_ohlcv: pd.DataFrame) -> None:
    features = compute_price_features(synthetic_ohlcv)
    valid = features["rsi_14"].dropna()
    assert (valid >= 0).all()
    assert (valid <= 100).all()


def test_compute_price_features_cmf_bounded(synthetic_ohlcv: pd.DataFrame) -> None:
    features = compute_price_features(synthetic_ohlcv)
    valid = features["institutional_money_inflow_20"].dropna()
    assert (valid >= -1.0001).all()
    assert (valid <= 1.0001).all()
