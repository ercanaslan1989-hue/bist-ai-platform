"""``/api/v1/version`` endpoint testi."""

from __future__ import annotations

import pytest
from httpx import AsyncClient

from bist_shared.constants import APP_VERSION


@pytest.mark.asyncio
async def test_version_returns_expected_fields(client: AsyncClient) -> None:
    response = await client.get("/api/v1/version")

    assert response.status_code == 200
    body = response.json()
    assert body["version"] == APP_VERSION
    assert body["name"] == "BIST AI Platformu"
    assert body["environment"] == "development"


@pytest.mark.asyncio
async def test_version_is_under_api_v1_prefix(client: AsyncClient) -> None:
    unversioned_response = await client.get("/version")
    versioned_response = await client.get("/api/v1/version")

    assert unversioned_response.status_code == 404
    assert versioned_response.status_code == 200
