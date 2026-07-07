"""Backend'e özgü ayar erişimi.

Ham ayarlar ``bist_shared.config`` içinde tanımlıdır (tüm modüller arasında
paylaşılır). Bu modül, yalnızca backend'in (FastAPI uygulamasının) ihtiyaç
duyduğu türetilmiş/ek bilgiyi sağlar; ayar alanlarını tekrar tanımlamaz.
"""

from __future__ import annotations

from bist_shared.config import Settings, get_settings
from bist_shared.constants import Environment

__all__ = ["Settings", "get_settings", "docs_enabled", "app_metadata"]


def docs_enabled(settings: Settings) -> bool:
    """Üretimde otomatik API dokümantasyonu (``/docs``, ``/redoc``) kapatılır.

    Gerekçe: Üretimde iç API şemasının herkese açık biçimde ifşa edilmesi
    istenmeyen bir bilgi sızıntısı riskidir; staging/development'ta ise
    geliştirme kolaylığı için açık bırakılır.
    """
    return settings.app_env != Environment.PRODUCTION


def app_metadata(settings: Settings) -> dict[str, str]:
    """FastAPI uygulama meta verisini (başlık, açıklama) üretir."""
    return {
        "title": settings.app_name,
        "description": (
            "Borsa İstanbul hisseleri için geçmiş veriye dayalı istatistiksel "
            "analiz platformu. Bu API yatırım tavsiyesi üretmez."
        ),
    }
