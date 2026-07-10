"""Ortam değişkenlerinden okunan, doğrulanmış merkezi uygulama ayarları.

``pydantic-settings`` kullanılır; tüm modüller (backend, database, ai_engine,
collectors, scheduler) ayarlara buradan erişir. Bkz. Belge 02, madde 10.
"""

from __future__ import annotations

from functools import lru_cache

from pydantic import field_validator, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

from bist_shared.constants import Environment


class Settings(BaseSettings):
    """Uygulamanın tüm ortam değişkeni tabanlı ayarları.

    Ortam değişkeni adları (case-insensitive): ``APP_ENV``, ``POSTGRES_USER``
    gibi büyük harfli karşılıklarıdır; ``.env`` dosyasından da okunabilir.
    """

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        case_sensitive=False,
        extra="ignore",
    )

    # --- Genel ---
    app_env: Environment = Environment.DEVELOPMENT
    app_name: str = "BIST AI Platformu"
    log_level: str = "INFO"
    log_json: bool = True

    # --- PostgreSQL ---
    postgres_user: str = "bist_ai"
    postgres_password: str = "changeme"
    postgres_db: str = "bist_ai_db"
    postgres_host: str = "localhost"
    postgres_port: int = 5432

    # --- Redis ---
    redis_host: str = "localhost"
    redis_port: int = 6379
    redis_db: int = 0

    # --- JWT (Auth modülü sonraki fazda devreye girecek) ---
    jwt_secret_key: str = "change-this-in-production"
    jwt_algorithm: str = "HS256"
    jwt_access_token_expire_minutes: int = 15
    jwt_refresh_token_expire_days: int = 7

    # --- CORS ---
    # [DÜZELTME] Bu alan bilinçli olarak `str` tutulur, `list[str]` DEĞİL.
    # Neden: pydantic-settings, .env/ortam değişkeninden `list[str]` tipinde bir
    # alan okurken değeri önce JSON olarak ayrıştırmaya çalışır; düz virgüllü
    # metin ("http://a.com,http://b.com") JSON olmadığından bu, alan tipi
    # `list[str]` iken `SettingsError` fırlatır (yalnızca gerçek .env/ortam
    # değişkeni kaynağından okunurken tetiklenir; doğrudan Python kwarg'ı ile
    # oluşturmada tetiklenmez — bu yüzden ilk testlerde fark edilmemişti).
    # Çözüm: alanı `str` tutup ayrıştırmayı `cors_allowed_origins_list`
    # özelliğinde (property) kendimiz yapıyoruz.
    cors_allowed_origins: str = "http://localhost:5173"

    @property
    def cors_allowed_origins_list(self) -> list[str]:
        """Virgülle ayrılmış CORS origin listesini döner."""
        return [origin.strip() for origin in self.cors_allowed_origins.split(",") if origin.strip()]

    @field_validator("log_level")
    @classmethod
    def _validate_log_level(cls, value: str) -> str:
        allowed = {"DEBUG", "INFO", "WARNING", "ERROR", "CRITICAL"}
        normalized = value.upper()
        if normalized not in allowed:
            raise ValueError(
                f"log_level {value!r} desteklenmiyor. İzin verilenler: {sorted(allowed)}"
            )
        return normalized

    @model_validator(mode="after")
    def _validate_production_secrets(self) -> "Settings":
        """[REVİZYON — Denetim Belgesi 12] Üretimde zayıf/varsayılan sırlara izin verilmez."""
        if self.app_env == Environment.PRODUCTION:
            if self.jwt_secret_key in {"change-this-in-production", ""}:
                raise ValueError(
                    "Üretim ortamında JWT_SECRET_KEY varsayılan/boş değerde bırakılamaz."
                )
            if self.postgres_password in {"changeme", ""}:
                raise ValueError(
                    "Üretim ortamında POSTGRES_PASSWORD varsayılan/boş değerde bırakılamaz."
                )
        return self

    @property
    def database_url(self) -> str:
        """asyncpg sürücüsü ile SQLAlchemy 2.0 async engine bağlantı adresi."""
        return (
            f"postgresql+asyncpg://{self.postgres_user}:{self.postgres_password}"
            f"@{self.postgres_host}:{self.postgres_port}/{self.postgres_db}"
        )

    @property
    def redis_url(self) -> str:
        return f"redis://{self.redis_host}:{self.redis_port}/{self.redis_db}"


@lru_cache
def get_settings() -> Settings:
    """Süreç ömrü boyunca tek bir ``Settings`` örneği döner (cache'lenir)."""
    return Settings()


__all__ = ["Settings", "get_settings"]
