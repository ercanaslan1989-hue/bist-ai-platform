"""TEFAS (Türkiye Elektronik Fon Alım Satım Platformu) veri adaptörü.

Bkz. Belge 05, madde 3 ve Belge 04, madde 13.3 (enstrüman genelleştirmesi —
ileriye dönük). Bu adaptör, `instrument_type=fund` kayıtları için
kullanılacak şekilde tasarlanmıştır; Faz 3'te henüz `fund_details`
tablosuna otomatik yazım yapan bir job'a bağlanmamıştır (bkz. Belge 11,
Faz 3 yol haritası — TEFAS "gelecekte kullanılacak şekilde" hazırlanır).
"""

from __future__ import annotations

from datetime import date

import httpx

from bist_shared.exceptions import ServiceUnavailableError
from bist_shared.logging import get_logger
from collectors.interfaces import FetchParams, RawDataBatch, RawDataRecord
from collectors.retry import AsyncRateLimiter, MaxRetriesExceededError, async_retry

logger = get_logger(__name__)

DEFAULT_BASE_URL = "https://www.tefas.gov.tr"
DEFAULT_FUND_INFO_ENDPOINT_PATH = "/api/DB/BindHistoryInfo"


class TefasFundAdapter:
    """TEFAS fon fiyat/bilgi verisini çeken adapter (``IDataSourceAdapter``).

    [İLERİYE DÖNÜK] Bu adaptör şu an yalnızca hazırlık amaçlıdır; herhangi
    bir scheduler job'una henüz bağlı değildir. Yapısı, ``instrument_type=
    fund`` kayıtlarının ``price_history`` tablosuna (hisse senetleriyle
    aynı şemayla, ``instrument_id`` üzerinden) yazılabilmesini sağlayacak
    şekilde diğer adaptörlerle bilinçli olarak tutarlı tutulmuştur.
    """

    def __init__(
        self,
        *,
        base_url: str = DEFAULT_BASE_URL,
        fund_info_endpoint_path: str = DEFAULT_FUND_INFO_ENDPOINT_PATH,
        http_client: httpx.AsyncClient | None = None,
        rate_limiter: AsyncRateLimiter | None = None,
        request_timeout_seconds: float = 10.0,
    ) -> None:
        self._base_url = base_url.rstrip("/")
        self._endpoint_path = fund_info_endpoint_path
        self._owns_client = http_client is None
        self._client = http_client or httpx.AsyncClient(timeout=request_timeout_seconds)
        self._rate_limiter = rate_limiter or AsyncRateLimiter(
            max_concurrent=2, min_interval_seconds=0.5
        )

    def get_source_name(self) -> str:
        return "tefas"

    async def aclose(self) -> None:
        if self._owns_client:
            await self._client.aclose()

    @async_retry(
        max_attempts=3,
        base_delay_seconds=0.5,
        retry_on=(httpx.HTTPError,),
        raise_last_error_on_exhaustion=True,
    )
    async def _fetch_raw(
        self, fund_code: str, start_date: date, end_date: date
    ) -> list[dict[str, object]]:
        url = f"{self._base_url}{self._endpoint_path}"
        form_data = {
            "fontip": "YAT",
            "fonkod": fund_code,
            "bastarih": start_date.strftime("%d.%m.%Y"),
            "bittarih": end_date.strftime("%d.%m.%Y"),
        }
        async with self._rate_limiter:
            response = await self._client.post(url, data=form_data)
        response.raise_for_status()
        body = response.json()
        if isinstance(body, dict) and "data" in body:
            return list(body["data"])
        if isinstance(body, list):
            return list(body)
        raise ValueError(f"Beklenmeyen TEFAS yanıt biçimi: {type(body)!r}")

    async def fetch(self, params: FetchParams) -> RawDataBatch:
        """Verilen fon kodu/tarih aralığı için günlük fon fiyat verisini çeker."""
        if params.symbol is None:
            raise ValueError("TefasFundAdapter için 'symbol' (fon kodu) zorunludur.")
        if params.start_date is None or params.end_date is None:
            raise ValueError("TefasFundAdapter için 'start_date' ve 'end_date' zorunludur.")

        try:
            rows = await self._fetch_raw(params.symbol, params.start_date, params.end_date)
        except (httpx.HTTPError, MaxRetriesExceededError) as exc:
            logger.error("tefas_fetch_failed", symbol=params.symbol, error=str(exc))
            raise ServiceUnavailableError(
                message="TEFAS veri servisine ulaşılamadı.",
                detail={"symbol": params.symbol, "error": str(exc)},
            ) from exc

        records = [RawDataRecord(payload={**row, "symbol": params.symbol}) for row in rows]
        return RawDataBatch(source_name=self.get_source_name(), records=records)


__all__ = ["TefasFundAdapter", "DEFAULT_BASE_URL", "DEFAULT_FUND_INFO_ENDPOINT_PATH"]
