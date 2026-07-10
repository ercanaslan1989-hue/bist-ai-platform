"""AccuracyEngine — Prediction Accuracy Optimization modülünün üst seviye
orkestratörü.

Bkz. Faz 4 istek listesi. Bu sınıf, `accuracy` paketindeki tüm bileşenleri
(``ErrorAnalyzer``, ``ConfidenceCalibrator``, ``DriftDetector``,
``SignalAnalyzer``, ``StrategyComparisonEngine``) birleştirip tek bir
``AccuracyReport`` üretir. Bu rapor, ileride bir "Model Performance"
gösterge panelinin (dashboard) tüketeceği veri katmanını oluşturur —
**bu Python backend projesinde henüz bir görsel dashboard/frontend
bulunmadığından** (bkz. Belge 10 — ``frontend/`` iskelet halinde), bu sınıf
o panelin ihtiyaç duyacağı tüm sayısal veriyi üretir, ancak görsel arayüzün
kendisini içermez (bkz. Faz 4 istek listesi madde 7 — dürüstlük notu).
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date

from ai_engine.accuracy.confidence_calibrator import CalibrationReport, ConfidenceCalibrator
from ai_engine.accuracy.drift_detector import DriftDetector, DriftReport
from ai_engine.accuracy.error_analyzer import ErrorAnalyzer
from ai_engine.accuracy.models import ErrorAnalysisResult, ErrorCategory, PredictionRecord
from ai_engine.accuracy.signal_analyzer import SignalAnalyzer, SignalContribution
from ai_engine.accuracy.strategy_comparison import (
    Strategy,
    StrategyComparisonEngine,
    StrategyComparisonReport,
)
from ai_engine.patterns.statistics import f1_score, precision, recall


@dataclass(slots=True)
class AccuracyReport:
    """Prediction Accuracy Optimization'ın tek, konsolide çıktı raporu.

    Bu yapı, gelecekte bir "Model Performance" dashboard'unun (bkz. Faz 4
    istek listesi, madde 7) doğrudan tüketebileceği şekilde tasarlanmıştır.
    """

    generated_at: date
    total_predictions: int
    overall_accuracy: float
    overall_precision: float
    overall_recall: float
    overall_f1: float

    error_results: list[ErrorAnalysisResult] = field(default_factory=list)
    error_distribution: dict[ErrorCategory, int] = field(default_factory=dict)

    calibration_report: CalibrationReport | None = None
    drift_report: DriftReport | None = None
    top_signals: list[SignalContribution] = field(default_factory=list)
    misleading_signals: list[SignalContribution] = field(default_factory=list)
    strategy_comparison: StrategyComparisonReport | None = None

    @property
    def has_calibration_issue(self) -> bool:
        if self.calibration_report is None:
            return False
        return self.calibration_report.is_overconfident_overall

    @property
    def has_drift(self) -> bool:
        return self.drift_report is not None and self.drift_report.has_significant_drift

    def summary_text(self) -> str:
        """İnsan tarafından okunabilir, Türkçe kısa özet üretir (log/rapor amaçlı)."""
        lines = [
            f"[Accuracy Raporu — {self.generated_at.isoformat()}]",
            f"Toplam tahmin: {self.total_predictions}",
            f"Doğruluk: {self.overall_accuracy:.1%} | Precision: {self.overall_precision:.1%} "
            f"| Recall: {self.overall_recall:.1%} | F1: {self.overall_f1:.3f}",
        ]
        if self.calibration_report is not None:
            ece = self.calibration_report.expected_calibration_error
            status = "AŞIRI GÜVENLİ" if self.has_calibration_issue else "kabul edilebilir"
            lines.append(f"Kalibrasyon hatası (ECE): {ece:.3f} ({status})")
        if self.drift_report is not None:
            lines.append(f"Performans driftı: {'TESPİT EDİLDİ' if self.has_drift else 'yok'}")
        if self.error_distribution:
            top_error = max(self.error_distribution.items(), key=lambda kv: kv[1])
            if top_error[1] > 0:
                lines.append(f"En sık hata nedeni: {top_error[0].value} ({top_error[1]} kez)")
        if self.strategy_comparison is not None:
            lines.append(self.strategy_comparison.recommendation)
        return "\n".join(lines)


class AccuracyEngine:
    """`accuracy` paketindeki tüm analiz bileşenlerini birleştiren orkestratör.

    Her bağımlılık ayrı ayrı enjekte edilebilir (Dependency Inversion —
    bkz. Belge 02, madde 3); varsayılanlar mevcut sistemin bileşenleridir.
    """

    def __init__(
        self,
        *,
        error_analyzer: ErrorAnalyzer | None = None,
        calibrator: ConfidenceCalibrator | None = None,
        drift_detector: DriftDetector | None = None,
        signal_analyzer: SignalAnalyzer | None = None,
        strategy_engine: StrategyComparisonEngine | None = None,
    ) -> None:
        self._error_analyzer = error_analyzer or ErrorAnalyzer()
        self._calibrator = calibrator or ConfidenceCalibrator()
        self._drift_detector = drift_detector or DriftDetector()
        self._signal_analyzer = signal_analyzer or SignalAnalyzer()
        self._strategy_engine = strategy_engine or StrategyComparisonEngine()

    def generate_report(
        self,
        records: list[PredictionRecord],
        *,
        as_of: date | None = None,
        feature_names: tuple[str, ...] = (),
        challenger_strategies: list[Strategy] | None = None,
        top_n_signals: int = 5,
    ) -> AccuracyReport:
        """Verilen geçmiş tahmin kayıtlarından tam bir ``AccuracyReport`` üretir.

        Args:
            records: Sonucu bilinen (``actual_outcome`` dolu) geçmiş tahminler.
            feature_names: ``SignalAnalyzer``/``DriftDetector`` için
                değerlendirilecek bileşen skoru adları (örn. ``trend_score``).
            challenger_strategies: Karşılaştırılacak alternatif ağırlık
                stratejileri (verilmezse strateji karşılaştırması atlanır).
        """
        report_date = as_of or date.today()

        if not records:
            return AccuracyReport(
                generated_at=report_date,
                total_predictions=0,
                overall_accuracy=0.0,
                overall_precision=0.0,
                overall_recall=0.0,
                overall_f1=0.0,
            )

        correct = sum(1 for r in records if r.is_correct)
        predicted_positive = [r for r in records if r.predicted_positive]
        actual_positive = [r for r in records if r.actual_outcome]
        true_positive = sum(1 for r in predicted_positive if r.actual_outcome)

        overall_accuracy = correct / len(records)
        overall_precision = precision(true_positive, len(predicted_positive))
        overall_recall = recall(true_positive, len(actual_positive))
        overall_f1 = f1_score(overall_precision, overall_recall)

        error_results = self._error_analyzer.analyze_batch(records)
        error_distribution = self._error_analyzer.category_distribution(error_results)

        calibration_report = self._calibrator.build_report(records)

        drift_report = None
        if feature_names:
            drift_report = self._drift_detector.detect(records, feature_names=feature_names)

        top_signals: list[SignalContribution] = []
        misleading_signals: list[SignalContribution] = []
        if feature_names:
            top_signals = self._signal_analyzer.rank_by_contribution(records, feature_names)[
                :top_n_signals
            ]
            misleading_signals = self._signal_analyzer.misleading_signals(records, feature_names)

        strategy_comparison = None
        if challenger_strategies:
            strategy_comparison = self._strategy_engine.compare(records, challenger_strategies)

        return AccuracyReport(
            generated_at=report_date,
            total_predictions=len(records),
            overall_accuracy=round(overall_accuracy, 4),
            overall_precision=round(overall_precision, 4),
            overall_recall=round(overall_recall, 4),
            overall_f1=round(overall_f1, 4),
            error_results=error_results,
            error_distribution=error_distribution,
            calibration_report=calibration_report,
            drift_report=drift_report,
            top_signals=top_signals,
            misleading_signals=misleading_signals,
            strategy_comparison=strategy_comparison,
        )


__all__ = ["AccuracyReport", "AccuracyEngine"]
