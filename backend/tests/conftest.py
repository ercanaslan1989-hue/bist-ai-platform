"""``backend`` testleri için ortak pytest fixture'ları.

Readiness endpoint'i (``/health/ready``) gerçek PostgreSQL/Redis'e ihtiyaç
duymadan, DI seam'leri (``get_db_engine``/``get_redis_client``) üzerinden
sahte (fake) nesnelerle test edilir. Bu, Belge 02'deki Dependency Inversion
prensibinin doğrudan bir uygulamasıdır: route kodu somut bir engine/redis
istemcisine değil, override edilebilir bir sağlayıcıya bağımlıdır.
"""

from __future__ import annotations

from collections.abc import AsyncIterator

import pytest
import pytest_asyncio
from fastapi import FastAPI
from httpx import ASGITransport, AsyncClient

from backend.main import create_app


@pytest.fixture
def app() -> FastAPI:
    """Her test için bağımsız, taze bir FastAPI uygulaması oluşturur."""
    return create_app()


@pytest_asyncio.fixture
async def client(app: FastAPI) -> AsyncIterator[AsyncClient]:
    # raise_app_exceptions=False: gerçek bir sunucuda olduğu gibi, yakalanmamış
    # istisnaların da bizim merkezi exception handler'ımız tarafından 500
    # yanıtına çevrilmesini sağlar. Varsayılan (True) davranış, test/debug
    # kolaylığı için istisnayı doğrudan teste fırlatır — bu da handler'ın
    # üretimdeki gerçek davranışını test etmemizi engeller.
    transport = ASGITransport(app=app, raise_app_exceptions=False)  # type: ignore[arg-type]
    async with AsyncClient(transport=transport, base_url="http://testserver") as ac:
        yield ac


class FakeConnection:
    """``AsyncConnection.execute`` çağrısını taklit eden sahte bağlantı."""

    async def execute(self, *args: object, **kwargs: object) -> None:
        return None


class FakeConnectContext:
    """``engine.connect()`` çağrısının döndürdüğü async context manager taklidi."""

    def __init__(self, should_fail: bool) -> None:
        self._should_fail = should_fail

    async def __aenter__(self) -> FakeConnection:
        if self._should_fail:
            raise ConnectionError("veritabanına bağlanılamadı (test)")
        return FakeConnection()

    async def __aexit__(self, *exc_info: object) -> bool:
        return False


class FakeEngine:
    """``AsyncEngine.connect()`` arayüzünü taklit eden sahte engine."""

    def __init__(self, should_fail: bool = False) -> None:
        self._should_fail = should_fail

    def connect(self) -> FakeConnectContext:
        return FakeConnectContext(self._should_fail)


class FakeRedis:
    """``Redis.ping()`` arayüzünü taklit eden sahte Redis istemcisi."""

    def __init__(self, should_fail: bool = False) -> None:
        self._should_fail = should_fail

    async def ping(self) -> bool:
        if self._should_fail:
            raise ConnectionError("redis'e bağlanılamadı (test)")
        return True


# --- Fixture'lar (test dosyaları arası import çakışmasını önlemek için
# FakeEngine/FakeRedis örnekleri doğrudan fixture olarak sunulur; pytest
# fixture'ları dosyalar arası import gerektirmeden otomatik enjekte eder). ---


@pytest.fixture
def healthy_engine() -> FakeEngine:
    return FakeEngine(should_fail=False)


@pytest.fixture
def failing_engine() -> FakeEngine:
    return FakeEngine(should_fail=True)


@pytest.fixture
def healthy_redis() -> FakeRedis:
    return FakeRedis(should_fail=False)


@pytest.fixture
def failing_redis() -> FakeRedis:
    return FakeRedis(should_fail=True)
