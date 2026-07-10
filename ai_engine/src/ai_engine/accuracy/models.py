"""Prediction Accuracy Optimization — ortak veri modelleri.

Bkz. Faz 4 istek listesi. Bu modül, gerçekleşmiş (sonucu bilinen) geçmiş
tahminleri temsil eden ``PredictionRecord`` yapısını tanımlar; `accuracy`
paketindeki tüm analiz bileşenleri (``ErrorAnalyzer``, ``ConfidenceCalibrator``,
``DriftDetector``, ``SignalAnalyzer``, ``WeightOptimizer``,
``StrategyComparisonEngine``) bu ortak yapı üzerinden çalışır.

ÖNEMLİ — Dürüstlük notu: Bu proje şu an bir ML model eğitim pipeline'ı
(XGBoost/LightGBM/Model Registry) İÇERMEMEKTEDİR. ``PredictionRecord.model_name``
alanı, gelecekte gerçek ML modelleri eklendiğinde kullanılmak üzere
hazırlanmıştır; şu an için değeri her zaman ``"statistical_scoring_engine"``
gibi mevcut istatistiksel sistemi işaret eder (bkz. Belge 04, madde 6 —
``ai_engine`` yatırım tavsiyesi değil, istatistiksel analiz üretir).
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date
from enum import Enum


class ErrorCategory(str, Enum):
    """Başarısız bir tahminin sınıflandırılmış olası nedenleri.

    Bkz. Faz 4 istek listesi, madde 2. ``NEWS_IMPACT`` ve ``MACRO_IMPACT``
    kategorileri taksonomide yer alır ancak bu fazda **otomatik olarak
    tetiklenmez** — çünkü sistemde henüz haber/makro veri entegrasyonu
    yoktur (bkz. Belge 04, madde 13.2 — ``raw_text_items`` altyapısı DB'de
    mevcut ama ``ai_engine`` feature setine henüz bağlanmadı). Bu iki
    kategori, o entegrasyon yapıldığında gerçek anlam kazanacak şekilde
    şimdiden ayrılmıştır; şu an ``ErrorAnalyzer`` bunları üretmez.
    """

    WRONG_TECHNICAL_SIGNAL = "yanlis_teknik_sinyal"
    WRONG_VOLUME_SIGNAL = "yanlis_hacim_sinyali"
    NEWS_IMPACT = "haber_etkisi"
    MACRO_IMPACT = "makro_etki"
    EXCESSIVE_VOLATILITY = "asiri_volatilite"
    LOW_DATA_QUALITY = "dusuk_veri_kalitesi"
    OVERCONFIDENT_MODEL = "model_guveni_fazla_yuksek"
    OTHER = "diger"


#: Bu fazda otomatik tespit edilebilen kategoriler (bkz. ``ErrorCategory`` docstring'i).
AUTO_DETECTABLE_ERROR_CATEGORIES: frozenset[ErrorCategory] = frozenset(
    {
        ErrorCategory.WRONG_TECHNICAL_SIGNAL,
        ErrorCategory.WRONG_VOLUME_SIGNAL,
        ErrorCategory.EXCESSIVE_VOLATILITY,
        ErrorCategory.LOW_DATA_QUALITY,
        ErrorCategory.OVERCONFIDENT_MODEL,
        ErrorCategory.OTHER,
    }
)

#: Varsayılan (mevcut sistemde tek olan) "model" adı — bkz. modül docstring'i.
STATISTICAL_SCORING_ENGINE = "statistical_scoring_engine"


@dataclass(frozen=True, slots=True)
class PredictionRecord:
    """Sonucu bilinen, geçmişte üretilmiş tek bir tahminin kaydı.

    Bu kayıt, ``ai_engine.scoring.engine.ScoreResult`` (bir enstrümanın belirli
    bir tarihteki skoru) ile ``ai_engine.targets`` tarafından üretilen
    ikili hedefin gerçekleşen değerinin birleşimidir. `accuracy` paketindeki
    tüm bileşenler bu kayıt listesi üzerinden çalışır.
    """

    symbol: str
    prediction_date: date
    target_column: str
    """Örn. ``target_3d_5pct`` — bkz. ``ai_engine.targets.TargetSpec``."""

    predicted_probability: float
    """0-1 aralığında; genellikle ``ScoreResult.ai_score / 100``."""

    confidence_score: float
    """0-100 aralığında; ``ScoreResult.confidence_score``."""

    actual_outcome: bool
    """Hedefin gerçekten gerçekleşip gerçekleşmediği (``targets`` modülünden)."""

    component_scores: dict[str, float] = field(default_factory=dict)
    """Tahmin anındaki bileşen skorları (trend_score, volume_score, ...)."""

    matched_pattern_count: int = 0
    model_name: str = STATISTICAL_SCORING_ENGINE

    @property
    def predicted_positive(self) -> bool:
        """Skor >= 0.5 ise "pozitif" (hedefin gerçekleşeceği) tahmini yapılmış sayılır."""
        return self.predicted_probability >= 0.5

    @property
    def is_correct(self) -> bool:
        return self.predicted_positive == self.actual_outcome

    @property
    def is_high_confidence(self) -> bool:
        return self.confidence_score >= 70.0


@dataclass(frozen=True, slots=True)
class ErrorAnalysisResult:
    """Başarısız (yanlış) bir tahmin için üretilen hata analizi sonucu."""

    record: PredictionRecord
    category: ErrorCategory
    explanation: str


__all__ = [
    "ErrorCategory",
    "AUTO_DETECTABLE_ERROR_CATEGORIES",
    "STATISTICAL_SCORING_ENGINE",
    "PredictionRecord",
    "ErrorAnalysisResult",
]
