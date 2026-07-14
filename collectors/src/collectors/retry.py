"""Yeniden deneme (retry/backoff) ve hız sınırlama (rate limiting) yardımcıları.

Bkz. Belge 05, madde 7 (Rate Limiting ve Dış Kaynak Nezaketi).
"""

from __future__ import annotations

import asyncio
import random
from collections.abc import Awaitable, Callable
from functools import wraps
from typing import ParamSpec, TypeVar

from bist_shared.logging import get_logger

logger = get_logger(__name__)

P = ParamSpec("P")
T = TypeVar("T")


class MaxRetriesExceededError(Exception):
    """Tüm yeniden deneme haklarının tükendiğini belirtir."""

    def __init__(self, attempts: int, last_error: Exception) -> None:
        self.attempts = attempts
        self.last_error = last_error
        super().__init__(f"{attempts} denemenin tamamı başarısız oldu: {last_error!r}")


def async_retry(
    *,
    max_attempts: int = 3,
    base_delay_seconds: float = 0.5,
    max_delay_seconds: float = 8.0,
    retry_on: tuple[type[Exception], ...] = (Exception,),
    raise_last_error_on_exhaustion: bool = False,
) -> Callable[[Callable[P, Awaitable[T]]], Callable[P, Awaitable[T]]]:
    """Üstel geri çekilme (exponential backoff) ile async yeniden deneme dekoratörü.

    Her başarısız denemede bekleme süresi ikiye katlanır ve küçük bir
    rastgelelik (jitter) eklenir (thundering-herd etkisini azaltmak için).

    Args:
        max_attempts: Toplam deneme sayısı (ilk deneme dahil).
        base_delay_seconds: İlk yeniden deneme öncesi bekleme süresi.
        max_delay_seconds: Bekleme süresinin üst sınırı.
        retry_on: Yeniden denemeyi tetikleyecek istisna türleri.
        raise_last_error_on_exhaustion: Son deneme de başarısız olursa
            ``MaxRetriesExceededError`` yerine son istisnayı yeniden yükseltir.
    """

    def decorator(func: Callable[P, Awaitable[T]]) -> Callable[P, Awaitable[T]]:
        @wraps(func)
        async def wrapper(*args: P.args, **kwargs: P.kwargs) -> T:
            last_error: Exception | None = None
            for attempt in range(1, max_attempts + 1):
                try:
                    return await func(*args, **kwargs)
                except retry_on as exc:
                    last_error = exc
                    if attempt == max_attempts:
                        break
                    delay = min(base_delay_seconds * (2 ** (attempt - 1)), max_delay_seconds)
                    delay += random.uniform(0, delay * 0.1)
                    logger.warning(
                        "retry_attempt_failed",
                        function=func.__name__,
                        attempt=attempt,
                        max_attempts=max_attempts,
                        delay_seconds=round(delay, 2),
                        error=str(exc),
                    )
                    await asyncio.sleep(delay)
            assert last_error is not None  # pragma: no cover - mantıksal garanti
            if raise_last_error_on_exhaustion:
                raise last_error
            raise MaxRetriesExceededError(max_attempts, last_error)

        return wrapper

    return decorator


class AsyncRateLimiter:
    """Basit, sabit aralıklı (fixed-interval) async hız sınırlayıcı.

    Aynı anda en fazla ``max_concurrent`` çağrının yürütülmesine ve ardışık
    çağrılar arasında en az ``min_interval_seconds`` süre geçmesine izin
    verir. Dış API'lerin rate limit kurallarına nezaket göstermek için
    kullanılır (bkz. Belge 05, madde 7).
    """

    def __init__(self, *, max_concurrent: int = 5, min_interval_seconds: float = 0.2) -> None:
        if max_concurrent < 1:
            raise ValueError("max_concurrent en az 1 olmalıdır.")
        if min_interval_seconds < 0:
            raise ValueError("min_interval_seconds negatif olamaz.")
        self._semaphore = asyncio.Semaphore(max_concurrent)
        self._min_interval = min_interval_seconds
        self._lock = asyncio.Lock()
        self._last_call_at: float | None = None

    async def acquire(self) -> None:
        """Sıradaki çağrı için izin bekler (eşzamanlılık + aralık kısıtı)."""
        await self._semaphore.acquire()
        async with self._lock:
            loop = asyncio.get_event_loop()
            now = loop.time()
            if self._last_call_at is not None:
                elapsed = now - self._last_call_at
                remaining = self._min_interval - elapsed
                if remaining > 0:
                    await asyncio.sleep(remaining)
            self._last_call_at = loop.time()

    def release(self) -> None:
        """Eşzamanlılık iznini serbest bırakır."""
        self._semaphore.release()

    async def __aenter__(self) -> AsyncRateLimiter:
        await self.acquire()
        return self

    async def __aexit__(self, *exc_info: object) -> None:
        self.release()


__all__ = ["async_retry", "MaxRetriesExceededError", "AsyncRateLimiter"]
