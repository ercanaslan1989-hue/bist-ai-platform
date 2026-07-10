"""Yapılandırılmış (structured) loglama kurulumu.

``structlog`` + standart ``logging`` entegrasyonu kullanılır; tüm loglar
JSON formatında (üretimde) veya renkli konsol formatında (geliştirmede)
üretilir. İstek bazlı izlenebilirlik (request correlation) için
``contextvars`` tabanlı bağlam yönetimi sağlanır (bkz. Belge 02, madde 11).
"""

from __future__ import annotations

import logging
import sys
from typing import Any, cast

import structlog


def configure_logging(log_level: str = "INFO", json_logs: bool = True) -> None:
    """Kök logger'ı ve structlog'u uygulama genelinde kullanılacak şekilde yapılandırır.

    Bu fonksiyon, uygulama başlangıcında (backend ``lifespan``, scheduler
    ``main``, collectors ``main`` vb.) tam olarak bir kez çağrılmalıdır.
    """
    shared_processors: list[Any] = [
        structlog.contextvars.merge_contextvars,
        structlog.processors.add_log_level,
        structlog.processors.TimeStamper(fmt="iso", utc=True),
        structlog.processors.StackInfoRenderer(),
    ]

    renderer: Any = (
        structlog.processors.JSONRenderer() if json_logs else structlog.dev.ConsoleRenderer()
    )

    structlog.configure(
        processors=[
            *shared_processors,
            structlog.stdlib.ProcessorFormatter.wrap_for_formatter,
        ],
        logger_factory=structlog.stdlib.LoggerFactory(),
        wrapper_class=structlog.stdlib.BoundLogger,
        cache_logger_on_first_use=True,
    )

    formatter = structlog.stdlib.ProcessorFormatter(
        foreign_pre_chain=shared_processors,
        processors=[
            structlog.stdlib.ProcessorFormatter.remove_processors_meta,
            renderer,
        ],
    )

    handler = logging.StreamHandler(sys.stdout)
    handler.setFormatter(formatter)

    root_logger = logging.getLogger()
    root_logger.handlers = [handler]
    root_logger.setLevel(log_level.upper())


def get_logger(name: str | None = None) -> structlog.stdlib.BoundLogger:
    """Adlandırılmış (veya kök) bir structlog logger'ı döner."""
    return cast(structlog.stdlib.BoundLogger, structlog.get_logger(name))


def bind_request_id(request_id: str) -> None:
    """Mevcut asyncio görevi/thread bağlamına ``request_id`` bağlar.

    Bağlanan değer, bu bağlamda üretilen tüm log kayıtlarına otomatik olarak
    eklenir (bkz. ``backend/core/middleware.py``).
    """
    structlog.contextvars.bind_contextvars(request_id=request_id)


def clear_request_context() -> None:
    """İstek bazlı log bağlamını temizler (her isteğin sonunda çağrılmalıdır)."""
    structlog.contextvars.clear_contextvars()


__all__ = ["configure_logging", "get_logger", "bind_request_id", "clear_request_context"]
