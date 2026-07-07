# 10 — Klasör Yapısı

## 1. Kök Dizin

```
bist-ai-platform/
├── backend/
├── frontend/
├── database/
├── ai_engine/
├── collectors/
├── scheduler/
├── shared/
├── tests/
├── docs/
├── scripts/
├── docker/
├── .github/                # CI/CD workflow tanımları (Faz 2+)
├── .gitignore
├── README.md
└── docker-compose.yml
```

## 2. `backend/`

```
backend/
├── src/
│   └── backend/
│       ├── core/                    # config, DI, exception handlers, logging
│       │   ├── config.py
│       │   ├── dependencies.py
│       │   └── exceptions.py
│       ├── auth/
│       │   ├── domain/
│       │   ├── application/
│       │   ├── infrastructure/
│       │   └── api/
│       ├── stocks/
│       │   ├── domain/
│       │   ├── application/
│       │   ├── infrastructure/
│       │   └── api/
│       ├── analysis/
│       │   ├── domain/
│       │   ├── application/
│       │   ├── infrastructure/       # AI Engine client adapter burada
│       │   └── api/
│       ├── reports/
│       │   ├── domain/
│       │   ├── application/
│       │   ├── infrastructure/
│       │   └── api/
│       ├── admin/
│       │   └── api/
│       ├── middlewares/
│       └── main.py                   # FastAPI app entrypoint
├── pyproject.toml
└── alembic.ini                       # (veya database/ altında merkezi tutulabilir)
```

## 3. `frontend/`

```
frontend/
├── src/
│   ├── app/                # main.tsx, App.tsx, router, providers
│   ├── pages/
│   ├── features/
│   │   ├── auth/
│   │   ├── stocks/
│   │   ├── analysis/
│   │   └── reports/
│   ├── shared/
│   │   ├── components/
│   │   ├── hooks/
│   │   ├── lib/
│   │   └── types/
│   ├── api/
│   └── styles/
├── public/
├── index.html
├── package.json
├── tsconfig.json
├── vite.config.ts
└── tailwind.config.ts
```

## 4. `ai_engine/`

```
ai_engine/
├── src/
│   └── ai_engine/
│       ├── features/
│       │   ├── price/              # [REVİZYON — Belge 12] eski düz "features/" yerine tür bazlı
│       │   ├── fundamental/         # [REVİZYON]
│       │   └── text/                # [REVİZYON] haber/KAP/sosyal medya feature'ları
│       ├── models/
│       ├── training/
│       ├── inference/
│       ├── evaluation/
│       ├── registry/
│       └── interfaces/
├── notebooks/            # Keşifsel analiz (exploratory) - üretim koduna dahil değil
└── pyproject.toml
```

## 5. `collectors/`

```
collectors/
├── src/
│   └── collectors/
│       ├── sources/
│       │   ├── market_data/
│       │   ├── kap/
│       │   ├── fundamentals/
│       │   ├── tefas/              # [REVİZYON — Belge 12]
│       │   ├── news/               # [REVİZYON — Belge 12]
│       │   └── social_media/       # [REVİZYON — Belge 12]
│       ├── pipelines/
│       ├── validators/
│       ├── normalizers/
│       ├── repository/
│       └── jobs/
└── pyproject.toml
```

## 6. `scheduler/`

```
scheduler/
├── src/
│   └── scheduler/
│       ├── core/
│       ├── registry/
│       ├── config/
│       ├── jobs_meta/
│       └── cli/
└── pyproject.toml
```

## 7. `database/`

```
database/
├── models/                # SQLAlchemy declarative modelleri (tüm modüllerce paylaşılır)
├── migrations/
│   ├── versions/
│   └── env.py
└── seeds/                 # Geliştirme ortamı için örnek/başlangıç verisi
```

## 8. `shared/`

```
shared/
├── schemas/               # Pydantic DTO'lar (backend ↔ ai_engine ↔ collectors arası ortak sözleşmeler)
├── enums/
├── exceptions/
├── constants/
└── interfaces/            # Protocol tanımları (IAIEngineClient, IStockRepository vb.)
```

## 9. `tests/`

Not: Her modül kendi `tests/` klasörünü de barındırabilir (örn. `backend/tests/`); kök `tests/` klasörü ise **entegrasyon/uçtan-uca (e2e)** testler ve modüller-arası sözleşme (contract) testleri için ayrılmıştır.

```
tests/
├── integration/
├── e2e/
└── contract/
```

## 10. `docs/`

```
docs/
├── 01-genel-sistem-mimarisi.md
├── 02-backend-mimarisi.md
├── 03-frontend-mimarisi.md
├── 04-ai-engine-mimarisi.md
├── 05-veri-toplama-mimarisi.md
├── 06-scheduler-mimarisi.md
├── 07-authentication-mimarisi.md
├── 08-database-semasi.md
├── 09-api-yapisi.md
├── 10-klasor-yapisi.md
└── 11-yol-haritasi.md
```

## 11. `scripts/`

```
scripts/
├── setup_dev_env.sh       # Geliştirme ortamını ayağa kaldıran yardımcı script
├── run_migrations.sh
├── seed_dev_data.sh
└── lint_and_format.sh
```

## 12. `docker/`

```
docker/
├── backend/
│   └── Dockerfile
├── frontend/
│   └── Dockerfile
├── ai_engine/
│   └── Dockerfile
├── collectors/
│   └── Dockerfile
├── scheduler/
│   └── Dockerfile
└── postgres/
    └── init.sql            # (gerekirse) ilk kurulum script'i
```

## 12.1 `docker/` — Prod Sertleştirme Notu — **[REVİZYON — Denetim Belgesi 12]**

Her Dockerfile şu üretim standartlarını izler (Faz 2'den itibaren uygulanacak, şimdiden kural olarak not edilir):
- Multi-stage build (build bağımlılıkları ile çalışma zamanı imajı ayrılır, imaj boyutu küçültülür).
- Container **root olmayan** bir kullanıcıyla çalışır (`USER app`).
- `.dockerignore` ile gereksiz dosyaların (`.git`, `node_modules`, `__pycache__`) imaja dahil edilmesi engellenir.
- Her serviste bir `HEALTHCHECK` tanımlı olur (sadece postgres/redis değil, backend/scheduler/collectors için de).
- Sırlar (JWT secret, DB şifresi) imaja **gömülmez**; runtime'da ortam değişkeni/secret store üzerinden enjekte edilir.

## 13. Notlar

- Her Python modülü (`backend`, `ai_engine`, `collectors`, `scheduler`) kendi `pyproject.toml`'una sahip **bağımsız paket** olarak kurgulanır; bu, ileride her birinin ayrı bir repo'ya veya ayrı bir container'a taşınmasını kolaylaştırır.
- `shared` paketi, tüm Python modüllerinin bağımlılık listesine eklenir (dahili paket olarak, örn. `pip install -e ../shared` veya monorepo tooling — Faz 1'de basit `PYTHONPATH`/editable install yeterlidir).
- Frontend, backend'den tamamen bağımsız bir Node.js projesidir; aralarındaki tek bağlantı HTTP API sözleşmesidir.
