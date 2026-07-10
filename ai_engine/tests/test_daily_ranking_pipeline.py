from __future__ import annotations

import numpy as np
import pandas as pd
import pytest

from ai_engine.patterns.discovery import FeatureCondition, PatternResult
from ai_engine.pipeline.daily_ranking import DailyRankingPipeline


def _make_ohlcv(seed: int, *, trend: float = 0.2, n: int = 250) -> pd.DataFrame:
    rng = np.random.default_rng(seed)
    close = 100 + np.cumsum(rng.normal(trend, 1.5, n))
    close = np.maximum(close, 1)
    high = close + rng.uniform(0.5, 2, n)
    low = close - rng.uniform(0.5, 2, n)
    open_ = low + rng.uniform(0, 1, n) * (high - low)
    volume = rng.integers(500_000, 2_000_000, n)
    return pd.DataFrame({"open": open_, "high": high, "low": low, "close": close, "volume": volume})


@pytest.fixture
def multi_symbol_ohlcv() -> dict[str, pd.DataFrame]:
    return {
        "THYAO": _make_ohlcv(1, trend=0.4),
        "GARAN": _make_ohlcv(2, trend=-0.1),
        "TOOSHORT": pd.DataFrame(
            {"open": [1, 2], "high": [1, 2], "low": [1, 2], "close": [1, 2], "volume": [1, 2]}
        ),
    }


def test_pipeline_processes_valid_symbols(multi_symbol_ohlcv: dict[str, pd.DataFrame]) -> None:
    pipeline = DailyRankingPipeline(min_bars_required=200)
    report = pipeline.run(multi_symbol_ohlcv)

    assert report.total_processed == 2
    assert "THYAO" in report.instrument_reports
    assert "GARAN" in report.instrument_reports


def test_pipeline_reports_failed_symbols_with_insufficient_data(
    multi_symbol_ohlcv: dict[str, pd.DataFrame],
) -> None:
    pipeline = DailyRankingPipeline(min_bars_required=200)
    report = pipeline.run(multi_symbol_ohlcv)

    assert report.total_failed == 1
    assert "TOOSHORT" in report.failed_symbols
    assert "Yetersiz veri" in report.failed_symbols["TOOSHORT"]


def test_pipeline_produces_ranking(multi_symbol_ohlcv: dict[str, pd.DataFrame]) -> None:
    pipeline = DailyRankingPipeline(min_bars_required=200)
    report = pipeline.run(multi_symbol_ohlcv)

    assert len(report.ranking) == 2
    ai_scores = [r.score.ai_score for r in report.ranking]
    assert ai_scores == sorted(ai_scores, reverse=True)


def test_pipeline_generates_explanation_per_instrument(
    multi_symbol_ohlcv: dict[str, pd.DataFrame]
) -> None:
    pipeline = DailyRankingPipeline(min_bars_required=200)
    report = pipeline.run(multi_symbol_ohlcv)

    for symbol, instrument_report in report.instrument_reports.items():
        assert symbol in instrument_report.explanation
        assert "yatırım tavsiyesi değildir" in instrument_report.explanation


def test_pipeline_respects_top_n(multi_symbol_ohlcv: dict[str, pd.DataFrame]) -> None:
    pipeline = DailyRankingPipeline(min_bars_required=200)
    report = pipeline.run(multi_symbol_ohlcv, top_n=1)

    assert len(report.ranking) == 1


def test_pipeline_uses_provided_patterns() -> None:
    ohlcv = {"THYAO": _make_ohlcv(1, trend=0.3)}
    patterns = {
        "THYAO": [
            PatternResult(
                conditions=(FeatureCondition("rsi_14", "düşük"),),
                pattern_type="single",
                target_column="target_3d_5pct",
                sample_size=300,
                target_positive_count=210,
                baseline_rate=0.5,
                precision=0.70,
                recall=0.3,
                f1=0.42,
                lift=1.4,
                wilson_lower=0.64,
                wilson_upper=0.75,
                z_statistic=4.0,
                p_value=0.0002,
            )
        ]
    }

    pipeline = DailyRankingPipeline(min_bars_required=200)
    report = pipeline.run(ohlcv, patterns)

    assert report.instrument_reports["THYAO"].score.matched_pattern_count == 1


def test_pipeline_handles_empty_input() -> None:
    pipeline = DailyRankingPipeline()
    report = pipeline.run({})

    assert report.total_processed == 0
    assert report.ranking == []
    assert report.radar_hits == []
