# bist-shared

BIST AI Platformu'nun tüm Python modülleri (backend, database, ai_engine, collectors, scheduler) arasında paylaşılan ortak katman.

## İçerik

- `exceptions.py` — `AppError` ve alt sınıfları (Belge 09 standart hata kodlarıyla birebir eşleşir).
- `config.py` — `pydantic-settings` tabanlı, ortam değişkeninden okunan `Settings`.
- `constants.py` — `APP_VERSION`, `Role`, `SubscriptionTier`, sayfalama sabitleri vb.
- `logging.py` — `structlog` tabanlı yapılandırılmış loglama kurulumu.
- `utilities.py` — `utcnow`, `mask_email`, `compute_pagination`, `generate_request_id`.

## Test

```bash
pip install -e .[dev]
pytest ../shared/tests
```

Detay: [../docs/02-backend-mimarisi.md](../docs/02-backend-mimarisi.md), [../docs/01-genel-sistem-mimarisi.md](../docs/01-genel-sistem-mimarisi.md)
