"""KAP (Kamuyu Aydınlatma Platformu) bildirimleri veri adaptörü.

Bkz. Belge 05, madde 3 ve Belge 04, madde 13 (metin/alternatif veri
genişletilebilirliği). KAP'ın herkese açık bildirim listesi
``www.kap.org.tr`` üzerinden sunulur; tam uç nokta şeması burada da
(İş Yatırım adaptöründe olduğu gibi) yapılandırılabilir tutulmuştur.
"""

from __future__ import annotations

from datetime import date

import httpx

from bist_shared.exceptions import ServiceUnavailableError
from bist_shared.logging import get_logger
from collectors.interfaces import FetchParams, RawDataBatch, RawDataRecord
from collectors.retry import AsyncRateLimiter, MaxRetriesExceededError, async_retry

logger = get_logger(__name__)

DEFAULT_BASE_URL = "https://www.kap.org.tr"
DEFAULT_ANNOUNCEMENTS_ENDPOINT_PATH = "/tr/api/memberDisclosureQuery"


class KapAnnouncementsAdapter:
    """KAP bildirimlerini çeken adapter (``IDataSourceAdapter``)."""

    def __init__(
        self,
        *,
        base_url: str = DEFAULT_BASE_URL,
        announcements_endpoint_path: str = DEFAULT_ANNOUNCEMENTS_ENDPOINT_PATH,
        http_client: httpx.AsyncClient | None = None,
        rate_limiter: AsyncRateLimiter | None = None,
        request_timeout_seconds: float = 10.0,
    ) -> None:
        self._base_url = base_url.rstrip("/")
        self._endpoint_path = announcements_endpoint_path
        self._owns_client = http_client is None
        self._client = http_client or httpx.AsyncClient(timeout=request_timeout_seconds)
        self._rate_limiter = rate_limiter or AsyncRateLimiter(
            max_concurrent=2, min_interval_seconds=0.5
        )

    def get_source_name(self) -> str:
        return "kap"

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
        self, symbol: str | None, start_date: date, end_date: date
    ) -> list[dict[str, object]]:
        url = f"{self._base_url}{self._endpoint_path}"
        payload: dict[str, object] = {
            "fromDate": start_date.isoformat(),
            "toDate": end_date.isoformat(),
        }
        if symbol is not None:
            payload["mkkMemberOidList"] = [symbol]

        async with self._rate_limiter:
            response = await self._client.post(url, json=payload)
        response.raise_for_status()
        body = response.json()
        if isinstance(body, list):
            return list(body)
        if isinstance(body, dict) and "disclosures" in body:
            return list(body["disclosures"])
        raise ValueError(f"Beklenmeyen KAP yanıt biçimi: {type(body)!r}")

    async def fetch(self, params: FetchParams) -> RawDataBatch:
        """Verilen tarih aralığı (ve isteğe bağlı sembol) için KAP bildirimlerini çeker."""
        if params.start_date is None or params.end_date is None:
            raise ValueError("KapAnnouncementsAdapter için 'start_date' ve 'end_date' zorunludur.")

        try:
            rows = await self._fetch_raw(params.symbol, params.start_date, params.end_date)
        except (httpx.HTTPError, MaxRetriesExceededError) as exc:
            logger.error("kap_fetch_failed", symbol=params.symbol, error=str(exc))
            raise ServiceUnavailableError(
                message="KAP bildirim servisine ulaşılamadı.",
                detail={"symbol": params.symbol, "error": str(exc)},
            ) from exc

        records = [RawDataRecord(payload=row) for row in rows]
        return RawDataBatch(source_name=self.get_source_name(), records=records)


__all__ = ["KapAnnouncementsAdapter", "DEFAULT_BASE_URL", "DEFAULT_ANNOUNCEMENTS_ENDPOINT_PATH"]
