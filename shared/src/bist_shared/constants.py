"""Uygulama genelinde kullanılan sabitler ve temel enum'lar.

Bkz. Belge 07 (Authentication) madde 4.1 — ``Role`` (yetki) ve
``SubscriptionTier`` (ticari plan) kasıtlı olarak birbirinden ayrı iki
enum'dur; bunları tek bir alanda birleştirmek denetimde (Belge 12, madde 3
ve 9) tespit edilen bir tasarım hatasıydı.
"""

from __future__ import annotations

from enum import Enum

#: Uygulamanın sürüm numarası (tek doğruluk kaynağı — Belge 09 madde 8).
APP_VERSION: str = "0.1.0"

#: Tüm REST API endpoint'lerinin ortak öneki (Belge 09, madde 1).
API_V1_PREFIX: str = "/api/v1"

#: İstek izleme (request correlation) için kullanılan HTTP header adı.
HEADER_REQUEST_ID: str = "X-Request-ID"

#: Sayfalama varsayılan/azami değerleri (Belge 09, madde 1).
DEFAULT_PAGE_SIZE: int = 20
MAX_PAGE_SIZE: int = 100


class Environment(str, Enum):
    """Uygulamanın çalıştığı ortam."""

    DEVELOPMENT = "development"
    STAGING = "staging"
    PRODUCTION = "production"
    TEST = "test"


class Role(str, Enum):
    """Sistem içi yetki (authorization) seviyesi — bkz. Belge 07, madde 4.1."""

    USER = "user"
    ADMIN = "admin"


class SubscriptionTier(str, Enum):
    """Ticari plan (abonelik) seviyesi — ``Role``'den bağımsızdır."""

    FREE = "free"
    PREMIUM = "premium"


class ClientType(str, Enum):
    """Auth akışının farklılaştığı istemci türü — bkz. Belge 07, madde 9.1."""

    WEB = "web"
    MOBILE = "mobile"


__all__ = [
    "APP_VERSION",
    "API_V1_PREFIX",
    "HEADER_REQUEST_ID",
    "DEFAULT_PAGE_SIZE",
    "MAX_PAGE_SIZE",
    "Environment",
    "Role",
    "SubscriptionTier",
    "ClientType",
]
