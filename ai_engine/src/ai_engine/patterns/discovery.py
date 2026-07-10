"""Pattern Discovery Engine — istatistiksel örüntü keşfi.

Bkz. Faz 3 istek listesi (madde 4). Feature'lar önce kantillere (quantile
bins) ayrıştırılır (discretize edilir); ardından tekli/ikili/üçlü feature-bin
kombinasyonlarının (ve ardışık/sequential örüntülerin) hedef değişkenle
ilişkisi istatistiksel olarak ölçülür (lift, precision, recall, F1, Wilson
güven aralığı, p-value).

Bu motor asla "al/sat" kararı üretmez; yalnızca "X koşulu geçmişte
gözlemlendiğinde, Y hedefi %Z olasılıkla gerçekleşmiştir" biçiminde
istatistiksel bulgular üretir (bkz. Belge 01, madde 1).
"""

from __future__ import annotations

from dataclasses import dataclass
from itertools import combinations

import pandas as pd

from ai_engine.patterns.statistics import (
    TwoProportionTestResult,
    f1_score,
    lift,
    precision,
    recall,
    two_proportion_z_test,
    wilson_confidence_interval,
)

#: Varsayılan bin etiketleri (düşükten yükseğe).
DEFAULT_BIN_LABELS = ("çok_düşük", "düşük", "orta", "yüksek", "çok_yüksek")


@dataclass(frozen=True, slots=True)
class FeatureCondition:
    """Tek bir feature için ayrıştırılmış (discretized) bin koşulu."""

    feature_name: str
    bin_label: str

    def __str__(self) -> str:  # pragma: no cover - okunabilirlik
        return f"{self.feature_name}={self.bin_label}"


@dataclass(frozen=True, slots=True)
class PatternResult:
    """Bir örüntünün keşfedilen istatistiksel özeti."""

    conditions: tuple[FeatureCondition, ...]
    pattern_type: str  # "single" | "pair" | "triple" | "sequential"
    target_column: str
    sample_size: int
    target_positive_count: int
    baseline_rate: float
    precision: float
    recall: float
    f1: float
    lift: float
    wilson_lower: float
    wilson_upper: float
    z_statistic: float
    p_value: float

    @property
    def description(self) -> str:
        conditions_str = " ve ".join(str(c) for c in self.conditions)
        return (
            f"{conditions_str} → {self.target_column} "
            f"(n={self.sample_size}, precision={self.precision:.2%})"
        )

    def is_statistically_significant(self, alpha: float = 0.05) -> bool:
        return self.p_value < alpha


def discretize_features(
    df: pd.DataFrame,
    feature_columns: list[str],
    *,
    bins: int = 5,
    labels: tuple[str, ...] = DEFAULT_BIN_LABELS,
) -> pd.DataFrame:
    """Sürekli feature'ları eşit-frekans kantillere (quantile bins) ayrıştırır.

    Her feature bağımsız olarak, kendi geçmiş dağılımına göre binlenir
    (örn. RSI'nin "yüksek"i ile hacmin "yüksek"i farklı sayısal eşiklere
    karşılık gelir, ama ikisi de "dağılımın üst %20'si" anlamına gelir).
    """
    if len(labels) != bins:
        raise ValueError(f"labels uzunluğu ({len(labels)}) bins ({bins}) ile eşleşmeli.")

    result = pd.DataFrame(index=df.index)
    for column in feature_columns:
        try:
            result[column] = pd.qcut(df[column], q=bins, labels=labels, duplicates="drop")
        except ValueError:
            # Yeterli farklı değer yoksa (örn. sabit bir kolon) binleme
            # yapılamaz; bu feature örüntü keşfinden hariç tutulur.
            result[column] = pd.NA
    return result


class PatternDiscoveryEngine:
    """Tekli/ikili/üçlü/sıralı örüntüleri keşfeden ve istatistiksel olarak
    değerlendiren motor.
    """

    def __init__(self, *, min_support: int = 30, significance_alpha: float = 0.05) -> None:
        """
        Args:
            min_support: Bir örüntünün değerlendirmeye alınması için gereken
                asgari örneklem büyüklüğü (istatistiksel güvenilirlik için).
            significance_alpha: P-value anlamlılık eşiği.
        """
        self._min_support = min_support
        self._alpha = significance_alpha

    def _evaluate_condition_mask(
        self,
        mask: pd.Series,
        target: pd.Series,
        target_column: str,
        conditions: tuple[FeatureCondition, ...],
        pattern_type: str,
    ) -> PatternResult | None:
        valid = target.notna()
        mask = mask & valid
        n_total = int(valid.sum())
        n_pattern = int(mask.sum())

        if n_pattern < self._min_support or n_total == 0:
            return None

        n_target_total = int(target[valid].sum())
        n_pattern_and_target = int(target[mask].sum())

        baseline_rate = n_target_total / n_total if n_total > 0 else 0.0

        prec = precision(n_pattern_and_target, n_pattern)
        rec = recall(n_pattern_and_target, n_target_total)
        f1 = f1_score(prec, rec)
        lift_value = lift(n_pattern_and_target, n_pattern, n_target_total, n_total)
        wilson_lower, wilson_upper = wilson_confidence_interval(n_pattern_and_target, n_pattern)

        # Örüntü dışındaki (complement) grup baseline karşılaştırması için.
        n_complement = n_total - n_pattern
        n_complement_target = n_target_total - n_pattern_and_target
        test_result: TwoProportionTestResult = two_proportion_z_test(
            n_pattern_and_target, n_pattern, n_complement_target, max(n_complement, 1)
        )

        return PatternResult(
            conditions=conditions,
            pattern_type=pattern_type,
            target_column=target_column,
            sample_size=n_pattern,
            target_positive_count=n_pattern_and_target,
            baseline_rate=baseline_rate,
            precision=prec,
            recall=rec,
            f1=f1,
            lift=lift_value,
            wilson_lower=wilson_lower,
            wilson_upper=wilson_upper,
            z_statistic=test_result.z_statistic,
            p_value=test_result.p_value,
        )

    def discover_single_patterns(
        self, binned_features: pd.DataFrame, target: pd.Series, target_column: str
    ) -> list[PatternResult]:
        """Tek bir feature'ın tek bir bin değeri ile hedef arasındaki ilişkiyi keşfeder."""
        results: list[PatternResult] = []
        for feature_name in binned_features.columns:
            for bin_label in binned_features[feature_name].dropna().unique():
                mask = binned_features[feature_name] == bin_label
                condition = (FeatureCondition(feature_name, str(bin_label)),)
                result = self._evaluate_condition_mask(
                    mask, target, target_column, condition, "single"
                )
                if result is not None:
                    results.append(result)
        return results

    def discover_pair_patterns(
        self, binned_features: pd.DataFrame, target: pd.Series, target_column: str
    ) -> list[PatternResult]:
        """İki feature'ın bin değerlerinin birlikte oluşumu (ikili örüntü) ile
        hedef arasındaki ilişkiyi keşfeder."""
        results: list[PatternResult] = []
        columns = list(binned_features.columns)
        for feature_a, feature_b in combinations(columns, 2):
            for bin_a in binned_features[feature_a].dropna().unique():
                for bin_b in binned_features[feature_b].dropna().unique():
                    mask = (binned_features[feature_a] == bin_a) & (
                        binned_features[feature_b] == bin_b
                    )
                    condition = (
                        FeatureCondition(feature_a, str(bin_a)),
                        FeatureCondition(feature_b, str(bin_b)),
                    )
                    result = self._evaluate_condition_mask(
                        mask, target, target_column, condition, "pair"
                    )
                    if result is not None:
                        results.append(result)
        return results

    def discover_triple_patterns(
        self, binned_features: pd.DataFrame, target: pd.Series, target_column: str
    ) -> list[PatternResult]:
        """Üç feature'ın bin değerlerinin birlikte oluşumu (üçlü örüntü) ile
        hedef arasındaki ilişkiyi keşfeder.

        Not: Kombinasyon sayısı ``C(n,3) * bins^3`` ile büyüdüğünden, bu
        metod pratikte az sayıda ön-seçilmiş feature ile (örn. tekli
        örüntülerde en yüksek lift'e sahip 5-8 feature) çağrılmalıdır.
        """
        results: list[PatternResult] = []
        columns = list(binned_features.columns)
        for feature_a, feature_b, feature_c in combinations(columns, 3):
            for bin_a in binned_features[feature_a].dropna().unique():
                mask_a = binned_features[feature_a] == bin_a
                for bin_b in binned_features[feature_b].dropna().unique():
                    mask_ab = mask_a & (binned_features[feature_b] == bin_b)
                    if mask_ab.sum() < self._min_support:
                        continue  # erken budama (pruning) — performans optimizasyonu
                    for bin_c in binned_features[feature_c].dropna().unique():
                        mask = mask_ab & (binned_features[feature_c] == bin_c)
                        condition = (
                            FeatureCondition(feature_a, str(bin_a)),
                            FeatureCondition(feature_b, str(bin_b)),
                            FeatureCondition(feature_c, str(bin_c)),
                        )
                        result = self._evaluate_condition_mask(
                            mask, target, target_column, condition, "triple"
                        )
                        if result is not None:
                            results.append(result)
        return results

    def discover_sequential_patterns(
        self,
        binned_features: pd.DataFrame,
        target: pd.Series,
        target_column: str,
        feature_name: str,
        sequence_length: int = 3,
    ) -> list[PatternResult]:
        """Bir feature'ın ``sequence_length`` ardışık gün boyunca aynı bin'de
        kalması (sıralı/sequential örüntü) ile hedef arasındaki ilişkiyi keşfeder.

        Örnek: "RSI 3 gün üst üste 'yüksek' bin'de kaldığında hedefin
        gerçekleşme oranı".
        """
        series = binned_features[feature_name]
        results: list[PatternResult] = []

        for bin_label in series.dropna().unique():
            is_in_bin = series == bin_label
            # Son `sequence_length` günün tamamı aynı bin'de mi? (rolling all)
            consecutive_mask = (
                is_in_bin.rolling(window=sequence_length, min_periods=sequence_length)
                .apply(lambda w: 1.0 if w.all() else 0.0, raw=False)
                .fillna(0)
                .astype(bool)
            )
            condition = (
                FeatureCondition(f"{feature_name}_x{sequence_length}_ardışık", str(bin_label)),
            )
            result = self._evaluate_condition_mask(
                consecutive_mask, target, target_column, condition, "sequential"
            )
            if result is not None:
                results.append(result)
        return results


def rank_patterns(patterns: list[PatternResult], *, by: str = "lift") -> list[PatternResult]:
    """Örüntüleri belirtilen metriğe göre (varsayılan: lift) azalan sırada sıralar."""
    return sorted(patterns, key=lambda p: getattr(p, by), reverse=True)


def filter_significant_patterns(
    patterns: list[PatternResult], *, alpha: float = 0.05, min_lift: float = 1.0
) -> list[PatternResult]:
    """Yalnızca istatistiksel olarak anlamlı (p < alpha) VE lift > min_lift olan
    örüntüleri döner (bkz. Belge 04, madde 9 — kalibrasyon/anlamlılık)."""
    return [p for p in patterns if p.p_value < alpha and p.lift > min_lift]


__all__ = [
    "FeatureCondition",
    "PatternResult",
    "PatternDiscoveryEngine",
    "discretize_features",
    "rank_patterns",
    "filter_significant_patterns",
    "DEFAULT_BIN_LABELS",
]
