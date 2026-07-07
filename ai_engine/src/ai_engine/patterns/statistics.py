"""Pattern Discovery için istatistiksel yardımcı fonksiyonlar.

Bkz. Faz 3 istek listesi (madde 4): Lift, Precision, Recall, F1, Wilson
Confidence, P-value, Z-score. Bu fonksiyonlar association-rule-mining
literatüründeki standart tanımları kullanır; hiçbiri "al/sat" kararı
üretmez, yalnızca bir örüntünün geçmişteki istatistiksel gücünü ölçer.
"""

from __future__ import annotations

import math
from dataclasses import dataclass

from scipy import stats


def precision(true_positive: int, predicted_positive: int) -> float:
    """Precision = TP / (TP + FP) = doğru tahmin edilenlerin, tahmin edilenlere oranı.

    Pattern discovery bağlamında: "örüntü gözlemlendiğinde, hedefin
    gerçekten gerçekleşme oranı" (bkz. Belge 04, madde 9 — kalibrasyon).
    """
    if predicted_positive == 0:
        return 0.0
    return true_positive / predicted_positive


def recall(true_positive: int, actual_positive: int) -> float:
    """Recall = TP / (TP + FN) = gerçekleşen hedef olaylarının ne kadarının
    örüntü tarafından yakalandığı."""
    if actual_positive == 0:
        return 0.0
    return true_positive / actual_positive


def f1_score(precision_value: float, recall_value: float) -> float:
    """Precision ve Recall'un harmonik ortalaması."""
    if precision_value + recall_value == 0:
        return 0.0
    return 2 * precision_value * recall_value / (precision_value + recall_value)


def lift(
    count_pattern_and_target: int, count_pattern: int, count_target: int, total_count: int
) -> float:
    """Lift = P(target | pattern) / P(target).

    Lift > 1: örüntü, hedefin gerçekleşme olasılığını baz orana göre
    artırıyor. Lift == 1: örüntünün hiçbir bilgi değeri yok (bağımsız).
    Lift < 1: örüntü hedefi baskılıyor.
    """
    if count_pattern == 0 or total_count == 0 or count_target == 0:
        return 0.0
    p_target_given_pattern = count_pattern_and_target / count_pattern
    p_target = count_target / total_count
    if p_target == 0:
        return 0.0
    return p_target_given_pattern / p_target


def wilson_confidence_interval(
    successes: int, n: int, confidence: float = 0.95
) -> tuple[float, float]:
    """Wilson skor güven aralığı (bir oranın güvenilirliği için).

    Küçük örneklem büyüklüklerinde normal yaklaşıma göre çok daha güvenilir
    sonuç verir (bkz. Belge 04, madde 9 — Faz 3 istek listesi madde 4).

    Returns:
        ``(alt_sınır, üst_sınır)`` — her ikisi de [0, 1] aralığında.
    """
    if n == 0:
        return (0.0, 0.0)

    z = stats.norm.ppf(1 - (1 - confidence) / 2)
    p_hat = successes / n

    denominator = 1 + z**2 / n
    center = p_hat + z**2 / (2 * n)
    margin = z * math.sqrt((p_hat * (1 - p_hat) + z**2 / (4 * n)) / n)

    lower = (center - margin) / denominator
    upper = (center + margin) / denominator
    return (max(0.0, lower), min(1.0, upper))


def z_score(value: float, mean: float, std: float) -> float:
    """Standart z-skoru: bir değerin ortalamadan kaç standart sapma uzakta olduğu."""
    if std == 0:
        return 0.0
    return (value - mean) / std


@dataclass(frozen=True, slots=True)
class TwoProportionTestResult:
    """İki oranın karşılaştırma testi sonucu (bkz. ``two_proportion_z_test``)."""

    z_statistic: float
    p_value: float


def two_proportion_z_test(
    count1: int, n1: int, count2: int, n2: int
) -> TwoProportionTestResult:
    """İki bağımsız oranın (örn. "örüntülü" vs "baz oran") istatistiksel olarak
    farklı olup olmadığını test eder (iki örneklemli z-testi).

    Pattern discovery'de: bir örüntünün başarı oranının, o örüntü olmadan
    gözlemlenen baz orandan **istatistiksel olarak anlamlı** şekilde farklı
    olup olmadığını doğrulamak için kullanılır (bkz. Belge 04, madde 9 —
    Faz 3 istek listesi madde 4, "P-value").

    Returns:
        ``TwoProportionTestResult(z_statistic, p_value)``. ``p_value`` çok
        küçükse (örn. < 0.05), gözlenen fark tesadüften kaynaklanmıyor
        olabilir (istatistiksel anlamlılık — nedensellik değil).
    """
    if n1 == 0 or n2 == 0:
        return TwoProportionTestResult(z_statistic=0.0, p_value=1.0)

    p1 = count1 / n1
    p2 = count2 / n2
    pooled_p = (count1 + count2) / (n1 + n2)
    pooled_se = math.sqrt(pooled_p * (1 - pooled_p) * (1 / n1 + 1 / n2))

    if pooled_se == 0:
        return TwoProportionTestResult(z_statistic=0.0, p_value=1.0)

    z_stat = (p1 - p2) / pooled_se
    p_value = 2 * (1 - stats.norm.cdf(abs(z_stat)))  # iki yönlü test
    return TwoProportionTestResult(z_statistic=float(z_stat), p_value=float(p_value))


__all__ = [
    "precision",
    "recall",
    "f1_score",
    "lift",
    "wilson_confidence_interval",
    "z_score",
    "TwoProportionTestResult",
    "two_proportion_z_test",
]
