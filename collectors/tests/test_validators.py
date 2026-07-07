from __future__ import annotations

from datetime import date

from collectors.validators import (
    has_blocking_errors,
    validate_date_continuity,
    validate_no_duplicate_dates,
    validate_price_bar,
)


def test_validate_price_bar_accepts_valid_bar() -> None:
    bar = {"open": 100.0, "high": 105.0, "low": 98.0, "close": 102.0, "volume": 1000}
    issues = validate_price_bar(bar)
    assert issues == []


def test_validate_price_bar_rejects_negative_price() -> None:
    bar = {"open": -1.0, "high": 105.0, "low": 98.0, "close": 102.0, "volume": 1000}
    issues = validate_price_bar(bar)
    assert has_blocking_errors(issues)
    assert any(issue.field == "open" for issue in issues)


def test_validate_price_bar_rejects_high_less_than_low() -> None:
    bar = {"open": 100.0, "high": 90.0, "low": 98.0, "close": 95.0, "volume": 1000}
    issues = validate_price_bar(bar)
    assert has_blocking_errors(issues)


def test_validate_price_bar_rejects_close_above_high() -> None:
    bar = {"open": 100.0, "high": 105.0, "low": 98.0, "close": 110.0, "volume": 1000}
    issues = validate_price_bar(bar)
    assert has_blocking_errors(issues)
    assert any(issue.field == "close" for issue in issues)


def test_validate_price_bar_rejects_negative_volume() -> None:
    bar = {"open": 100.0, "high": 105.0, "low": 98.0, "close": 102.0, "volume": -5}
    issues = validate_price_bar(bar)
    assert has_blocking_errors(issues)


def test_validate_date_continuity_no_gap() -> None:
    dates = [date(2026, 7, 1), date(2026, 7, 2), date(2026, 7, 3)]
    issues = validate_date_continuity(dates, max_gap_days=5)
    assert issues == []


def test_validate_date_continuity_detects_large_gap() -> None:
    dates = [date(2026, 7, 1), date(2026, 8, 1)]
    issues = validate_date_continuity(dates, max_gap_days=5)
    assert len(issues) == 1
    assert issues[0].severity == "warning"


def test_validate_no_duplicate_dates_detects_duplicates() -> None:
    dates = [date(2026, 7, 1), date(2026, 7, 1), date(2026, 7, 2)]
    issues = validate_no_duplicate_dates(dates)
    assert len(issues) == 1
    assert issues[0].severity == "error"


def test_validate_no_duplicate_dates_no_duplicates() -> None:
    dates = [date(2026, 7, 1), date(2026, 7, 2)]
    issues = validate_no_duplicate_dates(dates)
    assert issues == []


def test_has_blocking_errors_false_for_warnings_only() -> None:
    from collectors.validators import ValidationIssue

    issues = [ValidationIssue(field="x", message="uyarı", severity="warning")]
    assert has_blocking_errors(issues) is False
