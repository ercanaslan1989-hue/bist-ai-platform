# 11 — Geliştirme Yol Haritası

## 1. Genel Faz Planı

| Faz | Başlık | Odak |
|---|---|---|
| **Faz 1** | Proje Mimarisi ve İskelet | Mimari dokümanlar, klasör iskeleti, Docker/DB kurulumu (bu belge seti) |
| **Faz 2** | Temel Altyapı Kodlaması | DB modelleri, migration'lar, backend core, auth modülü uçtan uca |
| **Faz 3** | Veri Toplama (Collectors) | İlk veri kaynağı adapter'ı, pipeline, historical backfill |
| **Faz 4** | Scheduler Entegrasyonu | Job registry, ilk zamanlanmış işler (veri toplama otomasyonu) |
| **Faz 5** | AI Engine — Temel Modeller | Feature engineering, baseline modeller, backtesting altyapısı |
| **Faz 6** | Backend — Analysis & Reports API | AI Engine entegrasyonu, analiz/rapor endpoint'leri |
| **Faz 7** | Frontend — Temel Ekranlar | Auth ekranları, hisse listeleme/arama, temel analiz görünümü |
| **Faz 8** | AI Engine — Gelişmiş Modeller | Optuna optimizasyonu, model versiyonlama, kalibrasyon iyileştirme |
| **Faz 9** | Frontend — Gelişmiş Görselleştirme | Grafikler, karşılaştırmalı analiz, rapor sayfaları |
| **Faz 10** | Sertleştirme (Hardening) | Güvenlik gözden geçirme, performans testleri, gözlemlenebilirlik iyileştirme |
| **Faz 11+** | Genişletme | Yeni veri kaynakları, 2FA, sosyal giriş, abonelik modeli, mobil uyum |

## 2. Modül Bağımlılık Sırası (Geliştirme Önceliği)

Geliştirme sırası, bağımlılık grafiğine göre belirlenir — bir modülün anlamlı şekilde çalışabilmesi için önce hangi modüllerin var olması gerektiği:

```
1. shared/            (ortak DTO, exception, interface tanımları — her şeyin temeli)
        │
        ▼
2. database/           (SQLAlchemy modelleri + Alembic migration altyapısı)
        │
        ▼
3. backend/core + auth  (config, DI, kimlik doğrulama — diğer tüm backend feature'larının önkoşulu)
        │
        ├──────────────┬──────────────┐
        ▼              ▼              ▼
4. collectors/     5. ai_engine/    6. backend/stocks
   (veri girişi)      (feature/model)  (referans veri erişimi)
        │              │              │
        └──────┬────────┘              │
               ▼                       │
        7. scheduler/                   │
        (collectors + ai_engine job'ları)│
               │                        │
               ▼                        ▼
        8. backend/analysis  ◄──────────┘
        (ai_engine client entegrasyonu)
               │
               ▼
        9. backend/reports
               │
               ▼
        10. frontend/  (tüm backend API'leri hazır olduğunda anlamlı şekilde geliştirilebilir;
                          ancak UI iskeleti/mock data ile paralel de başlatılabilir)
```

**Not:** Frontend'in temel iskeleti (routing, auth ekranları, tasarım sistemi) backend'in `stocks`/`analysis` API'leri tamamlanmadan da **mock data** ile paralel geliştirilebilir; bu, ekip kaynakları uygunsa geliştirme süresini kısaltır.

## 3. Faz Bazlı Ayrıntılı Kapsam

### Faz 2 — Temel Altyapı
- `shared` paketinin ilk sürümü (temel enum'lar, exception sınıfları, DTO iskeletleri).
- `database/models` içinde `users`, `refresh_tokens`, `stocks`, `sectors`, `price_history` modelleri.
- İlk Alembic migration'ı.
- `backend/core` (config, DI, logging) ve `backend/auth` modülünün uçtan uca çalışır hale gelmesi (register/login/refresh/logout).
- Docker Compose ile backend + postgres + redis'in birlikte ayağa kalkması.

### Faz 3 — Veri Toplama
- İlk piyasa veri sağlayıcısı için `IDataSourceAdapter` implementasyonu.
- Normalizer/validator katmanlarının ilk versiyonu.
- `price_history` tablosuna historical backfill.
- Collector testleri (fixture tabanlı).

### Faz 4 — Scheduler
- APScheduler kurulumu, SQLAlchemy job store entegrasyonu.
- `collect_daily_prices` job'unun zamanlanması.
- `job_execution_log` ve `collection_runs` tablolarının aktif kullanımı.

### Faz 5 — AI Engine Temelleri
- Feature engineering fonksiyonlarının ilk seti (SMA, RSI, volatilite vb.).
- Baseline model (örn. lojistik regresyon) ile uçtan uca eğitim → değerlendirme akışı.
- Time-series cross-validation altyapısı.
- Model registry'nin ilk versiyonu (dosya bazlı artifact saklama).

### Faz 6 — Analysis & Reports API
- `IAIEngineClient` interface'inin backend tarafında implementasyonu (in-process adapter).
- `/api/v1/analysis/{ticker}` endpoint'i.
- Redis cache entegrasyonu (inference sonuçları için).
- Günlük rapor üretim job'u ve `/api/v1/reports` endpoint'leri.

### Faz 7 — Frontend Temel Ekranlar
- Proje kurulumu (Vite, TS, Tailwind, shadcn/ui).
- Auth ekranları (giriş/kayıt), `ProtectedRoute`.
- Hisse arama/listeleme sayfası.
- Temel analiz görünümü (tek hisse, tek horizon).

### Faz 8 — AI Engine İleri Seviye
- Optuna ile hiperparametre optimizasyonu.
- XGBoost/LightGBM modellerinin devreye alınması.
- Kalibrasyon (Brier score) izleme ve model karşılaştırma.
- Model registry'de `staging` → `production` geçiş süreci.

### Faz 9 — Frontend İleri Seviye
- Recharts ile fiyat/olasılık görselleştirmeleri.
- Çoklu horizon karşılaştırma, sektör bazlı görünüm.
- Rapor sayfaları, geçmiş tahmin performansı görselleştirmesi.

### Faz 10 — Sertleştirme
- Güvenlik denetimi (rate limiting, RBAC, güvenlik başlıkları gözden geçirme).
- Yük testleri, sorgu performansı optimizasyonu, indeks gözden geçirme.
- Loglama/izlenebilirlik iyileştirmeleri, hata izleme entegrasyonu.
- Dokümantasyonun (bu belge seti) gerçek implementasyonla senkronize güncellenmesi.

### Faz 11+ — Genişletme (Backlog)
- Ek veri kaynakları (KAP bildirimleri, temel finansal veri genişletmesi).
- 2FA, sosyal giriş, e-posta doğrulama/şifre sıfırlama tam akışı.
- Abonelik/premium rol modelinin iş kurallarının hayata geçirilmesi.
- Mikroservis ayrıştırması (AI Engine ve Collectors'ın bağımsız servislere dönüştürülmesi) — sadece ölçek ihtiyacı doğduğunda.
- Model açıklanabilirliği (SHAP değerleri gibi) arayüzde sunulması.

## 4. Git Stratejisi

- **Branching**: `main` (üretime hazır) + `develop` (entegrasyon) + `feature/<modül>-<kısa-açıklama>` dallanma modeli.
- Her feature dalı, ilgili modülün (backend/frontend/ai_engine/collectors/scheduler) sınırları içinde kalmaya çalışır; modüller arası değişiklik gerekiyorsa PR açıklamasında bu açıkça belirtilir.
- **Commit mesajları**: Conventional Commits (`feat:`, `fix:`, `docs:`, `refactor:`, `test:`, `chore:`) formatı benimsenir.
- **PR kuralları**: En az bir onay, CI'nin (lint + test) yeşil olması zorunlu (CI Faz 2'den itibaren devreye alınır).
- **Semantic Versioning**: Backend/AI Engine gibi bağımsız paketler kendi versiyon numaralarını taşır (`MAJOR.MINOR.PATCH`).

## 4.1 Denetim Sonrası Faz Güncellemeleri — **[REVİZYON — Denetim Belgesi 12]**

Faz 1 sonrası yapılan mimari denetimde ortaya çıkan ve yol haritasına yeni eklenen/öne çekilen maddeler:

| Değişiklik | Etkilenen Faz |
|---|---|
| `instruments`/`stock_details`/`fund_details` genelleştirmesi (Belge 08) doğrudan Faz 2'nin ilk DB modelleme adımına dahil edilir (sonradan migration ile değil, baştan doğru şemayla başlanır) | Faz 2 |
| Admin rolü için 2FA, genel 2FA'dan ayrılarak öne çekilir | Faz 2/3 |
| `raw_text_items` tablosu ve `text/` feature grubu iskeleti, henüz haber/sosyal medya kaynağı entegre edilmese bile Faz 5'te (baseline modellerle birlikte) şema/arayüz seviyesinde hazırlanır | Faz 5 |
| AI Engine'e toplu (batch/vectorized) tahmin desteği eklenir (`/api/v1/analysis/batch` için) | Faz 6 |
| CI/CD pipeline'ının somut adımlarla tasarlanması (aşağıda madde 4.2) Faz 2 sonunda değil, **Faz 2'nin başında** kurulur (ilk kod satırından itibaren lint/test otomasyonu olsun diye) | Faz 2 |
| KVKK uyum gereksinimlerinin (aydınlatma metni, veri silme uç noktası) ürün/hukuk ile değerlendirilmesi | Faz 2-3 |
| PgBouncer (connection pooling) ve Redis'in cache/rate-limit/scheduler-lock için mantıksal ayrımı | Faz 6 (backend yatay ölçeklenmeye başladığında) |
| Backup/Disaster Recovery stratejisinin (otomatik PostgreSQL yedekleme, point-in-time recovery testi) tanımlanması | Faz 10 |

## 4.2 CI/CD Pipeline Tasarımı (Somutlaştırılmış) — **[REVİZYON — Denetim Belgesi 12]**

Önceki sürümde CI/CD sadece "Faz 2 sonunda GitHub Actions" olarak geçiyordu; somut bir tasarımı yoktu. Aşağıdaki pipeline, Faz 2'nin başında devreye alınır:

```
PR açıldığında:
  1. Lint          → ruff/mypy (Python), eslint/tsc (frontend)
  2. Unit Test      → pytest (backend/ai_engine/collectors/scheduler ayrı ayrı), vitest (frontend)
  3. Contract Test   → shared DTO sözleşmelerinin bozulmadığı doğrulanır
  4. Güvenlik Taraması → pip-audit / npm audit (bağımlılık zafiyeti taraması)
  5. Docker Build     → her modülün imajı build edilir (henüz push edilmez)

`develop`e merge sonrası:
  6. Integration Test → docker-compose (test profili) ile gerçek Postgres/Redis'e karşı
  7. Image Push       → container registry'ye versiyonlu push

`main`e merge sonrası (release):
  8. Staging Deploy   → otomatik
  9. Manuel Onay       → Prod Deploy
```

- Branch protection: `main` ve `develop` için PR onayı + CI yeşil olma zorunluluğu (bkz. madde 4 - Git Stratejisi).
- Migration'lar CI'da otomatik `alembic upgrade head` ile test veritabanına uygulanarak doğrulanır (kırık migration production'a gitmeden yakalanır).

## 5. Docker/DevOps Stratejisi (Özet)

- Faz 1'de: `docker-compose.yml` ile postgres + redis + (iskelet) backend/frontend container'ları.
- Faz 2+'den itibaren her modül için ayrı `Dockerfile` (bkz. Belge 10, `docker/` klasörü) aktif hale gelir.
- CI/CD (GitHub Actions), Faz 2'nin sonunda: lint, test, Docker image build adımlarıyla devreye alınır. Üretime otomatik deploy, projenin barınacağı ortam netleştiğinde (Faz 10 civarı) tasarlanır.

## 6. Başarı Kriterleri (Faz 1 için)

- [x] 11 mimari doküman tamamlandı.
- [x] Klasör iskeleti oluşturuldu (boş klasörler + README'ler, kod yok).
- [x] Docker Compose taslağı (altyapı servisleri: postgres, redis) hazırlandı.
- [ ] Ekip/geliştirici bu dokümanları inceleyip onayladıktan sonra Faz 2'ye geçilir.
