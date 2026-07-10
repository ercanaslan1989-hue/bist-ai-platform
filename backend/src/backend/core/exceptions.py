"""Merkezi hata (exception) yakalama.

``bist_shared.exceptions.AppError`` alt sınıflarını Belge 09'da tanımlanan
standart JSON hata gövdesine çevirir. Beklenmeyen (yakalanmamış) istisnalar
istemciye asla ham traceback olarak sızdırılmaz; loglanır ve genel bir
``INTERNAL_ERROR`` gövdesi döndürülür.
"""

from __future__ import annotations

from fastapi import FastAPI, Request, status
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse

from bist_shared.exceptions import AppError, InternalError, ValidationAppError
from bist_shared.logging import get_logger

logger = get_logger(__name__)


async def _handle_app_error(request: Request, exc: AppError) -> JSONResponse:
    logger.warning(
        "app_error_handled",
        error_code=exc.error_code,
        path=request.url.path,
        method=request.method,
    )
    return JSONResponse(status_code=exc.status_code, content=exc.to_dict())


async def _handle_validation_error(
    request: Request, exc: RequestValidationError
) -> JSONResponse:
    validation_error = ValidationAppError(detail=exc.errors())
    logger.warning(
        "request_validation_failed",
        path=request.url.path,
        method=request.method,
        errors=exc.errors(),
    )
    return JSONResponse(
        status_code=validation_error.status_code,
        content=validation_error.to_dict(),
    )


async def _handle_unexpected_error(request: Request, exc: Exception) -> JSONResponse:
    logger.error(
        "unhandled_exception",
        path=request.url.path,
        method=request.method,
        exc_info=exc,
    )
    internal_error = InternalError()
    return JSONResponse(
        status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
        content=internal_error.to_dict(),
    )


def register_exception_handlers(app: FastAPI) -> None:
    """Tüm hata yakalayıcıları FastAPI uygulamasına kaydeder.

    Not: ``add_exception_handler`` Starlette stub'larında handler'ın tam
    ``Exception`` alması beklenir; burada spesifik alt sınıflar (``AppError``,
    ``RequestValidationError``) kullanılması FastAPI'de çalışma zamanında
    tamamen geçerlidir (FastAPI bunu resmi olarak destekler) ancak mypy
    stub'ları bunu tam ifade edemez — bu nedenle ``type: ignore`` gereklidir.
    """
    app.add_exception_handler(AppError, _handle_app_error)  # type: ignore[arg-type]
    app.add_exception_handler(RequestValidationError, _handle_validation_error)  # type: ignore[arg-type]
    app.add_exception_handler(Exception, _handle_unexpected_error)


__all__ = ["register_exception_handlers"]
