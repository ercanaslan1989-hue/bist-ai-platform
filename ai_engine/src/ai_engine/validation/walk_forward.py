"""Walk-Forward Validation — look-ahead bias ve data leakage koruması.

Bkz. Faz 3 istek listesi (madde 5) ve Belge 04, madde 10 (Veri Sızıntısı
Önlemleri). Finansal zaman serilerinde rastgele (k-fold) çapraz doğrulama
KULLANILMAZ; bu ciddi bir veri sızıntısı kaynağıdır (gelecekteki veriyle
geçmişi tahmin etmiş gibi yanıltıcı sonuç üretir). Bunun yerine zaman
sırasını koruyan rolling/expanding window bölünmeleri kullanılır.
"""

from __future__ import annotations

from collections.abc import Iterator
from dataclasses import dataclass, field

import numpy as np
import numpy.typing as npt
import pandas as pd


class LookAheadBiasError(Exception):
    """Zaman sıralamasının bozuk olduğu veya train/test'in çakıştığı durumlarda fırlatılır."""


@dataclass(frozen=True, slots=True)
class FoldIndices:
    """Tek bir walk-forward fold'unun train/test indeksleri."""

    fold_number: int
    train_indices: npt.NDArray[np.float64]
    test_indices: npt.NDArray[np.float64]


def assert_chronological_order(dates: pd.Series) -> None:
    """Serinin artan (kronolojik) sırada olduğunu doğrular.

    Bkz. Belge 04, madde 10 — feature/target üretiminin ön koşulu. Sıralama
    bozuksa tüm rolling/ewm/forward-return hesaplamaları anlamsızlaşır.
    """
    if not dates.is_monotonic_increasing:
        raise LookAheadBiasError(
            "Tarih serisi kronolojik (artan) sırada değil; bu, rolling/forward-return "
            "hesaplamalarının look-ahead bias içermesine yol açar."
        )


def assert_no_index_overlap(train_indices: npt.NDArray[np.float64], test_indices: npt.NDArray[np.float64]) -> None:
    """Train ve test indekslerinin kesişmediğini doğrular (temel data leakage kontrolü)."""
    overlap = set(train_indices) & set(test_indices)
    if overlap:
        raise LookAheadBiasError(f"Train ve test indeksleri kesişiyor: {sorted(overlap)[:10]}...")


def assert_train_precedes_test(train_indices: npt.NDArray[np.float64], test_indices: npt.NDArray[np.float64]) -> None:
    """Tüm train indekslerinin, tüm test indekslerinden **önce** geldiğini doğrular.

    Bu, walk-forward validation'ın temel garantisidir: model, yalnızca
    kendisinden zaman olarak önce gelen veriyle "eğitilmiş" (veya örüntü
    keşfi yapılmış) olmalıdır.
    """
    if len(train_indices) == 0 or len(test_indices) == 0:
        return
    if train_indices.max() >= test_indices.min():
        raise LookAheadBiasError(
            f"Train indeksleri ({train_indices.max()}) test indekslerinden "
            f"({test_indices.min()}) önce bitmiyor — look-ahead bias riski."
        )


def rolling_window_split(
    n_samples: int, *, train_size: int, test_size: int, step: int
) -> Iterator[FoldIndices]:
    """Sabit boyutlu (rolling) pencere ile walk-forward bölünmeleri üretir.

    Her fold'da train penceresi ``train_size`` sabit kalır ve zamanla ileri
    kayar (öndeki eski veri düşürülür) — rejim değişimlerine daha hızlı
    adapte olmak istendiğinde tercih edilir.
    """
    if train_size <= 0 or test_size <= 0 or step <= 0:
        raise ValueError("train_size, test_size ve step pozitif olmalıdır.")

    fold_number = 0
    start = 0
    while start + train_size + test_size <= n_samples:
        train_indices = np.arange(start, start + train_size)
        test_indices = np.arange(start + train_size, start + train_size + test_size)
        yield FoldIndices(fold_number=fold_number, train_indices=train_indices, test_indices=test_indices)
        fold_number += 1
        start += step


def expanding_window_split(
    n_samples: int, *, initial_train_size: int, test_size: int, step: int
) -> Iterator[FoldIndices]:
    """Genişleyen (expanding) pencere ile walk-forward bölünmeleri üretir.

    Train penceresi her fold'da büyür (hiçbir geçmiş veri atılmaz) — örüntü
    keşfi için genellikle tercih edilen yaklaşımdır, çünkü istatistiksel
    güç (örneklem büyüklüğü) zamanla artar.
    """
    if initial_train_size <= 0 or test_size <= 0 or step <= 0:
        raise ValueError("initial_train_size, test_size ve step pozitif olmalıdır.")

    fold_number = 0
    train_end = initial_train_size
    while train_end + test_size <= n_samples:
        train_indices = np.arange(0, train_end)
        test_indices = np.arange(train_end, train_end + test_size)
        yield FoldIndices(fold_number=fold_number, train_indices=train_indices, test_indices=test_indices)
        fold_number += 1
        train_end += step


@dataclass(slots=True)
class OutOfSampleFoldResult:
    """Bir fold için, bir örüntünün out-of-sample (test seti üzerindeki) performansı."""

    fold_number: int
    train_size: int
    test_size: int
    test_pattern_count: int
    test_precision: float
    train_precision: float
    precision_drift: float  # train_precision - test_precision (pozitifse aşırı öğrenme şüphesi)


@dataclass(slots=True)
class WalkForwardReport:
    """Tüm fold'lar üzerinden özetlenmiş walk-forward doğrulama raporu."""

    fold_results: list[OutOfSampleFoldResult] = field(default_factory=list)

    @property
    def mean_test_precision(self) -> float:
        if not self.fold_results:
            return 0.0
        return sum(f.test_precision for f in self.fold_results) / len(self.fold_results)

    @property
    def mean_precision_drift(self) -> float:
        if not self.fold_results:
            return 0.0
        return sum(f.precision_drift for f in self.fold_results) / len(self.fold_results)

    @property
    def is_stable(self) -> bool:
        """Ortalama precision-drift makul (aşırı öğrenme şüphesi düşük) mi?

        0.15'lik eşik (train precision'ın test precision'dan >15 puan
        yüksek olması) pratik bir aşırı öğrenme uyarı sınırıdır; kesin bir
        istatistiksel test değildir, yalnızca bir sinyal eşiğidir.
        """
        return self.mean_precision_drift < 0.15


class WalkForwardValidator:
    """Bir örüntünün (feature koşulu) out-of-sample kararlılığını doğrular."""

    def validate_pattern(
        self,
        pattern_mask: pd.Series,
        target: pd.Series,
        folds: Iterator[FoldIndices],
    ) -> WalkForwardReport:
        """Verilen fold'ların her birinde, örüntünün train/test precision'ını karşılaştırır.

        Args:
            pattern_mask: Örüntünün her satırda gözlemlenip gözlemlenmediğini
                gösteren boolean seri (``discretize_features`` + koşul ile üretilir).
            target: İkili (0/1) hedef serisi (``targets.generate_binary_target``).
            folds: ``rolling_window_split``/``expanding_window_split`` çıktısı.
        """
        report = WalkForwardReport()

        for fold in folds:
            assert_no_index_overlap(fold.train_indices, fold.test_indices)
            assert_train_precedes_test(fold.train_indices, fold.test_indices)

            train_mask = pattern_mask.iloc[fold.train_indices]
            train_target = target.iloc[fold.train_indices]
            test_mask = pattern_mask.iloc[fold.test_indices]
            test_target = target.iloc[fold.test_indices]

            train_valid = train_target.notna() & train_mask
            test_valid = test_target.notna() & test_mask

            train_pattern_count = int(train_valid.sum())
            test_pattern_count = int(test_valid.sum())

            train_precision = (
                float(train_target[train_valid].sum() / train_pattern_count)
                if train_pattern_count > 0
                else 0.0
            )
            test_precision = (
                float(test_target[test_valid].sum() / test_pattern_count)
                if test_pattern_count > 0
                else 0.0
            )

            report.fold_results.append(
                OutOfSampleFoldResult(
                    fold_number=fold.fold_number,
                    train_size=len(fold.train_indices),
                    test_size=len(fold.test_indices),
                    test_pattern_count=test_pattern_count,
                    test_precision=test_precision,
                    train_precision=train_precision,
                    precision_drift=train_precision - test_precision,
                )
            )

        return report


__all__ = [
    "LookAheadBiasError",
    "FoldIndices",
    "assert_chronological_order",
    "assert_no_index_overlap",
    "assert_train_precedes_test",
    "rolling_window_split",
    "expanding_window_split",
    "OutOfSampleFoldResult",
    "WalkForwardReport",
    "WalkForwardValidator",
]
