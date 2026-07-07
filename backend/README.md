# bist-backend

FastAPI tabanlı API. Faz 2 kapsamında yalnızca `core` alt paketi doldurulmuştur.

## İçerik (`core/`)

- `config.py` — backend'e özgü ayar yardımcıları (`docs_enabled`, `app_metadata`).
- `dependencies.py` — DI sağlayıcıları (`get_db_engine`, `get_redis_client`), test'te override edilebilir.
- `middleware.py` — `RequestContextMiddleware` (request-id + loglama), `SecurityHeadersMiddleware`.
- `exceptions.py` — `AppError` → standart JSON hata gövdesi eşlemesi.
- `health.py` — `GET /health` (liveness), `GET /health/ready` (DB+Redis readiness).
- `version.py` — `GET /api/v1/version`.
- `main.py` — `create_app()` fabrikası, `lifespan`, middleware/router kayıtları.

## Çalıştırma

```bash
uvicorn backend.main:app --reload --app-dir backend/src
```

## Test

```bash
pip install -e .[dev]
pytest ../backend/tests
```

Detay: [../docs/02-backend-mimarisi.md](../docs/02-backend-mimarisi.md)
