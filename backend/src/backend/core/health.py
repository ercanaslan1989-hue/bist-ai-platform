"""Health-check endpoint'leri.

- ``GET /health``       → liveness: sürecin ayakta olup olmadığını kontrol
  eder, hiçbir dış bağımlılığa bakmaz (hızlı, k8s ``livenessProbe`` için).
- ``GET /health/ready``  → readiness: PostgreSQL ve Redis'e gerçekten
  bağlanılabildiğini doğrular (k8s ``readinessProbe`` için).
"""

from __future__ import annotations

from fastapi import APIRouter, Depends, status
from fastapi.responses import JSONResponse
from redis.asyncio import Redis
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncEngine

from backend.core.dependencies import get_db_engine, get_redis_client
from bist_shared.logging import get_logger

router = APIRouter(tags=["health"])
logger = get_logger(__name__)


@router.get("/health", summary="Liveness kontrolü")
async def liveness() -> dict[str, str]:
    """Sürecin çalışır durumda olduğunu doğrular; dış bağımlılık kontrol etmez."""
    return {"status": "ok"}


@router.get("/health/ready", summary="Readiness kontrolü (DB + Redis)")
async def readiness(
    engine: AsyncEngine = Depends(get_db_engine),
    redis_client: Redis = Depends(get_redis_client),  # type: ignore[type-arg]
) -> JSONResponse:
    """PostgreSQL ve Redis'e gerçekten bağlanılabildiğini doğrular.

    Her iki bağımlılık da kendi ``try/except`` bloğu içinde ayrı ayrı
    kontrol edilir; biri başarısız olsa bile diğerinin sonucu raporlanır.
    """
    checks: dict[str, str] = {}
    healthy = True

    try:
        async with engine.connect() as connection:
            await connection.execute(text("SELECT 1"))
        checks["database"] = "ok"
    except Exception as exc:
        healthy = False
        checks["database"] = "error"
        logger.error("readiness_check_failed", component="database", error=str(exc))

    try:
        await redis_client.ping()
        checks["redis"] = "ok"
    except Exception as exc:
        healthy = False
        checks["redis"] = "error"
        logger.error("readiness_check_failed", component="redis", error=str(exc))

    status_code = status.HTTP_200_OK if healthy else status.HTTP_503_SERVICE_UNAVAILABLE
    return JSONResponse(
        status_code=status_code,
        content={"status": "ok" if healthy else "unhealthy", "checks": checks},
    )


__all__ = ["router"]
