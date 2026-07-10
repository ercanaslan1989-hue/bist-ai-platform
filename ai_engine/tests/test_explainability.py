from __future__ import annotations

import pandas as pd

from ai_engine.explainability.explainer import (
    DISCLAIMER,
    generate_bullets,
    generate_explanation,
)
from ai_engine.features.registry import compute_price_features
from ai_engine.patterns.discovery import FeatureCondition, PatternResult
from ai_engine.scoring.engine import AIScoringEngine


def _make_pattern() -> PatternResult:
    return PatternResult(
        conditions=(FeatureCondition("rsi_14", "düşük"),),
        pattern_type="single",
        target_column="target_3d_5pct",
        sample_size=420,
        target_positive_count=298,
        baseline_rate=0.5,
        precision=0.71,
        recall=0.3,
        f1=0.42,
        lift=1.42,
        wilson_lower=0.66,
        wilson_upper=0.75,
        z_statistic=4.5,
        p_value=0.0001,
    )


def test_generate_explanation_includes_symbol_and_disclaimer(uptrend_ohlcv: pd.DataFrame) -> None:
    features = compute_price_features(uptrend_ohlcv)
    engine = AIScoringEngine()
    score = engine.score_instrument(features, [_make_pattern()])

    explanation = generate_explanation("THYAO", features, score, [_make_pattern()])

    assert "THYAO" in explanation
    assert DISCLAIMER in explanation


def test_generate_explanation_never_contains_buy_sell_language(uptrend_ohlcv: pd.DataFrame) -> None:
    features = compute_price_features(uptrend_ohlcv)
    engine = AIScoringEngine()
    patterns = [_make_pattern()]
    score = engine.score_instrument(features, patterns)

    explanation = generate_explanation("THYAO", features, score, patterns).lower()

    forbidden_words = {"al", "sat", "buy", "sell", "alın", "satın"}
    words = set(explanation.replace(".", "").replace(",", "").split())
    assert not (words & forbidden_words)


def test_generate_bullets_includes_pattern_bullet_when_matched(uptrend_ohlcv: pd.DataFrame) -> None:
    features = compute_price_features(uptrend_ohlcv)
    engine = AIScoringEngine()
    patterns = [_make_pattern()]
    score = engine.score_instrument(features, patterns)

    bullets = generate_bullets(features, score, patterns)

    assert any(b.category == "pattern" for b in bullets)


def test_generate_bullets_includes_volume_bullet_for_volume_surge() -> None:
    n = 30
    features = pd.DataFrame(
        {
            "close": [100.0] * n,
            "ema_20": [100.0] * n,
            "ema_50": [99.0] * n,
            "rsi_14": [55.0] * n,
            "macd_histogram": [0.1] * n,
            "relative_volume_20": [1.0] * (n - 1) + [2.5],
            "fresh_money_inflow_5": [0.0] * n,
        }
    )
    from ai_engine.scoring.engine import ScoreResult

    score = ScoreResult(
        ai_score=60,
        confidence_score=50,
        risk_score=30,
        fresh_money_score=50,
        trend_score=60,
        volume_score=70,
        pattern_score=50,
    )
    bullets = generate_bullets(features, score, [])
    assert any(b.category == "volume" for b in bullets)


def test_generate_explanation_handles_no_signals_gracefully() -> None:
    n = 30
    features = pd.DataFrame(
        {
            "close": [100.0] * n,
            "ema_20": [100.0] * n,
            "ema_50": [100.0] * n,
            "rsi_14": [50.0] * n,
            "macd_histogram": [0.0] * n,
            "relative_volume_20": [1.0] * n,
            "fresh_money_inflow_5": [0.0] * n,
        }
    )
    from ai_engine.scoring.engine import ScoreResult

    score = ScoreResult(
        ai_score=50,
        confidence_score=0,
        risk_score=20,
        fresh_money_score=50,
        trend_score=50,
        volume_score=50,
        pattern_score=50,
    )
    explanation = generate_explanation("TEST", features, score, [])
    assert "TEST" in explanation
    assert DISCLAIMER in explanation
