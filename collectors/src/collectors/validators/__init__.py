"""Veri kalitesi doğrulama fonksiyonları.

Bkz. Belge 05, madde 6 (Veri Kalitesi ve Doğrulama Kuralları). Doğrulamadan
geçemeyen kayıtlar reddedilmek yerine ``ValidationIssue`` listesiyle
raporlanır; çağıran taraf (pipeline) bunları karantinaya alma/loglama
kararını verir.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date
from itertools import pairwise
from typing import Any


@dataclass(frozen=True, slots=True)
class ValidationIssue:
    """Tek bir kaydın doğrulamasında bulunan sorun."""

    field: str
    message: str
    severity: str  # "error" | "warning"


def validate_price_bar(bar: dict[str, Any]) -> list[ValidationIssue]:
    """Tek bir OHLCV kaydının mantıksal tutarlılığını doğrular.

    Kontroller: fiyatların pozitif olması, ``high >= low``, ``high``'ın
    açılış/kapanışı kapsaması, hacmin negatif olmaması.
    """
    issues: list[ValidationIssue] = []

    for field in ("open", "high", "low", "close"):
        value = bar.get(field)
        if value is None or value <= 0:
            message = f"{field} pozitif olmalıdır (değer: {value})."
            issues.append(ValidationIssue(field=field, message=message, severity="error"))

    high, low = bar.get("high"), bar.get("low")
    if high is not None and low is not None and high < low:
        message = f"high ({high}) low'dan ({low}) küçük olamaz."
        issues.append(ValidationIssue(field="high", message=message, severity="error"))

    open_, close = bar.get("open"), bar.get("close")
    if high is not None and open_ is not None and open_ > high:
        issues.append(
            ValidationIssue(field="open", message="open, high'dan büyük olamaz.", severity="error")
        )
    if high is not None and close is not None and close > high:
        issues.append(
            ValidationIssue(
                field="close", message="close, high'dan büyük olamaz.", severity="error"
            )
        )
    if low is not None and open_ is not None and open_ < low:
        issues.append(
            ValidationIssue(field="open", message="open, low'dan küçük olamaz.", severity="error")
        )
    if low is not None and close is not None and close < low:
        issues.append(
            ValidationIssue(field="close", message="close, low'dan küçük olamaz.", severity="error")
        )

    volume = bar.get("volume")
    if volume is not None and volume < 0:
        issues.append(
            ValidationIssue(field="volume", message="volume negatif olamaz.", severity="error")
        )

    return issues


def validate_date_continuity(
    trade_dates: list[date], *, max_gap_days: int = 5
) -> list[ValidationIssue]:
    """Sıralı işlem günleri arasında beklenmedik büyük boşluk olup olmadığını kontrol eder.

    ``max_gap_days``, hafta sonu + resmi tatil kombinasyonlarını makul
    şekilde tolere edecek varsayılan bir eşiktir; bunun üzerindeki boşluklar
    "warning" (veri eksikliği şüphesi) olarak işaretlenir, hata olarak değil.
    """
    issues: list[ValidationIssue] = []
    sorted_dates = sorted(trade_dates)
    for previous, current in pairwise(sorted_dates):
        gap = (current - previous).days
        if gap > max_gap_days:
            message = (
                f"{previous.isoformat()} ile {current.isoformat()} arasında "
                f"{gap} günlük boşluk var."
            )
            issues.append(
                ValidationIssue(field="trade_date", message=message, severity="warning")
            )
    return issues


def validate_no_duplicate_dates(trade_dates: list[date]) -> list[ValidationIssue]:
    """Aynı tarih için birden fazla kayıt olup olmadığını kontrol eder."""
    seen: set[date] = set()
    issues: list[ValidationIssue] = []
    for trade_date in trade_dates:
        if trade_date in seen:
            issues.append(
                ValidationIssue(
                    field="trade_date",
                    message=f"{trade_date.isoformat()} için birden fazla kayıt bulundu.",
                    severity="error",
                )
            )
        seen.add(trade_date)
    return issues


def has_blocking_errors(issues: list[ValidationIssue]) -> bool:
    """Listede en az bir ``error`` seviyeli (kaydı reddettirecek) sorun var mı?"""
    return any(issue.severity == "error" for issue in issues)


__all__ = [
    "ValidationIssue",
    "validate_price_bar",
    "validate_date_continuity",
    "validate_no_duplicate_dates",
    "has_blocking_errors",
]
