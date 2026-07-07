from __future__ import annotations

from datetime import date
from typing import Any

import pytest

from collectors.interfaces import FetchParams, IDataSourceAdapter, RawDataBatch, RawDataRecord
from collectors.pipelines import PriceCollectionPipeline


class FakeAdapter:
    def __init__(self, records: list[dict[str, Any]], *, should_fail: bool = False) -> None:
        self._records = records
        self._should_fail = should_fail

    def get_source_name(self) -> str:
        return "fake_source"

    async def fetch(self, params: FetchParams) -> RawDataBatch:
        if self._should_fail:
            raise ConnectionError("kaynağa ulaşılamadı")
        return RawDataBatch(
            source_name="fake_source",
            records=[RawDataRecord(payload=r) for r in self._records],
        )


class FakeRepository:
    def __init__(self) -> None:
        self.written_bars: list[dict[str, Any]] = []

    async def upsert_price_bars(self, bars: list[dict[str, Any]]) -> int:
        self.written_bars.extend(bars)
        return len(bars)


def _identity_normalize(record: RawDataRecord) -> dict[str, Any]:
    return dict(record.payload)


_VALID_BAR = {
    "symbol": "THYAO",
    "trade_date": date(2026, 7, 1),
    "open": 100.0,
    "high": 105.0,
    "low": 98.0,
    "close": 102.0,
    "volume": 1000,
    "source": "fake_source",
}


@pytest.mark.asyncio
async def test_pipeline_run_success() -> None:
    adapter = FakeAdapter([_VALID_BAR])
    repository = FakeRepository()
    pipeline = PriceCollectionPipeline(adapter, _identity_normalize, repository)

    result = await pipeline.run("THYAO", date(2026, 7, 1), date(2026, 7, 1))

    assert result.status == "success"
    assert result.records_fetched == 1
    assert result.records_written == 1
    assert result.records_quarantined == 0
    assert len(repository.written_bars) == 1


@pytest.mark.asyncio
async def test_pipeline_quarantines_invalid_bar() -> None:
    invalid_bar = {**_VALID_BAR, "high": 50.0}  # high < low -> geçersiz
    adapter = FakeAdapter([_VALID_BAR, invalid_bar])
    repository = FakeRepository()
    pipeline = PriceCollectionPipeline(adapter, _identity_normalize, repository)

    result = await pipeline.run("THYAO", date(2026, 7, 1), date(2026, 7, 1))

    assert result.status == "partial"
    assert result.records_fetched == 2
    assert result.records_written == 1
    assert result.records_quarantined == 1


@pytest.mark.asyncio
async def test_pipeline_handles_adapter_failure() -> None:
    adapter = FakeAdapter([], should_fail=True)
    repository = FakeRepository()
    pipeline = PriceCollectionPipeline(adapter, _identity_normalize, repository)

    result = await pipeline.run("THYAO", date(2026, 7, 1), date(2026, 7, 1))

    assert result.status == "failed"
    assert result.error is not None
    assert result.records_written == 0


@pytest.mark.asyncio
async def test_pipeline_handles_normalize_failure_gracefully() -> None:
    def failing_normalize(record: RawDataRecord) -> dict[str, Any]:
        raise ValueError("normalize edilemedi")

    adapter = FakeAdapter([_VALID_BAR])
    repository = FakeRepository()
    pipeline = PriceCollectionPipeline(adapter, failing_normalize, repository)

    result = await pipeline.run("THYAO", date(2026, 7, 1), date(2026, 7, 1))

    assert result.records_quarantined == 1
    assert result.records_written == 0


@pytest.mark.asyncio
async def test_pipeline_all_quarantined_marks_failed() -> None:
    invalid_bar = {**_VALID_BAR, "open": -1.0}
    adapter = FakeAdapter([invalid_bar])
    repository = FakeRepository()
    pipeline = PriceCollectionPipeline(adapter, _identity_normalize, repository)

    result = await pipeline.run("THYAO", date(2026, 7, 1), date(2026, 7, 1))

    assert result.status == "failed"
    assert result.records_written == 0


@pytest.mark.asyncio
async def test_pipeline_duration_is_non_negative() -> None:
    adapter = FakeAdapter([_VALID_BAR])
    repository = FakeRepository()
    pipeline = PriceCollectionPipeline(adapter, _identity_normalize, repository)

    result = await pipeline.run("THYAO", date(2026, 7, 1), date(2026, 7, 1))

    assert result.duration_seconds >= 0
