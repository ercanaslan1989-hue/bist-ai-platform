"""Collector arayüz sözleşmeleri.

Bkz. Belge 05, madde 5. Her veri kaynağı adapter'ı ``IDataSourceAdapter``
protokolünü implemente eder; pipeline/validator/normalizer katmanları bu
soyutlama üzerinden çalışır ve hiçbir kaynağa özel bilgi içermez (Open/Closed
prensibi — yeni kaynak eklemek mevcut kodu değiştirmeyi gerektirmez).
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date
from typing import Any, Protocol, runtime_checkable


@dataclass(frozen=True, slots=True)
class FetchParams:
    """Bir veri toplama çağrısının parametreleri.

    ``symbol`` verilmezse (None), kaynağın desteklediği tüm semboller için
    toplu (bulk) çekim yapılması istenir (kaynağa göre değişir).
    """

    symbol: str | None = None
    start_date: date | None = None
    end_date: date | None = None
    extra: dict[str, Any] = field(default_factory=dict)


@dataclass(frozen=True, slots=True)
class RawDataRecord:
    """Bir kaynaktan gelen tek bir ham kayıt (henüz normalize edilmemiş)."""

    payload: dict[str, Any]


@dataclass(frozen=True, slots=True)
class RawDataBatch:
    """Bir ``fetch()`` çağrısının ürettiği ham kayıt kümesi."""

    source_name: str
    records: list[RawDataRecord]

    def __len__(self) -> int:
        return len(self.records)


@runtime_checkable
class IDataSourceAdapter(Protocol):
    """Tüm veri kaynağı adapter'larının uyması gereken sözleşme."""

    async def fetch(self, params: FetchParams) -> RawDataBatch:
        """Kaynaktan ham veriyi çeker (retry/backoff dahili olarak uygulanır)."""
        ...

    def get_source_name(self) -> str:
        """Kaynağın kısa, benzersiz adını döner (örn. ``is_yatirim``)."""
        ...


__all__ = ["FetchParams", "RawDataRecord", "RawDataBatch", "IDataSourceAdapter"]
