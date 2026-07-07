from __future__ import annotations

from datetime import date

import httpx
import pytest

from bist_shared.exceptions import ServiceUnavailableError
from collectors.interfaces import FetchParams
from collectors.sources.market_data.is_yatirim import IsYatirimPriceAdapter


def _make_adapter(handler: httpx.MockTransport) -> IsYatirimPriceAdapter:
    client = httpx.AsyncClient(transport=handler)
    return IsYatirimPriceAdapter(http_client=client)


@pytest.mark.asyncio
async def test_fetch_returns_raw_data_batch_on_success() -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(
            200,
            json={
                "value": [
                    {
                        "HGDG_TARIH": "01-07-2026",
                        "HGDG_ACILIS": "285.50",
                        "HGDG_MAX": "290.00",
                        "HGDG_MIN": "284.00",
                        "HGDG_KAPANIS": "288.75",
                        "HGDG_HACIM": "12345678",
                    }
                ]
            },
        )

    adapter = _make_adapter(httpx.MockTransport(handler))

    batch = await adapter.fetch(
        FetchParams(symbol="THYAO", start_date=date(2026, 7, 1), end_date=date(2026, 7, 1))
    )

    assert batch.source_name == "is_yatirim"
    assert len(batch) == 1
    assert batch.records[0].payload["symbol"] == "THYAO"
    await adapter.aclose()


@pytest.mark.asyncio
async def test_fetch_handles_list_response_envelope() -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(200, json=[{"HGDG_TARIH": "01-07-2026"}])

    adapter = _make_adapter(httpx.MockTransport(handler))

    batch = await adapter.fetch(
        FetchParams(symbol="THYAO", start_date=date(2026, 7, 1), end_date=date(2026, 7, 1))
    )

    assert len(batch) == 1
    await adapter.aclose()


@pytest.mark.asyncio
async def test_fetch_raises_service_unavailable_on_http_error() -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(503)

    adapter = _make_adapter(httpx.MockTransport(handler))

    with pytest.raises(ServiceUnavailableError):
        await adapter.fetch(
            FetchParams(symbol="THYAO", start_date=date(2026, 7, 1), end_date=date(2026, 7, 1))
        )
    await adapter.aclose()


@pytest.mark.asyncio
async def test_fetch_requires_symbol() -> None:
    adapter = _make_adapter(httpx.MockTransport(lambda r: httpx.Response(200, json=[])))

    with pytest.raises(ValueError, match="symbol"):
        await adapter.fetch(FetchParams(start_date=date(2026, 7, 1), end_date=date(2026, 7, 1)))
    await adapter.aclose()


@pytest.mark.asyncio
async def test_fetch_requires_date_range() -> None:
    adapter = _make_adapter(httpx.MockTransport(lambda r: httpx.Response(200, json=[])))

    with pytest.raises(ValueError, match="start_date"):
        await adapter.fetch(FetchParams(symbol="THYAO"))
    await adapter.aclose()


def test_get_source_name() -> None:
    adapter = IsYatirimPriceAdapter(http_client=httpx.AsyncClient())
    assert adapter.get_source_name() == "is_yatirim"
