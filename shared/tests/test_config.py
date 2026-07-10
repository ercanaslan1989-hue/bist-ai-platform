from typing import Any

import pytest

from bist_shared.config import Settings, get_settings
from bist_shared.constants import Environment


def make_settings(**overrides: Any) -> Settings:
    """Testlerde gerçek ``.env`` dosyası okunmasını engelleyen yardımcı fabrika.

    ``_env_file=None``, pydantic-settings'in dinamik (mypy stub'larında tam
    ifade edilmeyen) bir init kwarg'ıdır; bu nedenle tip yoksayma tek bir
    merkezi noktada tutulur (bkz. Belge 12 — tekrarlı ``# type: ignore``
    yerine tek noktadan yönetim tercih edilmiştir).
    """
    return Settings(_env_file=None, **overrides)  # type: ignore[call-arg]


def test_default_settings_database_url() -> None:
    settings = make_settings()
    assert settings.database_url == (
        "postgresql+asyncpg://bist_ai:changeme@localhost:5432/bist_ai_db"
    )


def test_redis_url_with_custom_values() -> None:
    settings = make_settings(redis_host="cache", redis_port=6380, redis_db=2)
    assert settings.redis_url == "redis://cache:6380/2"


def test_cors_origins_parsed_from_comma_separated_string() -> None:
    settings = make_settings(cors_allowed_origins="http://a.com, http://b.com")
    assert settings.cors_allowed_origins_list == ["http://a.com", "http://b.com"]


def test_cors_origins_default() -> None:
    settings = make_settings()
    assert settings.cors_allowed_origins_list == ["http://localhost:5173"]


def test_cors_origins_list_with_single_value() -> None:
    settings = make_settings(cors_allowed_origins="http://localhost:5173")
    assert settings.cors_allowed_origins_list == ["http://localhost:5173"]


def test_cors_origins_from_real_environment_variable(monkeypatch: pytest.MonkeyPatch) -> None:
    """[REGRESYON] Bu test, gerçek bir ortam değişkeni kaynağını (os.environ)
    simüle eder — önceki sürümde `cors_allowed_origins` `list[str]` tipinde
    tanımlıydı ve pydantic-settings, .env/ortam değişkeninden okunan
    karmaşık (list/dict) tipli alanları önce JSON olarak ayrıştırmaya
    çalıştığından, düz virgüllü metin ("http://a.com,http://b.com") JSON
    olmadığı için `SettingsError` fırlatıyordu. Bu hata yalnızca gerçek
    ortam değişkeni/.env kaynağından okumada tetiklenir; doğrudan Python
    kwarg'ı ile oluşturmada (diğer testlerdeki gibi) tetiklenmediğinden ilk
    test setinde gözden kaçmıştı. Alan artık `str` olduğundan bu senaryo
    yapısal olarak imkansızdır; bu test bunu kalıcı olarak doğrular.
    """
    monkeypatch.setenv("CORS_ALLOWED_ORIGINS", "http://a.com,http://b.com")
    settings = make_settings()
    assert settings.cors_allowed_origins_list == ["http://a.com", "http://b.com"]


def test_log_level_is_normalized_to_uppercase() -> None:
    settings = make_settings(log_level="debug")
    assert settings.log_level == "DEBUG"


def test_invalid_log_level_raises() -> None:
    with pytest.raises(ValueError):
        make_settings(log_level="NOT_A_LEVEL")


def test_production_requires_strong_jwt_secret() -> None:
    with pytest.raises(ValueError):
        make_settings(
            app_env=Environment.PRODUCTION,
            jwt_secret_key="change-this-in-production",
            postgres_password="a-real-strong-password",
        )


def test_production_requires_strong_db_password() -> None:
    with pytest.raises(ValueError):
        make_settings(
            app_env=Environment.PRODUCTION,
            jwt_secret_key="a-real-strong-secret",
            postgres_password="changeme",
        )


def test_production_accepts_strong_secrets() -> None:
    settings = make_settings(
        app_env=Environment.PRODUCTION,
        jwt_secret_key="a-real-strong-secret",
        postgres_password="a-real-strong-password",
    )
    assert settings.app_env == Environment.PRODUCTION


def test_development_allows_default_secrets() -> None:
    settings = make_settings(app_env=Environment.DEVELOPMENT)
    assert settings.jwt_secret_key == "change-this-in-production"


def test_get_settings_is_cached() -> None:
    assert get_settings() is get_settings()
