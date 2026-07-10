from __future__ import annotations

from datetime import date

import httpx
import pytest

from bist_shared.exceptions import ServiceUnavailableError
from collectors.interfaces import FetchParams
from collectors.sources.tefas.tefas_adapter import TefasFundAdapter


@pytest.mark.asyncio
async def test_fetch_returns_fund_data_on_success() -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(200, json={"data": [{"TARIH": "01.07.2026", "FIYAT": "0,145713"}]})

    adapter = TefasFundAdapter(
        http_client=httpx.AsyncClient(transport=httpx.MockTransport(handler))
    )

    batch = await adapter.fetch(
        FetchParams(symbol="AFA", start_date=date(2026, 7, 1), end_date=date(2026, 7, 1))
    )

    assert batch.source_name == "tefas"
    assert len(batch) == 1
    await adapter.aclose()


@pytest.mark.asyncio
async def test_fetch_raises_service_unavailable_on_error() -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(502)

    adapter = TefasFundAdapter(
        http_client=httpx.AsyncClient(transport=httpx.MockTransport(handler))
    )

    with pytest.raises(ServiceUnavailableError):
        await adapter.fetch(
            FetchParams(symbol="AFA", start_date=date(2026, 7, 1), end_date=date(2026, 7, 1))
        )
    await adapter.aclose()


@pytest.mark.asyncio
async def test_fetch_requires_symbol() -> None:
    adapter = TefasFundAdapter(http_client=httpx.AsyncClient())
    with pytest.raises(ValueError, match="symbol"):
        await adapter.fetch(FetchParams(start_date=date(2026, 7, 1), end_date=date(2026, 7, 1)))
    await adapter.aclose()


def test_get_source_name() -> None:
    adapter = TefasFundAdapter(http_client=httpx.AsyncClient())
    assert adapter.get_source_name() == "tefas"
