"""Prediction Accuracy Optimization (Faz 4).

Bu paket, mevcut Pattern Discovery, AI Scoring Engine, Walk-Forward
Validation ve Explainability bileşenlerinin ÜRETTİĞİ tahminlerin ne kadar
doğru çıktığını ölçer, hatalarını sınıflandırır, güven kalibrasyonunu
denetler, performans driftini tespit eder ve farklı ağırlık/strateji
konfigürasyonlarını karşılaştırır.

Kural: Bu paket **hiçbir mevcut API'yi veya modülü değiştirmez**; yalnızca
onların ürettiği sonuçları girdi olarak alıp analiz eden, tamamen ayrı bir
salt-okunur (read-only) analiz katmanıdır. Hiçbir ağırlık/model değişikliği
otomatik uygulanmaz — tüm çıktılar rapor niteliğindedir.
"""

from ai_engine.accuracy.confidence_calibrator import (
    CalibrationBin,
    CalibrationReport,
    ConfidenceCalibrator,
)
from ai_engine.accuracy.daily_evaluation import (
    PerformanceTrendPoint,
    compute_performance_trend,
    run_daily_evaluation,
)
from ai_engine.accuracy.drift_detector import DriftDetector, DriftReport, MetricDrift
from ai_engine.accuracy.engine import AccuracyEngine, AccuracyReport
from ai_engine.accuracy.error_analyzer import ErrorAnalyzer
from ai_engine.accuracy.models import ErrorAnalysisResult, ErrorCategory, PredictionRecord
from ai_engine.accuracy.signal_analyzer import SignalAnalyzer, SignalContribution
from ai_engine.accuracy.strategy_comparison import (
    INCUMBENT_STRATEGY,
    Strategy,
    StrategyComparisonEngine,
    StrategyComparisonReport,
)
from ai_engine.accuracy.weight_optimizer import (
    WeightCandidateResult,
    WeightOptimizationReport,
    WeightOptimizer,
)

__all__ = [
    "PredictionRecord",
    "ErrorCategory",
    "ErrorAnalysisResult",
    "ErrorAnalyzer",
    "CalibrationBin",
    "CalibrationReport",
    "ConfidenceCalibrator",
    "WeightCandidateResult",
    "WeightOptimizationReport",
    "WeightOptimizer",
    "MetricDrift",
    "DriftReport",
    "DriftDetector",
    "SignalContribution",
    "SignalAnalyzer",
    "Strategy",
    "INCUMBENT_STRATEGY",
    "StrategyComparisonReport",
    "StrategyComparisonEngine",
    "AccuracyReport",
    "AccuracyEngine",
    "PerformanceTrendPoint",
    "compute_performance_trend",
    "run_daily_evaluation",
]
