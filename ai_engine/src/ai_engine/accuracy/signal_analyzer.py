"""SignalAnalyzer — hangi teknik göstergelerin/bileşen skorlarının gerçekten
katkı sağladığını, hangilerinin sürekli yanlış sinyal ürettiğini ölçer.

Bkz. Faz 4 istek listesi, madde 8 (madde 4 alt soruları: "Hangi teknik
göstergeler gerçekten katkı sağlıyor?", "Hangi sinyaller sürekli yanlış
üretiyor?"). Bu modül **yeni bir istatistik icat etmez** — mevcut
``ai_engine.patterns.discovery.PatternDiscoveryEngine`` motorunu, geçmiş
``PredictionRecord`` kayıtlarındaki bileşen skorları üzerinde çalıştırarak
her feature'ın gerçek/istatistiksel katkısını (lift, precision, p-value)
raporlar.
"""

from __future__ import annotations

from dataclasses import dataclass

import pandas as pd

from ai_engine.accuracy.models import PredictionRecord
from ai_engine.patterns.discovery import (
    PatternDiscoveryEngine,
    PatternResult,
    discretize_features,
)


@dataclass(frozen=True, slots=True)
class SignalContribution:
    """Tek bir feature'ın (bileşen skorunun) genel katkı özeti.

    Bir feature için birden fazla bin (düşük/orta/yüksek gibi) örüntüsü
    keşfedilmiş olabilir; bu özet, o feature'a ait en güçlü (en yüksek
    |lift-1|) örüntüyü temsil eder.
    """

    feature_name: str
    best_pattern: PatternResult
    is_reliable_positive_signal: bool
    """Lift > 1 VE istatistiksel olarak anlamlı (p < 0.05)."""
    is_consistently_misleading: bool
    """Lift < 1 VE istatistiksel olarak anlamlı — sistematik olarak yanıltıcı."""


#: Sistemde (AIScoringEngine) yüksek bileşen skoru her zaman "olumlu sinyal"
#: olarak yorumlanır; bu nedenle "yanıltıcı sinyal" değerlendirmesi özellikle
#: bu üst bin'lere odaklanır — bkz. ``SignalAnalyzer.analyze`` docstring'i.
HIGH_SIGNAL_BINS = ("yüksek", "çok_yüksek")


class SignalAnalyzer:
    """``PredictionRecord`` kayıtlarındaki bileşen skorlarının katkısını analiz eder."""

    def __init__(self, *, min_support: int = 20, significance_alpha: float = 0.05) -> None:
        self._engine = PatternDiscoveryEngine(min_support=min_support)
        self._alpha = significance_alpha

    def _to_frame(
        self, records: list[PredictionRecord], feature_names: tuple[str, ...]
    ) -> tuple[pd.DataFrame, pd.Series]:
        rows = []
        targets = []
        for record in records:
            if not all(name in record.component_scores for name in feature_names):
                continue
            rows.append({name: record.component_scores[name] for name in feature_names})
            targets.append(1.0 if record.actual_outcome else 0.0)
        df = pd.DataFrame(rows)
        target = pd.Series(targets)
        return df, target

    def analyze(
        self, records: list[PredictionRecord], feature_names: tuple[str, ...]
    ) -> list[SignalContribution]:
        """Her feature için "yüksek skor" örüntüsünün katkı özetini üretir.

        Sistemde (``AIScoringEngine``) yüksek bir bileşen skoru daima
        "olumlu sinyal" olarak yorumlanır (bkz. Belge/Faz 3 tasarımı). Bu
        nedenle burada özellikle feature'ın **üst bin'i** ("yüksek"/
        "çok_yüksek") değerlendirilir: eğer skor yüksekken gerçek başarı
        oranı baz orandan düşükse (lift <= 1), bu feature'a "yüksek olduğu
        için güveniyorum" demek **yanıltıcıdır**.
        """
        df, target = self._to_frame(records, feature_names)
        if df.empty:
            return []

        binned = discretize_features(df, list(feature_names))
        patterns = self._engine.discover_single_patterns(binned, target, "actual_outcome")

        contributions: list[SignalContribution] = []
        for feature_name in feature_names:
            high_bin_patterns = [
                p
                for p in patterns
                if p.conditions[0].feature_name == feature_name
                and p.conditions[0].bin_label in HIGH_SIGNAL_BINS
            ]
            if not high_bin_patterns:
                continue
            best = max(high_bin_patterns, key=lambda p: abs(p.lift - 1.0))
            contributions.append(
                SignalContribution(
                    feature_name=feature_name,
                    best_pattern=best,
                    is_reliable_positive_signal=(best.lift > 1.0 and best.p_value < self._alpha),
                    is_consistently_misleading=(best.lift < 1.0 and best.p_value < self._alpha),
                )
            )
        return contributions

    def rank_by_contribution(
        self, records: list[PredictionRecord], feature_names: tuple[str, ...]
    ) -> list[SignalContribution]:
        """Feature'ları katkı gücüne (|lift-1|) göre azalan sırada sıralar."""
        contributions = self.analyze(records, feature_names)
        return sorted(contributions, key=lambda c: abs(c.best_pattern.lift - 1.0), reverse=True)

    def misleading_signals(
        self, records: list[PredictionRecord], feature_names: tuple[str, ...]
    ) -> list[SignalContribution]:
        """Sürekli/sistematik olarak yanıltıcı sinyal üreten feature'ları döner."""
        return [c for c in self.analyze(records, feature_names) if c.is_consistently_misleading]

    def reliable_signals(
        self, records: list[PredictionRecord], feature_names: tuple[str, ...]
    ) -> list[SignalContribution]:
        """İstatistiksel olarak güvenilir, pozitif katkı sağlayan feature'ları döner."""
        return [c for c in self.analyze(records, feature_names) if c.is_reliable_positive_signal]


__all__ = ["SignalContribution", "SignalAnalyzer"]
