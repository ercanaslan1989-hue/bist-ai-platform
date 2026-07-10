"""ErrorAnalyzer — başarısız tahminleri sınıflandırılmış nedenlerle raporlar.

Bkz. Faz 4 istek listesi, madde 2. Sınıflandırma, tahmin anında kaydedilmiş
bileşen skorlarına (``PredictionRecord.component_scores``) dayanan,
şeffaf ve deterministik kurallarla yapılır — bir "kara kutu" değildir; her
kural docstring'de açıkça belgelenmiştir.
"""

from __future__ import annotations

from ai_engine.accuracy.models import ErrorAnalysisResult, ErrorCategory, PredictionRecord

#: Kategori belirleme eşikleri (bkz. her kuralın docstring'i).
HIGH_RISK_THRESHOLD = 65.0
LOW_TREND_THRESHOLD = 40.0
HIGH_TREND_THRESHOLD = 60.0
MISLEADING_VOLUME_THRESHOLD = 65.0
LOW_SAMPLE_SIZE_THRESHOLD = 3
OVERCONFIDENT_THRESHOLD = 75.0


class ErrorAnalyzer:
    """Yanlış (``is_correct is False``) tahminleri kategorize eder."""

    def analyze(self, record: PredictionRecord) -> ErrorAnalysisResult | None:
        """Tek bir kayıt için hata analizi üretir.

        Kayıt doğru tahmin edilmişse (``record.is_correct``) ``None`` döner
        — hata analizi yalnızca başarısız tahminler için anlamlıdır.
        """
        if record.is_correct:
            return None

        category, explanation = self._classify(record)
        return ErrorAnalysisResult(record=record, category=category, explanation=explanation)

    def analyze_batch(self, records: list[PredictionRecord]) -> list[ErrorAnalysisResult]:
        """Bir kayıt listesindeki tüm başarısız tahminleri analiz eder."""
        results: list[ErrorAnalysisResult] = []
        for record in records:
            result = self.analyze(record)
            if result is not None:
                results.append(result)
        return results

    def category_distribution(
        self, results: list[ErrorAnalysisResult]
    ) -> dict[ErrorCategory, int]:
        """Hata kategorilerinin dağılımını (sayım) döner."""
        distribution: dict[ErrorCategory, int] = dict.fromkeys(ErrorCategory, 0)
        for result in results:
            distribution[result.category] += 1
        return distribution

    def _classify(self, record: PredictionRecord) -> tuple[ErrorCategory, str]:
        """Deterministik, öncelik sıralı kural zinciriyle kategori belirler.

        Kural sırası önemlidir: daha spesifik/güvenilir sinyaller önce
        kontrol edilir. Örn. "aşırı yüksek güvenle yanlış tahmin" durumu,
        alttaki teknik/hacim nedenlerinden önce raporlanır çünkü bu, model
        kalibrasyonunun kendisiyle ilgili ayrı ve öncelikli bir sorundur.
        """
        risk_score = record.component_scores.get("risk_score")
        trend_score = record.component_scores.get("trend_score")
        volume_score = record.component_scores.get("volume_score")

        # Kural 1: Aşırı yüksek güvenle yanlış tahmin — kalibrasyon sorunu.
        if record.confidence_score >= OVERCONFIDENT_THRESHOLD:
            return (
                ErrorCategory.OVERCONFIDENT_MODEL,
                f"Güven skoru {record.confidence_score:.0f} (>= {OVERCONFIDENT_THRESHOLD:.0f}) "
                "olmasına rağmen tahmin yanlış çıktı; modelin bu örüntü için "
                "aşırı özgüvenli olduğunu gösterir.",
            )

        # Kural 2: Az örneklemle desteklenen tahmin — veri kalitesi sorunu.
        if (
            record.matched_pattern_count > 0
            and record.matched_pattern_count < LOW_SAMPLE_SIZE_THRESHOLD
        ):
            return (
                ErrorCategory.LOW_DATA_QUALITY,
                f"Tahmin yalnızca {record.matched_pattern_count} eşleşen örüntüye "
                "dayanıyordu; istatistiksel güvenilirlik için yetersiz.",
            )

        # Kural 3: Aşırı volatilite — yüksek risk skoru varken yön tahmini başarısız.
        if risk_score is not None and risk_score >= HIGH_RISK_THRESHOLD:
            return (
                ErrorCategory.EXCESSIVE_VOLATILITY,
                f"Risk skoru {risk_score:.0f} (>= {HIGH_RISK_THRESHOLD:.0f}) ile yüksek "
                "oynaklık ortamındaydı; yön tahminleri böyle ortamlarda doğası "
                "gereği daha az güvenilirdir.",
            )

        # Kural 4: Yanlış teknik sinyal — trend_score tahmin yönüyle çelişiyordu.
        if trend_score is not None:
            if record.predicted_positive and trend_score < LOW_TREND_THRESHOLD:
                return (
                    ErrorCategory.WRONG_TECHNICAL_SIGNAL,
                    f"Yükseliş yönünde tahmin yapılmış olsa da trend_score "
                    f"{trend_score:.0f} (< {LOW_TREND_THRESHOLD:.0f}) düşüş eğilimini "
                    "gösteriyordu.",
                )
            if not record.predicted_positive and trend_score > HIGH_TREND_THRESHOLD:
                return (
                    ErrorCategory.WRONG_TECHNICAL_SIGNAL,
                    f"Düşüş yönünde tahmin yapılmış olsa da trend_score "
                    f"{trend_score:.0f} (> {HIGH_TREND_THRESHOLD:.0f}) yükseliş eğilimini "
                    "gösteriyordu.",
                )

        # Kural 5: Yanlış hacim sinyali — yüksek hacim skoru yanıltıcı çıktı.
        if volume_score is not None and volume_score >= MISLEADING_VOLUME_THRESHOLD:
            return (
                ErrorCategory.WRONG_VOLUME_SIGNAL,
                f"Hacim skoru {volume_score:.0f} (>= {MISLEADING_VOLUME_THRESHOLD:.0f}) "
                "güçlü bir sinyal gösteriyordu ancak sonuç bunu doğrulamadı.",
            )

        # Hiçbir kural eşleşmedi (bkz. modül docstring'i — haber/makro etki
        # bu fazda otomatik tespit edilemez, bu tür durumlar burada toplanır).
        return (
            ErrorCategory.OTHER,
            "Mevcut feature/skor verileriyle otomatik olarak sınıflandırılamadı "
            "(muhtemel nedenler: haber/makro etki — bkz. Belge 04, madde 13.2).",
        )


__all__ = ["ErrorAnalyzer"]
