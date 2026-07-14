"""İş Yatırım günlük fiyat/hacim (OHLCV) veri adaptörü.

Bkz. Belge 05, madde 3. İş Yatırım'ın (ve benzeri BIST veri sağlayıcılarının)
resmi/kararlı bir genel API sözleşmesi yayınlanmadığından, tam uç nokta
(endpoint) yolu ve alan adları burada **yapılandırılabilir** tutulmuştur;
üretime almadan önce sağlayıcının o anki API/ekran şemasına göre
``base_url``/``price_endpoint_path`` değerlerinin doğrulanması/ayarlanması
gerekir. Adapter'ın asıl değeri — retry/rate limiting, hata yönetimi ve ham
JSON'dan ``RawDataBatch``'e dönüştürme mantığı — sağlayıcıdan bağımsız ve
tam işlevseldir; bu nedenle test edilebilirlik ``httpx.MockTransport`` ile
sağlanır (bkz. ``tests/test_is_yatirim_adapter.py``).
"""

from __future__ import annotations

from datetime import date, datetime

import httpx

from bist_shared.exceptions import ServiceUnavailableError
from bist_shared.logging import get_logger
from collectors.interfaces import FetchParams, RawDataBatch, RawDataRecord
from collectors.retry import AsyncRateLimiter, MaxRetriesExceededError, async_retry

logger = get_logger(__name__)

DEFAULT_BASE_URL = "https://www.isyatirim.com.tr"
DEFAULT_PRICE_ENDPOINT_PATH = (
    "/_layouts/15/IsYatirim.Website/Common/Data.aspx/HisseTekBirGunlukKapanis"
)


class IsYatirimPriceAdapter:
    """İş Yatırım'dan günlük OHLCV verisi çeken adapter (``IDataSourceAdapter``)."""

    def __init__(
        self,
        *,
        base_url: str = DEFAULT_BASE_URL,
        price_endpoint_path: str = DEFAULT_PRICE_ENDPOINT_PATH,
        http_client: httpx.AsyncClient | None = None,
        rate_limiter: AsyncRateLimiter | None = None,
        request_timeout_seconds: float = 10.0,
    ) -> None:
        self._base_url = base_url.rstrip("/")
        self._price_endpoint_path = price_endpoint_path
        self._owns_client = http_client is None
        self._client = http_client or httpx.AsyncClient(timeout=request_timeout_seconds)
        self._rate_limiter = rate_limiter or AsyncRateLimiter(
            max_concurrent=3, min_interval_seconds=0.3
        )

    def get_source_name(self) -> str:
        return "is_yatirim"

    async def aclose(self) -> None:
        """Adapter'ın oluşturduğu HTTP istemcisini kapatır (dışarıdan verilen
        istemciler kapatılmaz — sahiplik dışarıda kalır)."""
        if self._owns_client:
            await self._client.aclose()

    @async_retry(
        max_attempts=3,
        base_delay_seconds=0.5,
        retry_on=(httpx.HTTPError,),
        raise_last_error_on_exhaustion=True,
    )
    async def _fetch_raw(
        self, symbol: str, start_date: date, end_date: date
    ) -> list[dict[str, object]]:
        url = f"{self._base_url}{self._price_endpoint_path}"
        params = {
            "hisse": symbol,
            "startdate": start_date.strftime("%d-%m-%Y"),
            "enddate": end_date.strftime("%d-%m-%Y"),
        }
        async with self._rate_limiter:
            response = await self._client.get(url, params=params)
        response.raise_for_status()
        body = response.json()
        # İş Yatırım'ın tipik yanıt zarfı {"value": [...]}, bazı uçlar
        # doğrudan liste döner; her iki durumu da destekle.
        if isinstance(body, dict) and "value" in body:
            rows = body["value"]
        elif isinstance(body, list):
            rows = body
        else:
            raise ValueError(f"Beklenmeyen yanıt biçimi: {type(body)!r}")
        return list(rows)

    async def fetch(self, params: FetchParams) -> RawDataBatch:
        """Verilen sembol/tarih aralığı için günlük OHLCV verisini çeker."""
        if params.symbol is None:
            raise ValueError("IsYatirimPriceAdapter için 'symbol' zorunludur.")
        if params.start_date is None or params.end_date is None:
            raise ValueError("IsYatirimPriceAdapter için 'start_date' ve 'end_date' zorunludur.")

        try:
            rows = await self._fetch_raw(params.symbol, params.start_date, params.end_date)
        except (httpx.HTTPError, MaxRetriesExceededError) as exc:
            logger.error("is_yatirim_fetch_failed", symbol=params.symbol, error=str(exc))
            raise ServiceUnavailableError(
                message="İş Yatırım veri servisine ulaşılamadı.",
                detail={"symbol": params.symbol, "error": str(exc)},
            ) from exc

        records = [RawDataRecord(payload={**row, "symbol": params.symbol}) for row in rows]
        return RawDataBatch(source_name=self.get_source_name(), records=records)


def parse_is_yatirim_date(value: str) -> date:
    """İş Yatırım'ın tipik tarih biçimini (``GG-AA-YYYY`` veya ISO) ayrıştırır."""
    for fmt in ("%d-%m-%Y", "%Y-%m-%d", "%d.%m.%Y"):
        try:
            return datetime.strptime(value, fmt).date()
        except ValueError:
            continue
    raise ValueError(f"Tanınmayan tarih biçimi: {value!r}")


__all__ = [
    "IsYatirimPriceAdapter",
    "parse_is_yatirim_date",
    "DEFAULT_BASE_URL",
    "DEFAULT_PRICE_ENDPOINT_PATH",
]
