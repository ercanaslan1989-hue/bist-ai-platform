from __future__ import annotations

from datetime import date, datetime, timezone

import pytest

from bist_shared.exceptions import ValidationAppError
from collectors.interfaces import RawDataRecord
from collectors.normalizers import (
    normalize_is_yatirim_price_bar,
    normalize_kap_announcement,
    normalize_tefas_fund_bar,
)


def test_normalize_is_yatirim_price_bar_success() -> None:
    record = RawDataRecord(
        payload={
            "symbol": "THYAO",
            "HGDG_TARIH": "01-07-2026",
            "HGDG_ACILIS": "285,50",
            "HGDG_MAX": "290,00",
            "HGDG_MIN": "284,00",
            "HGDG_KAPANIS": "288,75",
            "HGDG_HACIM": "12345678",
        }
    )

    bar = normalize_is_yatirim_price_bar(record)

    assert bar["symbol"] == "THYAO"
    assert bar["trade_date"] == date(2026, 7, 1)
    assert bar["open"] == pytest.approx(285.50)
    assert bar["high"] == pytest.approx(290.00)
    assert bar["low"] == pytest.approx(284.00)
    assert bar["close"] == pytest.approx(288.75)
    assert bar["volume"] == 12345678
    assert bar["source"] == "is_yatirim"


def test_normalize_is_yatirim_price_bar_missing_field_raises() -> None:
    record = RawDataRecord(payload={"symbol": "THYAO", "HGDG_TARIH": "01-07-2026"})

    with pytest.raises(ValidationAppError):
        normalize_is_yatirim_price_bar(record)


def test_normalize_kap_announcement_success() -> None:
    record = RawDataRecord(
        payload={
            "stockCode": "THYAO",
            "publishDate": "2026-07-01T10:30:00+03:00",
            "summary": "Yönetim kurulu kararı açıklandı.",
        }
    )

    item = normalize_kap_announcement(record)

    assert item["symbol"] == "THYAO"
    assert item["source_type"] == "kap"
    assert item["raw_content"] == "Yönetim kurulu kararı açıklandı."
    assert isinstance(item["published_at"], datetime)
    assert item["published_at"].tzinfo is not None


def test_normalize_kap_announcement_defaults_publish_date_when_missing() -> None:
    record = RawDataRecord(payload={"stockCode": "THYAO", "summary": "test"})

    item = normalize_kap_announcement(record)

    assert item["published_at"].tzinfo == timezone.utc


def test_normalize_tefas_fund_bar_success() -> None:
    record = RawDataRecord(
        payload={
            "symbol": "AFA",
            "TARIH": "01.07.2026",
            "FIYAT": "0,145713",
            "PAYSAYISI": "17635776524",
        }
    )

    bar = normalize_tefas_fund_bar(record)

    assert bar["symbol"] == "AFA"
    assert bar["trade_date"] == date(2026, 7, 1)
    assert bar["open"] == bar["high"] == bar["low"] == bar["close"] == pytest.approx(0.145713)
    assert bar["source"] == "tefas"


def test_normalize_tefas_fund_bar_missing_field_raises() -> None:
    record = RawDataRecord(payload={"symbol": "AFA"})

    with pytest.raises(ValidationAppError):
        normalize_tefas_fund_bar(record)
