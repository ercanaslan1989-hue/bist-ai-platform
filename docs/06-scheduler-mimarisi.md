# 06 — Scheduler Mimarisi

## 1. Amaç

Scheduler modülü, sistemdeki zamanlanmış/periyodik işleri (veri toplama, model eğitimi, rapor üretimi, bakım işleri) tetiklemekten sorumludur. **APScheduler** kullanılır.

## 2. Tasarım İlkeleri

- Scheduler, tetiklediği job'ların iç mantığını bilmez; sadece "hangi job, ne zaman, hangi parametrelerle" çalışır bilgisine sahiptir.
- Job tanımları, ilgili modülün kendi `jobs/` klasöründe (collectors, ai_engine) yaşar; Scheduler bunları merkezi bir **job registry** üzerinden referans alır.
- Zamanlama bilgisi (cron ifadeleri) kod içine gömülmez, konfigürasyon (`scheduler/config/jobs.yaml` benzeri) üzerinden yönetilir — böylece zamanlama değişikliği kod değişikliği gerektirmez.

## 3. İç Yapı

```
scheduler/
├── core/                # APScheduler kurulumu, job store, executor ayarları
├── registry/            # Job adı → gerçek fonksiyon eşlemesi (job registry)
├── config/               # Zamanlama tanımları (cron/interval ayarları)
├── jobs_meta/            # Job'ların durum/geçmiş takibi için yardımcı modeller
└── cli/                  # Manuel job tetikleme için komut satırı arayüzü (bakım/debug amaçlı)
```

## 4. Job Store ve Persistans

- APScheduler'ın **SQLAlchemy job store**'u kullanılarak zamanlanmış işlerin tanımı PostgreSQL'de kalıcı hale getirilir (uygulama yeniden başlasa bile zamanlamalar kaybolmaz).
- Job çalıştırma geçmişi (başlangıç/bitiş zamanı, sonuç, hata mesajı) ayrı bir `job_execution_log` tablosunda tutulur (bkz. Belge 08).

## 5. Örnek Job Kategorileri

| Job Adı | Sıklık | Sorumlu Modül | Açıklama |
|---|---|---|---|
| `collect_daily_prices` | Her iş günü, kapanış sonrası | collectors | Günlük OHLCV verisi toplama |
| `collect_fundamentals` | Haftalık | collectors | Temel finansal veri güncelleme |
| `build_daily_features` | Her iş günü | ai_engine | Güncel veriden feature seti üretme |
| `retrain_models` | Haftalık/Aylık (konfigüre edilebilir) | ai_engine | Modellerin yeniden eğitimi |
| `generate_daily_report` | Her iş günü | backend/reports | Günlük özet raporların üretimi |
| `cleanup_stale_cache` | Günlük | backend | Redis'te süresi dolmuş/gereksiz anahtarların temizliği |
| `data_quality_check` | Günlük | collectors | Toplanan verinin bütünlük kontrolü |

## 6. Job Yürütme Modeli

- Her job çalıştırması, kendi transaction/hata sınırına sahiptir; bir job'ın hatası diğer job'ları etkilemez.
- Uzun süren job'lar (model eğitimi gibi) ayrı bir **worker process** üzerinde (ör. `AsyncIOExecutor` yerine `ProcessPoolExecutor` veya ayrı bir container) çalıştırılabilir; bu, API sunucusunun (backend) bloklanmasını engeller.
- Aynı job'ın çakışan (overlapping) çalışması engellenir (APScheduler'ın `max_instances=1` ayarı ve/veya Redis tabanlı distributed lock).

### 6.1 Süreç İzolasyonu ve Eşzamanlılık — **[REVİZYON — Denetim Belgesi 12]**

Denetimde şu netleştirme yapılmıştır: **Scheduler, backend API sürecinden tamamen ayrı bir process/container olarak çalışır** (`docker/scheduler/Dockerfile` ile ayrı bir imaj). Bunun gerekçesi:

- Model eğitimi gibi CPU-yoğun job'lar backend ile aynı process'te çalışsaydı, API'nin yanıt verme kapasitesini doğrudan düşürürdü.
- Ayrı process olması, scheduler'ın çökmesi/yeniden başlaması durumunda API'nin etkilenmemesini sağlar.

**Onlarca job'un güvenli eşzamanlı çalışması için** APScheduler tek bir "genel" executor havuzu yerine **iş türüne göre ayrıştırılmış executor'lar** ile konfigüre edilir:

| Executor | Tip | Kullanım |
|---|---|---|
| `io_executor` | `AsyncIOExecutor` / küçük `ThreadPoolExecutor` (örn. 10 thread) | Hafif, I/O-ağırlıklı job'lar (örn. `cleanup_stale_cache`, küçük veri güncellemeleri) |
| `collection_executor` | `ThreadPoolExecutor` (örn. 5-10 thread) | Veri toplama job'ları (ağırlıklı olarak dış API bekleme süresi, I/O-bound) |
| `training_executor` | `ProcessPoolExecutor` (CPU çekirdek sayısına göre sınırlı, örn. 2-4) | Model eğitimi gibi CPU-yoğun, uzun süren job'lar |

Bu ayrım sayesinde, örneğin 30 farklı hisse için veri toplama job'ları çalışırken aynı anda bir model eğitimi job'ı, birbirlerinin havuzunu tüketmez (resource starvation önlenir).

**Tek instance kuralı (Faz 1-2)**: Üretimde tek bir Scheduler instance'ı çalıştırılır (yatay ölçekleme henüz yok); bu, `max_instances=1` + SQLAlchemy job store ile job çakışmasını basitçe önler. İleride birden fazla Scheduler instance'ı gerekirse (yüksek erişilebilirlik için), **Redis tabanlı distributed lock zorunlu hale gelir** ve bu belge o aşamada güncellenir.

### 6.2 Job İzleme ve Takılı Kalma (Stuck Job) Tespiti — **[REVİZYON]**

Önceki sürümde eksik olan bir nokta: uzun süren veya donan (hang) job'ların tespiti tanımlanmamıştı. Eklenen kural: her job tanımına bir **beklenen maksimum süre** (`expected_max_duration`) atanır; bu süre aşıldığında `job_execution_log` kaydı `status=running` iken bir "gecikme uyarısı" (warning) üretir (Faz 2'de admin paneli/log tabanlı, Faz 11+'da bildirim entegrasyonuna bağlanabilir).

## 7. Hata Yönetimi ve Yeniden Deneme

- Her job için `retry_policy` (deneme sayısı, backoff süresi) konfigüre edilebilir.
- Kalıcı başarısızlık durumunda job durumu `failed` olarak işaretlenir ve log'a düşer; Faz 2'de admin bildirim mekanizmasına bağlanabilir.

## 8. Manuel Tetikleme ve Gözlemlenebilirlik

- Geliştirme/bakım amaçlı, CLI üzerinden herhangi bir job'ın anlık olarak manuel tetiklenmesi desteklenir (`scheduler/cli`).
- Backend'de (admin yetkisiyle sınırlı) job durumlarını görüntüleyen bir yönetim endpoint'i planlanır (Faz 2+, bkz. Belge 11 yol haritası).

## 9. Scheduler'ın Diğer Modüllerle İlişkisi

```
Scheduler ──tetikler──► Collectors.jobs.collect_daily_prices()
Scheduler ──tetikler──► AIEngine.jobs.retrain_models()
Scheduler ──tetikler──► Backend.reports.jobs.generate_daily_report()
```

Scheduler, bu fonksiyonları **job registry** üzerinden isim bazlı çağırır; doğrudan modül içeriğine bağımlı değildir. Bu, ileride Scheduler'ın ayrı bir servise (örn. Celery Beat benzeri bir yapıya) dönüştürülmesini kolaylaştırır.

## 10. Test Stratejisi

- Job registry ve zamanlama konfigürasyonunun doğru eşleştiğini doğrulayan testler.
- Her job fonksiyonu, kendi modülünün (collectors/ai_engine) test paketinde bağımsız olarak test edilir; Scheduler sadece "doğru zamanda doğru fonksiyonu çağırıyor mu" açısından test edilir.
