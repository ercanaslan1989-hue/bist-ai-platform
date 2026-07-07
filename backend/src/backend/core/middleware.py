"""HTTP middleware'leri: istek bağlamı/loglama ve güvenlik başlıkları.

Bkz. Belge 09, madde 11 (Denetim Belgesi 12 revizyonu) — güvenlik başlıkları
artık zorunlu bir middleware ile tüm yanıtlara ekleniyor.
"""

from __future__ import annotations

import time
import uuid

from starlette.middleware.base import BaseHTTPMiddleware, RequestResponseEndpoint
from starlette.requests import Request
from starlette.responses import Response

from bist_shared.constants import HEADER_REQUEST_ID
from bist_shared.logging import bind_request_id, clear_request_context, get_logger

logger = get_logger(__name__)


class RequestContextMiddleware(BaseHTTPMiddleware):
    """Her isteğe bir ``request_id`` atar, süresini ölçer ve sonucu loglar."""

    async def dispatch(
        self, request: Request, call_next: RequestResponseEndpoint
    ) -> Response:
        request_id = request.headers.get(HEADER_REQUEST_ID) or uuid.uuid4().hex
        bind_request_id(request_id)
        start = time.perf_counter()

        try:
            response = await call_next(request)
        except Exception:
            duration_ms = (time.perf_counter() - start) * 1000
            logger.exception(
                "request_failed",
                method=request.method,
                path=request.url.path,
                duration_ms=round(duration_ms, 2),
            )
            raise
        else:
            duration_ms = (time.perf_counter() - start) * 1000
            logger.info(
                "request_completed",
                method=request.method,
                path=request.url.path,
                status_code=response.status_code,
                duration_ms=round(duration_ms, 2),
            )
            response.headers[HEADER_REQUEST_ID] = request_id
            return response
        finally:
            clear_request_context()


class SecurityHeadersMiddleware(BaseHTTPMiddleware):
    """Tüm yanıtlara temel güvenlik başlıklarını ekler."""

    async def dispatch(
        self, request: Request, call_next: RequestResponseEndpoint
    ) -> Response:
        response = await call_next(request)
        response.headers["X-Content-Type-Options"] = "nosniff"
        response.headers["X-Frame-Options"] = "DENY"
        response.headers["Strict-Transport-Security"] = "max-age=63072000; includeSubDomains"
        # [DÜZELTME] Swagger UI/ReDoc, sayfa içine satır içi (inline) bir
        # başlatma <script> etiketi ekler; bu nedenle `script-src` için de
        # 'unsafe-inline' gereklidir (yalnızca aynı origin + satır içi script
        # çalıştırmaya izin verir, dış/üçüncü parti script'ler hâlâ engellidir).
        response.headers["Content-Security-Policy"] = (
            "default-src 'self'; "
            "style-src 'self' 'unsafe-inline'; "
            "script-src 'self' 'unsafe-inline'; "
            "img-src 'self' data:;"
        )
        response.headers["Referrer-Policy"] = "no-referrer"
        return response


__all__ = ["RequestContextMiddleware", "SecurityHeadersMiddleware"]
