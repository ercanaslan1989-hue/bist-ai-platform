"""FastAPI uygulama giriş noktası.

``create_app()`` fabrika fonksiyonu; middleware, exception handler ve
router kayıtlarını merkezi olarak yapar (bkz. Belge 02, madde 2 ve Belge 01,
madde 5.2 — startup adımı, DB/Redis kaynaklarının ``lifespan`` içinde
başlatılıp kapatılmasını sağlar).
"""

from __future__ import annotations

from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi_standalone_docs import StandaloneDocs

from backend.core.config import app_metadata, docs_enabled
from backend.core.dependencies import close_redis_client, dispose_db_engine
from backend.core.exceptions import register_exception_handlers
from backend.core.health import router as health_router
from backend.core.middleware import RequestContextMiddleware, SecurityHeadersMiddleware
from backend.core.version import router as version_router
from bist_shared.config import get_settings
from bist_shared.constants import API_V1_PREFIX, APP_VERSION
from bist_shared.logging import configure_logging, get_logger

logger = get_logger(__name__)


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncIterator[None]:
    """Uygulama başlangıç/kapanış yaşam döngüsü.

    Başlangıçta: loglama yapılandırılır.
    Kapanışta: DB engine ve Redis bağlantısı düzgün biçimde serbest bırakılır.
    """
    settings = get_settings()
    configure_logging(log_level=settings.log_level, json_logs=settings.log_json)
    logger.info(
        "application_startup",
        environment=settings.app_env.value,
        version=APP_VERSION,
    )

    yield

    logger.info("application_shutdown")
    await close_redis_client()
    await dispose_db_engine()


def create_app() -> FastAPI:
    """Yapılandırılmış bir FastAPI uygulama örneği oluşturur ve döner."""
    settings = get_settings()
    metadata = app_metadata(settings)

    app = FastAPI(
        title=metadata["title"],
        description=metadata["description"],
        version=APP_VERSION,
        lifespan=lifespan,
        docs_url="/docs" if docs_enabled(settings) else None,
        redoc_url="/redoc" if docs_enabled(settings) else None,
        openapi_url=f"{API_V1_PREFIX}/openapi.json" if docs_enabled(settings) else None,
    )

    # Middleware sırası önemlidir: en dışta güvenlik başlıkları, sonra
    # istek bağlamı/loglama, en içte CORS.
    app.add_middleware(SecurityHeadersMiddleware)
    app.add_middleware(RequestContextMiddleware)
    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_allowed_origins_list,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    register_exception_handlers(app)

    app.include_router(health_router)
    app.include_router(version_router, prefix=API_V1_PREFIX)

    # [REVİZYON] Swagger UI / ReDoc varlıkları (JS/CSS) varsayılan olarak
    # cdn.jsdelivr.net üzerinden çekilir. Kurumsal ağlarda/güvenlik
    # yazılımlarında bu CDN engellenebildiğinden (belirtiler: /docs sayfası
    # sekme başlığı doğru görünür ama gövde tamamen boş kalır), varlıklar
    # dış CDN'e bağımlı olmadan, bu uygulamanın kendisinden sunulur.
    if docs_enabled(settings):
        StandaloneDocs(app=app)

    return app


app = create_app()

__all__ = ["create_app", "app"]
