from __future__ import annotations

import numpy as np
import pandas as pd
import pytest

from ai_engine.patterns.discovery import (
    PatternDiscoveryEngine,
    discretize_features,
    filter_significant_patterns,
    rank_patterns,
)


@pytest.fixture
def correlated_dataset() -> tuple[pd.DataFrame, pd.Series]:
    """RSI düşükken VE hacim yüksekken hedefin gerçekleşme olasılığının
    yapay olarak artırıldığı, bilinen bir örüntü içeren sentetik veri seti.
    """
    rng = np.random.default_rng(7)
    n = 600
    rsi = rng.uniform(0, 100, n)
    relative_volume = rng.uniform(0.3, 3.0, n)
    base_prob = 0.3 + 0.4 * (rsi < 30) * (relative_volume > 1.5)
    target = (rng.uniform(0, 1, n) < base_prob).astype(float)

    df = pd.DataFrame({"rsi_14": rsi, "relative_volume_20": relative_volume})
    return df, pd.Series(target)


def test_discretize_features_produces_requested_bin_count() -> None:
    df = pd.DataFrame({"x": np.arange(100, dtype=float)})
    result = discretize_features(df, ["x"], bins=5, labels=("a", "b", "c", "d", "e"))
    assert set(result["x"].dropna().unique()) <= {"a", "b", "c", "d", "e"}


def test_discretize_features_mismatched_labels_raises() -> None:
    df = pd.DataFrame({"x": np.arange(100, dtype=float)})
    with pytest.raises(ValueError, match="labels uzunluğu"):
        discretize_features(df, ["x"], bins=5, labels=("a", "b"))


def test_discretize_features_handles_constant_column_gracefully() -> None:
    df = pd.DataFrame({"x": [1.0] * 50})
    result = discretize_features(df, ["x"], bins=5)
    assert result["x"].isna().all()


def test_discover_single_patterns_finds_known_relationship(
    correlated_dataset: tuple[pd.DataFrame, pd.Series],
) -> None:
    df, target = correlated_dataset
    binned = discretize_features(df, ["rsi_14", "relative_volume_20"], bins=5)
    engine = PatternDiscoveryEngine(min_support=20)

    patterns = engine.discover_single_patterns(binned, target, "target_test")

    assert len(patterns) > 0
    for pattern in patterns:
        assert pattern.sample_size >= 20
        assert 0.0 <= pattern.precision <= 1.0
        assert 0.0 <= pattern.recall <= 1.0


def test_discover_pair_patterns_finds_injected_relationship(
    correlated_dataset: tuple[pd.DataFrame, pd.Series],
) -> None:
    df, target = correlated_dataset
    binned = discretize_features(df, ["rsi_14", "relative_volume_20"], bins=5)
    engine = PatternDiscoveryEngine(min_support=20)

    patterns = engine.discover_pair_patterns(binned, target, "target_test")
    assert len(patterns) > 0

    top = rank_patterns(patterns, by="lift")[0]
    # Enjekte edilen örüntü: RSI düşük + hacim yüksek -> yüksek lift
    assert top.lift > 1.0
    assert top.p_value < 0.05


def test_filter_significant_patterns_excludes_weak_patterns(
    correlated_dataset: tuple[pd.DataFrame, pd.Series],
) -> None:
    df, target = correlated_dataset
    binned = discretize_features(df, ["rsi_14", "relative_volume_20"], bins=5)
    engine = PatternDiscoveryEngine(min_support=20)
    patterns = engine.discover_pair_patterns(binned, target, "target_test")

    significant = filter_significant_patterns(patterns, alpha=0.05, min_lift=1.0)

    assert len(significant) <= len(patterns)
    assert all(p.p_value < 0.05 and p.lift > 1.0 for p in significant)


def test_discover_triple_patterns_runs_without_error() -> None:
    rng = np.random.default_rng(3)
    n = 800
    df = pd.DataFrame(
        {
            "f1": rng.uniform(0, 100, n),
            "f2": rng.uniform(0, 100, n),
            "f3": rng.uniform(0, 100, n),
        }
    )
    target = pd.Series((rng.uniform(0, 1, n) < 0.4).astype(float))
    binned = discretize_features(df, ["f1", "f2", "f3"], bins=3, labels=("düşük", "orta", "yüksek"))

    engine = PatternDiscoveryEngine(min_support=15)
    patterns = engine.discover_triple_patterns(binned, target, "target_test")

    assert isinstance(patterns, list)
    for pattern in patterns:
        assert len(pattern.conditions) == 3
        assert pattern.pattern_type == "triple"


def test_discover_sequential_patterns_with_sufficient_data() -> None:
    rng = np.random.default_rng(3)
    n = 2000
    df = pd.DataFrame({"rsi_14": rng.uniform(0, 100, n)})
    target = pd.Series((rng.uniform(0, 1, n) < 0.4).astype(float))
    binned = discretize_features(df, ["rsi_14"], bins=5)

    engine = PatternDiscoveryEngine(min_support=5)
    patterns = engine.discover_sequential_patterns(binned, target, "t", "rsi_14", sequence_length=3)

    assert len(patterns) > 0
    for pattern in patterns:
        assert pattern.pattern_type == "sequential"
        assert "ardışık" in pattern.conditions[0].feature_name


def test_rank_patterns_sorts_descending_by_lift(
    correlated_dataset: tuple[pd.DataFrame, pd.Series],
) -> None:
    df, target = correlated_dataset
    binned = discretize_features(df, ["rsi_14", "relative_volume_20"], bins=5)
    engine = PatternDiscoveryEngine(min_support=20)
    patterns = engine.discover_pair_patterns(binned, target, "target_test")

    ranked = rank_patterns(patterns, by="lift")

    lifts = [p.lift for p in ranked]
    assert lifts == sorted(lifts, reverse=True)


def test_pattern_result_description_is_readable(
    correlated_dataset: tuple[pd.DataFrame, pd.Series],
) -> None:
    df, target = correlated_dataset
    binned = discretize_features(df, ["rsi_14"], bins=5)
    engine = PatternDiscoveryEngine(min_support=20)
    patterns = engine.discover_single_patterns(binned, target, "target_test")

    assert len(patterns) > 0
    description = patterns[0].description
    assert "target_test" in description
    assert "n=" in description
