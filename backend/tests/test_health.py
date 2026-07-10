"""``/health`` ve ``/health/ready`` endpoint testleri.

Sahte (fake) DB engine / Redis istemcisi, ``conftest.py`` içinde tanımlı
fixture'lar (``healthy_engine``, ``failing_engine``, ``healthy_redis``,
``failing_redis``) üzerinden enjekte edilir; dosyalar arası doğrudan import
kasıtlı olarak yapılmaz (bkz. conftest.py üst açıklaması — pytest'in birden
fazla ``tests`` paketi arasında modül adı çakışmasını önlemek için).
"""

from __future__ import annotations

import pytest
from fastapi import FastAPI
from httpx import ASGITransport, AsyncClient

from backend.core.dependencies import get_db_engine, get_redis_client


@pytest.mark.asyncio
async def test_liveness_returns_ok(client: AsyncClient) -> None:
    response = await client.get("/health")

    assert response.status_code == 200
    assert response.json() == {"status": "ok"}


@pytest.mark.asyncio
async def test_liveness_does_not_require_dependencies(client: AsyncClient) -> None:
    """Liveness, DB/Redis'e hiç bakmamalıdır (override yapılmadan da 200 dönmeli)."""
    response = await client.get("/health")
    assert response.status_code == 200


@pytest.mark.asyncio
async def test_readiness_returns_200_when_all_healthy(
    app: FastAPI, healthy_engine: object, healthy_redis: object
) -> None:
    app.dependency_overrides[get_db_engine] = lambda: healthy_engine
    app.dependency_overrides[get_redis_client] = lambda: healthy_redis

    transport = ASGITransport(app=app, raise_app_exceptions=False)  # type: ignore[arg-type]
    async with AsyncClient(transport=transport, base_url="http://testserver") as ac:
        response = await ac.get("/health/ready")

    assert response.status_code == 200
    body = response.json()
    assert body["status"] == "ok"
    assert body["checks"] == {"database": "ok", "redis": "ok"}


@pytest.mark.asyncio
async def test_readiness_returns_503_when_database_down(
    app: FastAPI, failing_engine: object, healthy_redis: object
) -> None:
    app.dependency_overrides[get_db_engine] = lambda: failing_engine
    app.dependency_overrides[get_redis_client] = lambda: healthy_redis

    transport = ASGITransport(app=app, raise_app_exceptions=False)  # type: ignore[arg-type]
    async with AsyncClient(transport=transport, base_url="http://testserver") as ac:
        response = await ac.get("/health/ready")

    assert response.status_code == 503
    body = response.json()
    assert body["status"] == "unhealthy"
    assert body["checks"]["database"] == "error"
    assert body["checks"]["redis"] == "ok"


@pytest.mark.asyncio
async def test_readiness_returns_503_when_redis_down(
    app: FastAPI, healthy_engine: object, failing_redis: object
) -> None:
    app.dependency_overrides[get_db_engine] = lambda: healthy_engine
    app.dependency_overrides[get_redis_client] = lambda: failing_redis

    transport = ASGITransport(app=app, raise_app_exceptions=False)  # type: ignore[arg-type]
    async with AsyncClient(transport=transport, base_url="http://testserver") as ac:
        response = await ac.get("/health/ready")

    assert response.status_code == 503
    body = response.json()
    assert body["checks"]["database"] == "ok"
    assert body["checks"]["redis"] == "error"


@pytest.mark.asyncio
async def test_readiness_returns_503_when_both_down(
    app: FastAPI, failing_engine: object, failing_redis: object
) -> None:
    app.dependency_overrides[get_db_engine] = lambda: failing_engine
    app.dependency_overrides[get_redis_client] = lambda: failing_redis

    transport = ASGITransport(app=app, raise_app_exceptions=False)  # type: ignore[arg-type]
    async with AsyncClient(transport=transport, base_url="http://testserver") as ac:
        response = await ac.get("/health/ready")

    assert response.status_code == 503
    body = response.json()
    assert body["checks"] == {"database": "error", "redis": "error"}


@pytest.mark.asyncio
async def test_response_has_request_id_header(client: AsyncClient) -> None:
    response = await client.get("/health")
    assert "X-Request-ID" in response.headers


@pytest.mark.asyncio
async def test_response_has_security_headers(client: AsyncClient) -> None:
    response = await client.get("/health")
    assert response.headers["X-Content-Type-Options"] == "nosniff"
    assert response.headers["X-Frame-Options"] == "DENY"
    assert "Strict-Transport-Security" in response.headers
