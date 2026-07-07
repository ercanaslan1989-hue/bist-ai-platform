# 01 — Genel Sistem Mimarisi

## 1. Amaç ve Kapsam

BIST AI Platformu, Borsa İstanbul'da işlem gören hisse senetlerine ait geçmiş verileri toplayan, bu verilerden istatistiksel ve makine öğrenmesi tabanlı analizler üreten, sonuçları web arayüzü üzerinden sunan bir **araştırma platformudur**.

**Önemli sınır:** Platform yatırım tavsiyesi vermez. Ürettiği tüm çıktılar "geçmiş veriye dayalı istatistiksel olasılık" niteliğindedir ve arayüzde bu şekilde etiketlenir.

## 2. Mimari Yaklaşım

Sistem, **Clean Architecture** ilkelerine göre katmanlandırılmış, **modüler monolit** olarak başlayıp ileride bağımsız servislere bölünebilecek şekilde tasarlanır. Faz 1'de mikroservis mimarisine geçilmez; ancak modüller arası bağımlılıklar öyle tasarlanır ki her modül (collectors, ai_engine, scheduler, backend) ileride ayrı bir process/container olarak çalışabilir.

### Temel Prensipler
- **Separation of Concerns**: Her modülün tek bir sorumluluğu vardır.
- **Dependency Inversion**: Üst katmanlar alt katmanlara değil, soyutlamalara (interface/protocol) bağımlıdır.
- **Modülerlik**: `backend`, `ai_engine`, `collectors`, `scheduler` birbirinden bağımsız Python paketleridir; aralarındaki iletişim `shared` katmanındaki ortak sözleşmeler (DTO/schema) üzerinden yapılır.
- **Testability**: Her modül, dış bağımlılıklar (DB, dış API) mock'lanarak izole test edilebilir.

## 3. Yüksek Seviye Bileşen Diyagramı (Mantıksal)

```
                    ┌─────────────────────────────┐
                    │        Frontend (SPA)        │
                    │  React 19 + TS + Vite        │
                    └───────────────┬──────────────┘
                                    │ HTTPS/JSON (REST)
                                    ▼
                    ┌─────────────────────────────┐
                    │        Backend API           │
                    │  FastAPI (Presentation Katmanı)│
                    │  ├─ Auth Modülü               │
                    │  ├─ Stocks/Analysis Modülü     │
                    │  ├─ Reports Modülü             │
                    └───────┬───────────┬───────────┘
                            │           │
              ┌─────────────┘           └─────────────┐
              ▼                                        ▼
    ┌───────────────────┐                   ┌────────────────────┐
    │   AI Engine        │                   │   PostgreSQL DB     │
    │ (Model Serving /    │◄──────────────────►│  (SQLAlchemy 2)    │
    │  Inference katmanı) │                   └────────────────────┘
    └───────────────────┘                                │
              ▲                                          │
              │ eğitim verisi / feature'lar               │
              │                                          ▼
    ┌───────────────────┐                   ┌────────────────────┐
    │   Scheduler         │───tetikler──────►│  Collectors         │
    │ (APScheduler)        │                  │ (Veri toplama)      │
    └───────────────────┘                   └─────────┬──────────┘
                                                        │
                                                        ▼
                                              ┌────────────────────┐
                                              │  Dış Veri Kaynakları│
                                              │ (BIST/KAP/Piyasa    │
                                              │  veri sağlayıcıları)│
                                              └────────────────────┘

                    ┌─────────────────────────────┐
                    │           Redis               │
                    │  Cache + Task Queue Broker    │
                    │  (backend, scheduler, ai_engine│
                    │   tarafından paylaşılır)      │
                    └─────────────────────────────┘
```

## 4. Ana Bileşenler ve Sorumlulukları

| Bileşen | Sorumluluk | Bağımsız Çalışabilirlik |
|---|---|---|
| **Frontend** | Kullanıcı arayüzü, veri görselleştirme, form/etkileşim | Evet (statik build, ayrı container) |
| **Backend (API)** | HTTP isteklerini karşılama, iş kuralı orkestrasyonu, auth, yetkilendirme | Evet |
| **AI Engine** | Model eğitimi, model saklama/versiyonlama, tahmin (inference) üretimi | Evet (ayrı worker/process olarak) |
| **Collectors** | Dış kaynaklardan veri çekme, temizleme, normalize etme, DB'ye yazma | Evet (ayrı process/cron/worker) |
| **Scheduler** | Zamanlanmış işlerin (veri toplama, model eğitimi, rapor üretimi) tetiklenmesi | Evet |
| **Database** | Kalıcı veri saklama (PostgreSQL) | N/A (altyapı) |
| **Redis** | Cache, oturum/rate-limit verisi, iş kuyruğu broker'ı | N/A (altyapı) |
| **Shared** | Ortak DTO, enum, sabitler, hata sınıfları, config şemaları | Modül değil, kütüphane |

> **[REVİZYON — Denetim Belgesi 12]** Redis'in cache, rate-limit ve APScheduler job store/lock gibi birden fazla amaçla **tek instance** üzerinde kullanılması, üretimde tek bir Redis'in aşırı yüklenmesi veya arızalanması durumunda birden fazla kritik fonksiyonu (cache + rate limiting + job kilitleme) aynı anda etkileme riski taşır (single point of failure). Bu nedenle üretim ortamında en azından **mantıksal ayrım** (farklı Redis DB index'leri: `cache`, `ratelimit`, `scheduler-lock`) zorunlu kılınır; ölçek büyüdükçe fiziksel ayrım (ayrı Redis instance'ları) veya Redis Sentinel/Cluster ile yüksek erişilebilirlik değerlendirilir.

## 5. Modüller Arası İletişim Kuralları

1. **Backend → AI Engine**: Backend, AI Engine'i doğrudan bir Python fonksiyonu gibi import ETMEZ (bağımlılık yönü tersine dönmesin diye). Bunun yerine `shared` katmanında tanımlı bir **AIEngineClient interface**'i üzerinden çağırır. Faz 1'de bu, in-process bir adapter olabilir; ileride HTTP/gRPC servisine dönüştürülebilir.
   - **[REVİZYON — Denetim Belgesi 12]** In-process adapter kullanılsa bile, XGBoost/LightGBM/Scikit-learn `predict` çağrıları **senkron ve CPU-bound**'dur. FastAPI'nin async event loop'unu bloklamamak için bu çağrılar **mutlaka** `run_in_executor` (thread/process pool) üzerinden yapılmalıdır; aksi halde tek bir yoğun tahmin isteği tüm API sunucusunun diğer isteklere yanıt vermesini durdurabilir. Bu kural Belge 04'e eklenmiştir.
2. **Scheduler → Collectors / AI Engine**: Scheduler, işleri iş adı (job name) ile tetikler; collectors/ai_engine bu job'ların gerçek implementasyonunu barındırır. Scheduler iş mantığını bilmez, sadece "ne zaman" çalıştığını bilir.
   - **[REVİZYON]** Scheduler, kaynak çakışmasını (özellikle model eğitimi gibi CPU-yoğun işler backend API ile aynı process'i paylaşırsa oluşacak performans düşüşünü) önlemek için **backend API sürecinden ayrı bir process/container olarak** çalıştırılır. Bu, Belge 06'da netleştirilmiştir.
3. **Collectors → Database**: Collectors, kendi repository katmanı üzerinden veritabanına yazar. Backend'in repository katmanıyla aynı modelleri (`database/` paketindeki SQLAlchemy modelleri) kullanır ama farklı use-case'lere sahiptir.
4. **Tüm modüller → Shared**: Ortak Pydantic şemaları, enum'lar, exception sınıfları `shared/` içinde tutulur; döngüsel bağımlılık oluşmaması için `shared` hiçbir modülü import etmez.

## 6. Veri Akışı (Uçtan Uca Örnek Senaryo)

**Senaryo: Günlük fiyat verisinin toplanması ve bir tahmin modelinin güncellenmesi**

1. Scheduler, her iş günü kapanıştan sonra `collect_daily_prices` job'unu tetikler.
2. Collectors modülü, tanımlı veri sağlayıcılardan (bkz. Belge 05) OHLCV verisini çeker, doğrular, normalize eder.
3. Doğrulanan veri, `database` katmanındaki `price_history` tablosuna yazılır.
4. Scheduler, veri yazımı tamamlandıktan sonra `retrain_models` job'unu (haftalık/aylık zamanlamayla) tetikler.
5. AI Engine, güncel veriden feature seti üretir, modelleri yeniden eğitir, model artifact'lerini versiyonlayarak saklar (bkz. Belge 04).
6. Kullanıcı frontend üzerinden bir hisse sorguladığında, Backend API ilgili endpoint üzerinden AI Engine'den güncel tahmini alır, DB'den geçmiş veriyi çeker ve birleştirilmiş sonucu frontend'e döner.
7. Frontend, sonucu grafik ve tablo şeklinde görselleştirir; her çıktının yanında "istatistiksel olasılık, yatırım tavsiyesi değildir" uyarı etiketi gösterilir.

## 7. Ortam ve Dağıtım (Yüksek Seviye)

- **Geliştirme (dev)**: Docker Compose ile tek makinede tüm servisler (backend, frontend, postgres, redis, ai_engine worker, scheduler) ayağa kalkar.
- **Test (staging)**: Aynı Compose yapısı, ayrı ortam değişkenleri ve ayrı DB ile.
- **Üretim (prod)**: İleride her modülün ayrı container/servis olarak, gerekirse orkestrasyon (Kubernetes) ile ölçeklenmesi hedeflenir. Faz 1 bunu zorunlu kılmaz ama mimari buna izin verir.

## 8. Kalite Öznitelikleri (Quality Attributes)

| Öznitelik | Yaklaşım |
|---|---|
| **Ölçeklenebilirlik** | Modüler yapı, stateless backend, Redis cache, ayrı worker süreçleri |
| **Sürdürülebilirlik** | Clean Architecture, SOLID, yüksek test kapsamı |
| **Güvenlik** | JWT tabanlı auth, RBAC, rate limiting, girdi doğrulama (bkz. Belge 07) |
| **Gözlemlenebilirlik** | Yapılandırılmış loglama, iş (job) durum takibi, hata izleme noktaları |
| **Genişletilebilirlik** | Yeni veri kaynağı, yeni model, yeni endpoint eklemek mevcut modülleri bozmadan yapılabilir |

## 9. Sonraki Belgeler

Bu belge genel çerçeveyi çizer. Backend, Frontend, AI Engine, Collectors, Scheduler ve Auth modüllerinin iç mimarisi sırasıyla Belge 02–07'de detaylandırılır.

## 10. Ölçeklenebilirlik — Denetim Sonrası Ek Notlar

Faz 1 sonrası yapılan teknik denetimde (bkz. **Belge 12 — Mimari Denetim Raporu**) aşağıdaki noktalar bu belgeye ve ilgili alt belgelere işlenmiştir:

- AI Engine çağrılarının event loop'u bloklamaması (yukarıda, madde 5.1).
- Redis'in tek nokta arızası riski ve mantıksal/fiziksel ayrım gerekliliği (yukarıda, madde 4).
- Scheduler'ın backend API'den ayrı process olarak çalışması (yukarıda, madde 5.2; ayrıntı Belge 06).
- PostgreSQL için connection pooling (PgBouncer) ve okuma replikası ihtiyacının backend yatay ölçeklendiğinde devreye alınması (bkz. Belge 12, madde 1 ve 11).

Detaylı gerekçeler ve tüm denetim bulguları için **Belge 12**'ye bakınız.
