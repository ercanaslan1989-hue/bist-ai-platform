import logging

import structlog

from bist_shared.logging import (
    bind_request_id,
    clear_request_context,
    configure_logging,
    get_logger,
)


def test_configure_logging_sets_root_handler_and_level() -> None:
    configure_logging(log_level="DEBUG", json_logs=True)
    root = logging.getLogger()
    assert root.level == logging.DEBUG
    assert len(root.handlers) == 1


def test_configure_logging_console_mode_does_not_raise() -> None:
    configure_logging(log_level="INFO", json_logs=False)
    root = logging.getLogger()
    assert root.level == logging.INFO


def test_get_logger_returns_usable_logger() -> None:
    configure_logging()
    logger = get_logger("test.module")
    assert logger is not None
    # Loglama sırasında exception fırlatılmamalı.
    logger.info("test_event", extra_field="deger")


def test_bind_and_clear_request_id() -> None:
    configure_logging()
    clear_request_context()
    bind_request_id("abc-123")
    context = structlog.contextvars.get_contextvars()
    assert context.get("request_id") == "abc-123"

    clear_request_context()
    context_after = structlog.contextvars.get_contextvars()
    assert "request_id" not in context_after
