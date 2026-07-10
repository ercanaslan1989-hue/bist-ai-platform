from __future__ import annotations

from datetime import date

import httpx
import pytest

from bist_shared.exceptions import ServiceUnavailableError
from collectors.interfaces import FetchParams
from collectors.sources.kap.kap_adapter import KapAnnouncementsAdapter


@pytest.mark.asyncio
async def test_fetch_returns_announcements_on_success() -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(
            200,
            json=[
                {
                    "stockCode": "THYAO",
                    "publishDate": "2026-07-01T10:00:00+03:00",
                    "summary": "test",
                }
            ],
        )

    adapter = KapAnnouncementsAdapter(
        http_client=httpx.AsyncClient(transport=httpx.MockTransport(handler))
    )

    batch = await adapter.fetch(FetchParams(start_date=date(2026, 7, 1), end_date=date(2026, 7, 1)))

    assert batch.source_name == "kap"
    assert len(batch) == 1
    await adapter.aclose()


@pytest.mark.asyncio
async def test_fetch_handles_dict_envelope() -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(200, json={"disclosures": [{"stockCode": "THYAO"}]})

    adapter = KapAnnouncementsAdapter(
        http_client=httpx.AsyncClient(transport=httpx.MockTransport(handler))
    )

    batch = await adapter.fetch(FetchParams(start_date=date(2026, 7, 1), end_date=date(2026, 7, 1)))

    assert len(batch) == 1
    await adapter.aclose()


@pytest.mark.asyncio
async def test_fetch_raises_service_unavailable_on_error() -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(500)

    adapter = KapAnnouncementsAdapter(
        http_client=httpx.AsyncClient(transport=httpx.MockTransport(handler))
    )

    with pytest.raises(ServiceUnavailableError):
        await adapter.fetch(FetchParams(start_date=date(2026, 7, 1), end_date=date(2026, 7, 1)))
    await adapter.aclose()


@pytest.mark.asyncio
async def test_fetch_requires_date_range() -> None:
    adapter = KapAnnouncementsAdapter(http_client=httpx.AsyncClient())
    with pytest.raises(ValueError, match="start_date"):
        await adapter.fetch(FetchParams())
    await adapter.aclose()


def test_get_source_name() -> None:
    adapter = KapAnnouncementsAdapter(http_client=httpx.AsyncClient())
    assert adapter.get_source_name() == "kap"
