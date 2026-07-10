"""Merkezi exception handler'ların (bkz. ``backend.core.exceptions``) Belge 09
standart hata gövdesini doğru ürettiğini doğrulayan testler.

Test amaçlı, ``AppError`` fırlatan geçici bir route uygulamaya eklenir.
"""

from __future__ import annotations

import pytest
from fastapi import FastAPI
from httpx import ASGITransport, AsyncClient

from bist_shared.exceptions import ForbiddenError, NotFoundError


@pytest.fixture
def app_with_error_routes(app: FastAPI) -> FastAPI:
    @app.get("/_test/not-found")
    async def _raise_not_found() -> None:
        raise NotFoundError(resource="Hisse", identifier="XYZ")

    @app.get("/_test/forbidden")
    async def _raise_forbidden() -> None:
        raise ForbiddenError()

    @app.get("/_test/unexpected")
    async def _raise_unexpected() -> None:
        raise RuntimeError("beklenmeyen dahili hata")

    return app


@pytest.mark.asyncio
async def test_app_error_returns_standard_body(app_with_error_routes: FastAPI) -> None:
    transport = ASGITransport(app=app_with_error_routes, raise_app_exceptions=False)  # type: ignore[arg-type]
    async with AsyncClient(transport=transport, base_url="http://testserver") as ac:
        response = await ac.get("/_test/not-found")

    assert response.status_code == 404
    body = response.json()
    assert body["error_code"] == "NOT_FOUND"
    assert body["message"] == "Hisse bulunamadı (id: XYZ)."
    assert body["detail"] is None


@pytest.mark.asyncio
async def test_forbidden_error_returns_403(app_with_error_routes: FastAPI) -> None:
    transport = ASGITransport(app=app_with_error_routes, raise_app_exceptions=False)  # type: ignore[arg-type]
    async with AsyncClient(transport=transport, base_url="http://testserver") as ac:
        response = await ac.get("/_test/forbidden")

    assert response.status_code == 403
    assert response.json()["error_code"] == "FORBIDDEN"


@pytest.mark.asyncio
async def test_unexpected_exception_returns_generic_500_body(
    app_with_error_routes: FastAPI,
) -> None:
    transport = ASGITransport(app=app_with_error_routes, raise_app_exceptions=False)  # type: ignore[arg-type]
    async with AsyncClient(transport=transport, base_url="http://testserver") as ac:
        response = await ac.get("/_test/unexpected")

    assert response.status_code == 500
    body = response.json()
    assert body["error_code"] == "INTERNAL_ERROR"
    # Ham traceback/istisna mesajı istemciye asla sızdırılmamalı.
    assert "beklenmeyen dahili hata" not in body["message"]
