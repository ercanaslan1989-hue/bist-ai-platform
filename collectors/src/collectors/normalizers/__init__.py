"""Normalizer fonksiyonları — farklı kaynak formatlarını ortak iç veri
modeline (``PriceHistory``/``RawTextItem`` alanlarıyla uyumlu dict) dönüştürür.

Bkz. Belge 05, madde 3 (Pipeline). Her normalizer, kendi kaynağının ham
alan adlarını bilir; pipeline/validator katmanları bu detaydan habersizdir.
"""

from __future__ import annotations

from datetime import UTC, date, datetime
from typing import Any

from bist_shared.exceptions import ValidationAppError
from collectors.interfaces import RawDataRecord


def _parse_decimal(value: Any) -> float:
    """Türkçe biçimli (virgüllü/noktalı binlik ayraçlı) sayıları da ayrıştırır."""
    if isinstance(value, int | float):
        return float(value)
    if isinstance(value, str):
        if "," in value:
            cleaned = value.strip().replace(".", "").replace(",", ".")
        else:
            cleaned = value.strip()
        try:
            return float(cleaned)
        except ValueError as exc:
            raise ValidationAppError(f"Sayısal değer ayrıştırılamadı: {value!r}") from exc
    raise ValidationAppError(f"Beklenmeyen sayısal tip: {type(value)!r}")


def normalize_is_yatirim_price_bar(record: RawDataRecord) -> dict[str, Any]:
    """İş Yatırım ham fiyat kaydını ortak OHLCV şemasına dönüştürür.

    Beklenen ham alanlar (sağlayıcı şemasına göre değişebilir — bkz.
    ``sources/market_data/is_yatirim.py`` docstring'i): ``HGDG_TARIH``,
    ``HGDG_ACILIS``, ``HGDG_MAX``, ``HGDG_MIN``, ``HGDG_KAPANIS``,
    ``HGDG_HACIM``.
    """
    payload = record.payload
    try:
        raw_date = payload["HGDG_TARIH"]
        trade_date = (
            datetime.strptime(str(raw_date), "%d-%m-%Y").date()
            if not isinstance(raw_date, date)
            else raw_date
        )
        return {
            "symbol": payload["symbol"],
            "trade_date": trade_date,
            "open": _parse_decimal(payload["HGDG_ACILIS"]),
            "high": _parse_decimal(payload["HGDG_MAX"]),
            "low": _parse_decimal(payload["HGDG_MIN"]),
            "close": _parse_decimal(payload["HGDG_KAPANIS"]),
            "volume": int(_parse_decimal(payload.get("HGDG_HACIM", 0))),
            "source": "is_yatirim",
        }
    except KeyError as exc:
        raise ValidationAppError(f"İş Yatırım kaydında beklenen alan eksik: {exc}") from exc


def normalize_kap_announcement(record: RawDataRecord) -> dict[str, Any]:
    """KAP ham bildirim kaydını ``raw_text_items`` şemasına dönüştürür."""
    payload = record.payload
    try:
        published_raw = payload.get("publishDate") or payload.get("date")
        published_at = (
            datetime.fromisoformat(str(published_raw))
            if published_raw
            else datetime.now(UTC)
        )
        if published_at.tzinfo is None:
            published_at = published_at.replace(tzinfo=UTC)
        return {
            "symbol": payload.get("stockCode") or payload.get("mkkMemberOid"),
            "source_type": "kap",
            "source_name": "KAP",
            "published_at": published_at,
            "raw_content": str(payload.get("summary") or payload.get("subject") or ""),
            "language": "tr",
        }
    except (KeyError, ValueError) as exc:
        raise ValidationAppError(f"KAP kaydı ayrıştırılamadı: {exc}") from exc


def normalize_tefas_fund_bar(record: RawDataRecord) -> dict[str, Any]:
    """TEFAS ham fon fiyat kaydını ortak OHLCV benzeri şemaya dönüştürür.

    TEFAS günlük fon verisi tek bir kapanış fiyatı (NAV) içerir; OHLC
    alanları bu tek fiyata eşitlenir (fonlar için gün içi fiyat hareketi
    kavramı hisse senedindeki gibi yoktur).
    """
    payload = record.payload
    try:
        raw_date = payload.get("TARIH") or payload.get("date")
        trade_date = (
            datetime.strptime(str(raw_date), "%d.%m.%Y").date()
            if not isinstance(raw_date, date)
            else raw_date
        )
        price = _parse_decimal(payload.get("FIYAT") or payload.get("price", 0))
        return {
            "symbol": payload["symbol"],
            "trade_date": trade_date,
            "open": price,
            "high": price,
            "low": price,
            "close": price,
            "volume": int(_parse_decimal(payload.get("PAYSAYISI") or payload.get("shares", 0))),
            "source": "tefas",
        }
    except (KeyError, ValueError) as exc:
        raise ValidationAppError(f"TEFAS kaydı ayrıştırılamadı: {exc}") from exc


__all__ = [
    "normalize_is_yatirim_price_bar",
    "normalize_kap_announcement",
    "normalize_tefas_fund_bar",
]
