# BIST AI Platformu v2.0

Borsa İstanbul'da işlem gören hisse senetlerine ait geçmiş verileri analiz eden, istatistiksel/AI destekli bir araştırma platformu.

> **Not:** Bu platform yatırım tavsiyesi üretmez. Tüm çıktılar geçmiş veriye dayalı istatistiksel olasılıklardır.

## Durum

**Faz 1 — Proje Mimarisi ve İskelet** ve mimari denetimi tamamlandı (bkz. [docs/12-mimari-denetim-raporu.md](docs/12-mimari-denetim-raporu.md)).

**Faz 2 — Temel Altyapı Kodlaması** tamamlandı: `shared`, `database` ve `backend/core` modülleri gerçek, çalışır Python koduyla dolduruldu (placeholder/TODO/dummy kod yoktur). Bu süreçte kullanıcıyla birlikte 65/65 testin gerçek bir Windows ortamında geçtiği doğrulandı.

**Faz 3 — AI Analiz Motoru Çekirdeği** tamamlandı: `collectors` (İş Yatırım/KAP/TEFAS veri toplama) ve `ai_engine` (feature engineering, target generator, pattern discovery, walk-forward validation, AI scoring, explainability, ranking, opportunity radar, daily ranking pipeline) modülleri eklendi. `database` modülüne `instruments`/`price_history`/`raw_text_items` domain modelleri ve yeni bir Alembic migration'ı eklendi.

## Kurulum (Yerel Geliştirme)

Gereksinim: Python 3.13, Docker + Docker Compose.

```bash
# 1) Sanal ortam
python3.13 -m venv .venv
source .venv/bin/activate

# 2) Bağımlılıklar (üretim + geliştirme)
pip install -r requirements-dev.txt

# 3) Yerel paketler — SIRALAMA ÖNEMLİDİR (bist-shared, diğerlerinin bağımlılığıdır)
pip install -e ./shared
pip install -e ./database
pip install -e ./backend
pip install -e ./collectors
pip install -e ./ai_engine

# 4) Ortam değişkenleri
cp .env.example .env

# 5) Altyapı servisleri (PostgreSQL + Redis)
docker compose up -d postgres redis

# 6) Migration'ları uygula (Faz 2'de zincir "baseline" ile başlar, tablo yoktur)
cd database && alembic upgrade head && cd ..

# 7) Backend'i çalıştır
uvicorn backend.main:app --reload --app-dir backend/src
```

Backend ayakta olduğunda:
- `GET http://localhost:8000/health` → liveness
- `GET http://localhost:8000/health/ready` → DB + Redis bağlantı kontrolü
- `GET http://localhost:8000/api/v1/version` → sürüm bilgisi
- `GET http://localhost:8000/docs` → Swagger UI (yalnızca production dışı ortamlarda)

## Docker Compose ile Çalıştırma

```bash
cp .env.example .env
docker compose up -d --build
```

Bu, PostgreSQL + Redis + backend'i tek komutla ayağa kaldırır.

## Test, Lint, Format, Tip Kontrolü

```bash
pytest                    # tüm testler (shared, database, backend, collectors, ai_engine, tests/integration)
pytest --cov=ai_engine --cov=collectors --cov=bist_shared --cov=bist_database --cov=backend --cov-report=term-missing
ruff check .              # lint
black --check .           # format kontrolü
mypy .                    # statik tip kontrolü
pre-commit install        # git hook'larını etkinleştir
```

> **Sanal alan (sandbox) notu:** Bu depo, ağ erişimi olmayan bir ortamda hazırlanmıştır; bu nedenle yukarıdaki komutlar bu ortamda çalıştırılamamıştır (paketler PyPI'den indirilemedi). Kod, `python3 -m py_compile` ile sözdizimsel olarak doğrulanmış, ayrıca üçüncü parti bağımlılık gerektirmeyen modüller (``bist_shared.exceptions``, ``bist_shared.utilities``, ``bist_shared.constants``) gerçekten çalıştırılarak test edilmiştir. Ağ erişimi olan bir geliştirme ortamında/CI'da yukarıdaki komutların eksiksiz çalışması beklenir. Detay için sohbetteki "Test Sonucu" raporuna bakınız.

## Mimari Dokümantasyon

Tüm mimari kararlar ve tasarım detayları `docs/` klasöründedir:

1. [Genel Sistem Mimarisi](docs/01-genel-sistem-mimarisi.md)
2. [Backend Mimarisi](docs/02-backend-mimarisi.md)
3. [Frontend Mimarisi](docs/03-frontend-mimarisi.md)
4. [AI Engine Mimarisi](docs/04-ai-engine-mimarisi.md)
5. [Veri Toplama (Collectors) Mimarisi](docs/05-veri-toplama-mimarisi.md)
6. [Scheduler Mimarisi](docs/06-scheduler-mimarisi.md)
7. [Authentication Mimarisi](docs/07-authentication-mimarisi.md)
8. [Database Şeması](docs/08-database-semasi.md)
9. [API Yapısı](docs/09-api-yapisi.md)
10. [Klasör Yapısı](docs/10-klasor-yapisi.md)
11. [Geliştirme Yol Haritası](docs/11-yol-haritasi.md)
12. [Mimari Denetim Raporu](docs/12-mimari-denetim-raporu.md) — Faz 2 öncesi teknik denetim

## Teknoloji Yığını

**Backend:** Python 3.13, FastAPI, SQLAlchemy 2, PostgreSQL, Alembic, Redis, APScheduler, Pandas, NumPy, Scikit-learn, XGBoost, LightGBM, Optuna

**Frontend:** React 19, TypeScript, Vite, TailwindCSS, shadcn/ui, TanStack Query, React Router, Recharts

**DevOps:** Docker, Docker Compose, Git

## Klasör Yapısı (Özet)

```
backend/     → FastAPI tabanlı API (Clean Architecture)
frontend/    → React SPA
database/    → SQLAlchemy modelleri + Alembic migration'ları
ai_engine/   → Feature engineering, model eğitimi, inference
collectors/  → Dış veri kaynaklarından veri toplama
scheduler/   → Zamanlanmış işler (APScheduler)
shared/      → Ortak DTO, enum, exception, interface tanımları
tests/       → Entegrasyon / e2e / contract testleri
docs/        → Mimari dokümantasyon (bu belge seti)
scripts/     → Geliştirme yardımcı script'leri
docker/      → Dockerfile'lar
```

Detaylı açıklama için bkz. [docs/10-klasor-yapisi.md](docs/10-klasor-yapisi.md).

## Kurallar

- Clean Architecture ve SOLID prensiplerine uyulur.
- Kod ve dosya isimleri İngilizce, kullanıcı arayüzü Türkçe'dir.
- Her modül bağımsız geliştirilebilir ve test edilebilir olmalıdır.
- Yol haritası için bkz. [docs/11-yol-haritasi.md](docs/11-yol-haritasi.md).
