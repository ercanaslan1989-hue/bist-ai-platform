# bist-database

SQLAlchemy 2.0 async Base, engine/session yönetimi, generic repository temel sınıfı ve Alembic migration altyapısı.

## İçerik

- `base.py` — `Base`, `UUIDPrimaryKeyMixin`, `TimestampMixin`.
- `engine.py` — async engine singleton (`get_engine`, `dispose_engine`).
- `session.py` — session factory + Unit of Work (`session_scope`, `get_db_session`).
- `repository.py` — `BaseRepository` (Domain Entity ↔ ORM ayrımını zorunlu kılan generic CRUD).
- `models/` — Faz 3'te somut domain modellerinin (`User`, `Instrument` vb.) ekleneceği paket (şu an kasıtlı olarak boş).
- `migrations/` — Alembic (async) ortam betiği + `baseline` migration'ı.

## Migration Komutları

```bash
cd database
alembic upgrade head       # migration'ları uygula
alembic revision -m "..."  # yeni migration oluştur (Faz 3+)
alembic downgrade -1       # bir önceki migration'a dön
```

## Test

Testler gerçek PostgreSQL gerektirmez; `aiosqlite` ile bellek içi bir veritabanı kullanılır (bkz. `tests/conftest.py`).

```bash
pip install -e .[dev]
pytest ../database/tests
```

Detay: [../docs/08-database-semasi.md](../docs/08-database-semasi.md)
