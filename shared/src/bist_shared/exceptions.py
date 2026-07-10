"""Uygulama genelinde kullanılan özel hata (exception) sınıfları.

Bu modül, backend/database/collectors/ai_engine/scheduler modüllerinin tamamı
tarafından paylaşılan hata sözleşmesini tanımlar. API katmanı bu hataları
Belge 09 (API Yapısı) içinde tanımlanan standart hata gövdesine çevirir:

    {"error_code": "...", "message": "...", "detail": ...}

Kural: Bu modül hiçbir dış pakete (FastAPI, SQLAlchemy) bağımlı değildir;
saf Python'dur (Clean Architecture — Belge 02, madde 7.1).
"""

from __future__ import annotations

from typing import Any


class AppError(Exception):
    """Tüm uygulama hatalarının temel sınıfı.

    Alt sınıflar ``error_code`` ve ``status_code`` sınıf özniteliklerini
    tanımlamalıdır. ``message`` kullanıcıya gösterilecek Türkçe metindir;
    ``detail`` ise (varsa) makine tarafından okunabilir ek bilgidir.
    """

    error_code: str = "INTERNAL_ERROR"
    status_code: int = 500

    def __init__(self, message: str, detail: Any | None = None) -> None:
        self.message = message
        self.detail = detail
        super().__init__(message)

    def to_dict(self) -> dict[str, Any]:
        """API yanıtı için standart hata gövdesini üretir."""
        return {
            "error_code": self.error_code,
            "message": self.message,
            "detail": self.detail,
        }

    def __repr__(self) -> str:  # pragma: no cover - basit temsil
        return (
            f"{self.__class__.__name__}(error_code={self.error_code!r}, message={self.message!r})"
        )


class ValidationAppError(AppError):
    """Girdi doğrulama hatası (HTTP 422)."""

    error_code = "VALIDATION_ERROR"
    status_code = 422

    def __init__(self, message: str = "Girdi doğrulama hatası.", detail: Any | None = None) -> None:
        super().__init__(message, detail)


class UnauthorizedError(AppError):
    """Kimlik doğrulama eksik veya geçersiz (HTTP 401)."""

    error_code = "UNAUTHORIZED"
    status_code = 401

    def __init__(
        self,
        message: str = "Kimlik doğrulama gerekli veya geçersiz.",
        detail: Any | None = None,
    ) -> None:
        super().__init__(message, detail)


class ForbiddenError(AppError):
    """Yetki yetersiz (HTTP 403)."""

    error_code = "FORBIDDEN"
    status_code = 403

    def __init__(
        self, message: str = "Bu işlem için yetkiniz yok.", detail: Any | None = None
    ) -> None:
        super().__init__(message, detail)


class NotFoundError(AppError):
    """Kaynak bulunamadı (HTTP 404).

    ``resource``/``identifier`` verilirse mesaj otomatik oluşturulur; aksi
    halde açık bir ``message`` beklenir.
    """

    error_code = "NOT_FOUND"
    status_code = 404

    def __init__(
        self,
        message: str | None = None,
        *,
        resource: str | None = None,
        identifier: str | None = None,
        detail: Any | None = None,
    ) -> None:
        if message is None:
            if resource and identifier:
                message = f"{resource} bulunamadı (id: {identifier})."
            elif resource:
                message = f"{resource} bulunamadı."
            else:
                message = "Kayıt bulunamadı."
        self.resource = resource
        self.identifier = identifier
        super().__init__(message, detail)


class ConflictError(AppError):
    """Kaynak mevcut durumla çakışıyor (HTTP 409)."""

    error_code = "CONFLICT"
    status_code = 409

    def __init__(
        self,
        message: str = "Kaynak mevcut durumla çakışıyor.",
        detail: Any | None = None,
    ) -> None:
        super().__init__(message, detail)


class RateLimitedError(AppError):
    """İstek sınırı aşıldı (HTTP 429)."""

    error_code = "RATE_LIMITED"
    status_code = 429

    def __init__(self, message: str = "İstek sınırı aşıldı.", detail: Any | None = None) -> None:
        super().__init__(message, detail)


class ServiceUnavailableError(AppError):
    """Bağımlı bir servis (DB/Redis/AI Engine) şu anda kullanılamıyor (HTTP 503)."""

    error_code = "SERVICE_UNAVAILABLE"
    status_code = 503

    def __init__(
        self,
        message: str = "Servis şu anda kullanılamıyor.",
        detail: Any | None = None,
    ) -> None:
        super().__init__(message, detail)


class InternalError(AppError):
    """Beklenmeyen sunucu hatası (HTTP 500)."""

    error_code = "INTERNAL_ERROR"
    status_code = 500

    def __init__(
        self,
        message: str = "Beklenmeyen bir sunucu hatası oluştu.",
        detail: Any | None = None,
    ) -> None:
        super().__init__(message, detail)


__all__ = [
    "AppError",
    "ValidationAppError",
    "UnauthorizedError",
    "ForbiddenError",
    "NotFoundError",
    "ConflictError",
    "RateLimitedError",
    "ServiceUnavailableError",
    "InternalError",
]
