from __future__ import annotations

import numpy as np
import pandas as pd
import pytest

from ai_engine.features.registry import compute_price_features
from ai_engine.patterns.discovery import FeatureCondition, PatternResult
from ai_engine.scoring.engine import AIScoringEngine, ScoreResult


def _make_pattern(
    precision: float, lift: float, p_value: float = 0.01, sample_size: int = 200
) -> PatternResult:
    return PatternResult(
        conditions=(FeatureCondition("rsi_14", "düşük"),),
        pattern_type="single",
        target_column="target_3d_5pct",
        sample_size=sample_size,
        target_positive_count=int(precision * sample_size),
        baseline_rate=0.5,
        precision=precision,
        recall=0.3,
        f1=0.4,
        lift=lift,
        wilson_lower=max(precision - 0.1, 0),
        wilson_upper=min(precision + 0.1, 1),
        z_statistic=3.0,
        p_value=p_value,
    )


def test_scoring_engine_rejects_invalid_weight_sum() -> None:
    with pytest.raises(ValueError, match="Ağırlıkların toplamı"):
        AIScoringEngine(weights={"trend_score": 0.5, "volume_score": 0.6})


def test_trend_score_bounded(uptrend_ohlcv: pd.DataFrame) -> None:
    features = compute_price_features(uptrend_ohlcv)
    engine = AIScoringEngine()
    score = engine.trend_score(features)
    assert 0 <= score <= 100


def test_trend_score_high_for_strong_uptrend(uptrend_ohlcv: pd.DataFrame) -> None:
    features = compute_price_features(uptrend_ohlcv)
    engine = AIScoringEngine()
    score = engine.trend_score(features)
    assert score > 50


def test_volume_score_high_for_volume_surge_and_rising_obv() -> None:
    engine = AIScoringEngine()
    obv = np.concatenate([np.zeros(10), np.cumsum(np.ones(20))])
    features = pd.DataFrame({"relative_volume_20": [1.0] * 29 + [3.0], "obv": obv})
    score = engine.volume_score(features)
    assert score > 50


def test_volume_score_low_for_low_volume_and_falling_obv() -> None:
    engine = AIScoringEngine()
    obv = np.concatenate([np.cumsum(np.ones(10)), np.cumsum(-np.ones(20)) + 10])
    features = pd.DataFrame({"relative_volume_20": [1.0] * 29 + [0.3], "obv": obv})
    score = engine.volume_score(features)
    assert score < 50


def test_fresh_money_score_bounded(synthetic_ohlcv: pd.DataFrame) -> None:
    features = compute_price_features(synthetic_ohlcv)
    engine = AIScoringEngine()
    score = engine.fresh_money_score(features)
    assert 0 <= score <= 100


def test_risk_score_bounded(synthetic_ohlcv: pd.DataFrame) -> None:
    features = compute_price_features(synthetic_ohlcv)
    engine = AIScoringEngine()
    score = engine.risk_score(features)
    assert 0 <= score <= 100


def test_pattern_score_no_patterns_returns_neutral() -> None:
    engine = AIScoringEngine()
    assert engine.pattern_score([]) == 50.0


def test_pattern_score_weighted_by_lift() -> None:
    engine = AIScoringEngine()
    strong_pattern = _make_pattern(precision=0.8, lift=2.0)
    weak_pattern = _make_pattern(precision=0.3, lift=0.5)
    score = engine.pattern_score([strong_pattern, weak_pattern])
    # Lift-ağırlıklı ortalama, güçlü örüntüye (daha yüksek lift) daha yakın olmalı
    assert score > 55


def test_confidence_score_no_patterns_returns_zero() -> None:
    engine = AIScoringEngine()
    assert engine.confidence_score([]) == 0.0


def test_confidence_score_higher_for_larger_sample_and_lower_p_value() -> None:
    engine = AIScoringEngine()
    strong = _make_pattern(precision=0.7, lift=1.4, p_value=0.0001, sample_size=1000)
    weak = _make_pattern(precision=0.7, lift=1.4, p_value=0.4, sample_size=20)
    assert engine.confidence_score([strong]) > engine.confidence_score([weak])


def test_compute_ai_score_bounded() -> None:
    engine = AIScoringEngine()
    score = engine.compute_ai_score(
        {"trend_score": 80, "volume_score": 70, "pattern_score": 60, "fresh_money_score": 50},
        risk_score=30,
    )
    assert 0 <= score <= 100


def test_compute_ai_score_reduced_by_high_risk() -> None:
    engine = AIScoringEngine()
    components = {
        "trend_score": 80,
        "volume_score": 70,
        "pattern_score": 60,
        "fresh_money_score": 50,
    }
    low_risk_score = engine.compute_ai_score(components, risk_score=0)
    high_risk_score = engine.compute_ai_score(components, risk_score=100)
    assert high_risk_score < low_risk_score


def test_score_instrument_returns_complete_result(synthetic_ohlcv: pd.DataFrame) -> None:
    features = compute_price_features(synthetic_ohlcv)
    engine = AIScoringEngine()
    patterns = [_make_pattern(precision=0.7, lift=1.4)]

    result = engine.score_instrument(features, patterns)

    assert isinstance(result, ScoreResult)
    assert 0 <= result.ai_score <= 100
    assert 0 <= result.confidence_score <= 100
    assert 0 <= result.risk_score <= 100
    assert result.matched_pattern_count == 1
