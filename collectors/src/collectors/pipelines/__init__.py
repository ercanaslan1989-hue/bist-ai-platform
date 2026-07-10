"""Veri toplama pipeline orkestrasyonu.

Bkz. Belge 05, madde 4 (Veri Toplama Akışı):
Source Adapter → Normalizer → Validator → Repository → Run Log.
"""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass, field
from datetime import UTC, date, datetime
from typing import Any, Protocol

from bist_shared.logging import get_logger
from collectors.interfaces import FetchParams, IDataSourceAdapter, RawDataRecord
from collectors.validators import ValidationIssue, has_blocking_errors, validate_price_bar

logger = get_logger(__name__)


class IPriceRepository(Protocol):
    """``PriceCollectionPipeline``'ın ihtiyaç duyduğu minimal repository sözleşmesi.

    Somut ``PriceHistoryRepository`` sınıfı yerine bu arayüze bağımlı
    olunması, Dependency Inversion prensibini uygular ve testlerde sahte
    (fake) repository nesneleriyle çalışmayı mümkün kılar.
    """

    async def upsert_price_bars(self, bars: list[dict[str, Any]]) -> int: ...


@dataclass(slots=True)
class CollectionRunResult:
    """Bir toplama çalışmasının (run) özeti (bkz. Belge 08, ``collection_runs``)."""

    source_name: str
    started_at: datetime
    finished_at: datetime
    records_fetched: int = 0
    records_written: int = 0
    records_quarantined: int = 0
    status: str = "success"  # "success" | "partial" | "failed"
    issues: list[ValidationIssue] = field(default_factory=list)
    error: str | None = None

    @property
    def duration_seconds(self) -> float:
        return (self.finished_at - self.started_at).total_seconds()


class PriceCollectionPipeline:
    """İş Yatırım/TEFAS gibi OHLCV kaynakları için toplama pipeline'ı.

    Adapter'dan bağımsızdır: herhangi bir ``IDataSourceAdapter`` + normalize
    fonksiyonu ile çalışır (Open/Closed prensibi — bkz. Belge 05, madde 5).
    """

    def __init__(
        self,
        adapter: IDataSourceAdapter,
        normalize_fn: Callable[[RawDataRecord], dict[str, Any]],
        repository: IPriceRepository,
    ) -> None:
        self._adapter = adapter
        self._normalize_fn = normalize_fn
        self._repository = repository

    async def run(self, symbol: str, start_date: date, end_date: date) -> CollectionRunResult:
        """Tek bir sembol için uçtan uca toplama işlemini yürütür."""
        started_at = datetime.now(UTC)
        source_name = self._adapter.get_source_name()

        try:
            batch = await self._adapter.fetch(
                FetchParams(symbol=symbol, start_date=start_date, end_date=end_date)
            )
        except Exception as exc:  # run sonucu olarak raporlanır
            finished_at = datetime.now(UTC)
            logger.error("collection_run_failed", source=source_name, symbol=symbol, error=str(exc))
            return CollectionRunResult(
                source_name=source_name,
                started_at=started_at,
                finished_at=finished_at,
                status="failed",
                error=str(exc),
            )

        normalized_bars: list[dict[str, Any]] = []
        all_issues: list[ValidationIssue] = []
        quarantined = 0

        for record in batch.records:
            try:
                normalized = self._normalize_fn(record)
            except Exception as exc:  # tek kayıt hatası tüm run'ı düşürmez
                quarantined += 1
                all_issues.append(
                    ValidationIssue(field="normalize", message=str(exc), severity="error")
                )
                continue

            issues = validate_price_bar(normalized)
            all_issues.extend(issues)
            if has_blocking_errors(issues):
                quarantined += 1
                continue
            normalized_bars.append(normalized)

        written = await self._repository.upsert_price_bars(normalized_bars)

        finished_at = datetime.now(UTC)
        status = "success" if quarantined == 0 else ("partial" if written > 0 else "failed")

        logger.info(
            "collection_run_completed",
            source=source_name,
            symbol=symbol,
            fetched=len(batch.records),
            written=written,
            quarantined=quarantined,
            status=status,
        )

        return CollectionRunResult(
            source_name=source_name,
            started_at=started_at,
            finished_at=finished_at,
            records_fetched=len(batch.records),
            records_written=written,
            records_quarantined=quarantined,
            status=status,
            issues=all_issues,
        )


__all__ = ["CollectionRunResult", "IPriceRepository", "PriceCollectionPipeline"]
