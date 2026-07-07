# 05 — Veri Toplama (Collectors) Mimarisi

## 1. Amaç

Collectors modülü, dış kaynaklardan (piyasa veri sağlayıcıları, KAP bildirimleri, kurumsal finansal veriler vb.) veri çeken, doğrulayan, normalize eden ve veritabanına yazan bağımsız bir modüldür.

## 2. Tasarım İlkeleri

- **Kaynak bağımsızlığı**: Her veri sağlayıcısı için ayrı bir adapter yazılır; iş mantığı (temizleme, normalize etme, DB'ye yazma) veri kaynağından bağımsızdır.
- **Idempotency (Yinelenebilirlik)**: Aynı veri toplama işlemi birden fazla kez çalıştırılsa bile veritabanında tekrar/çakışma oluşmaz (upsert mantığı).
- **Hata toleransı**: Bir kaynak geçici olarak erişilemez olduğunda sistem geri kalanını etkilemeden retry/backoff uygular ve hatayı loglar.
- **Denetlenebilirlik**: Her toplama çalışması (run) başlangıç/bitiş zamanı, işlenen kayıt sayısı, hata sayısı ile loglanır ve `collection_runs` tablosunda izlenebilir (bkz. Belge 08).

## 3. İç Katmanlar

```
collectors/
├── sources/            # Her dış kaynak için adapter (provider bazlı klasörler)
│   ├── market_data/      # Fiyat/hacim (OHLCV) verisi sağlayıcı adapter'ı
│   ├── kap/              # Kamuyu Aydınlatma Platformu bildirimleri
│   ├── fundamentals/     # Temel finansal veriler (bilanço, oran vb.)
│   ├── tefas/             # [REVİZYON] Yatırım fonu verisi (farklı enstrüman türü)
│   ├── news/              # [REVİZYON] Haber kaynakları (metin)
│   └── social_media/      # [REVİZYON] X/Telegram gibi sosyal medya kaynakları (metin)
├── pipelines/           # Kaynak → temizleme → doğrulama → yazma akışı
├── validators/          # Veri kalite kontrolleri (eksik gün, aykırı değer, tip uyuşmazlığı)
├── normalizers/         # Farklı kaynak formatlarını ortak iç veri modeline dönüştürme
├── repository/          # DB yazma katmanı (upsert, batch insert)
└── jobs/                # Scheduler'ın tetikleyeceği görev tanımları (job entrypoint'leri)
```

> **[REVİZYON — Denetim Belgesi 12]** `news/` ve `social_media/` adapter'ları, OHLCV verisinden yapısal olarak farklı olan **metin** verisi üretir; bu veri `price_history` gibi sayısal tablolara değil, Belge 08'de tanımlanan `raw_text_items` tablosuna yazılır. `tefas/` adapter'ı ise `stocks` yerine genelleştirilmiş `instruments` tablosuna (bkz. Belge 08, madde 9) `instrument_type=fund` kaydı olarak yazar. Bu üç yeni kaynak, mevcut `IDataSourceAdapter` arayüzünü aynen kullanır; pipeline/validator/normalizer katmanlarında **hiçbir değişiklik gerekmez** — sadece kaynağa özgü normalizer fonksiyonu eklenir (Open/Closed prensibi).

## 4. Veri Toplama Akışı (Pipeline)

```
[Dış Kaynak API/Dosya]
        │
        ▼
   [Source Adapter]  → ham veriyi çeker (retry/backoff ile)
        │
        ▼
   [Normalizer]       → ortak iç şemaya dönüştürür (kur, birim, tarih formatı standardizasyonu)
        │
        ▼
   [Validator]        → eksik/aykırı/tutarsız veriyi tespit eder, gerekirse reddeder/loglar
        │
        ▼
   [Repository]        → upsert ile veritabanına yazar
        │
        ▼
   [Run Log]           → toplama çalışmasının özetini kaydeder
```

## 5. Adapter Sözleşmesi (Interface)

Her kaynak adapter'ı ortak bir arayüzü implemente eder:

```python
class IDataSourceAdapter(Protocol):
    async def fetch(self, params: FetchParams) -> RawDataBatch: ...
    def get_source_name(self) -> str: ...
```

Bu sayede yeni bir veri sağlayıcısı eklemek, mevcut pipeline mantığını değiştirmeden yeni bir adapter yazmakla sınırlı kalır.

## 6. Veri Kalitesi ve Doğrulama Kuralları

- Tarih sürekliliği kontrolü (işlem günleri arasında beklenmedik boşluk var mı?).
- Fiyat/hacim için mantıksal aralık kontrolleri (negatif fiyat, sıfır hacim gibi anomaliler).
- Kaynaklar arası çapraz doğrulama (mümkünse ikinci bir kaynakla karşılaştırma) — Faz 1'de opsiyonel, ileride eklenebilir bir genişletme noktası olarak bırakılır.
- Doğrulamadan geçemeyen kayıtlar, direkt reddedilmek yerine `quarantine` (karantina) durumuna alınarak insan incelemesine/otomatik yeniden denemeye açık tutulur.

## 7. Rate Limiting ve Dış Kaynak Nezaketi

- Dış API'lerin rate limit kurallarına uyum için adapter seviyesinde istek hız sınırlama ve backoff stratejisi uygulanır.
- Toplu (bulk) veri çekimlerinde kaynak sağlayıcının önerdiği batch boyutları kullanılır.

## 8. Geçmiş (Historical) ve Artımlı (Incremental) Toplama

- **Historical/backfill**: Platform ilk kurulduğunda veya yeni bir hisse eklendiğinde geçmişe dönük toplu veri çekimi.
- **Incremental**: Günlük/periyodik olarak sadece yeni veriyi çekme (son toplanan tarihten itibaren).
- Her iki mod da aynı pipeline'ı kullanır, sadece `FetchParams` (tarih aralığı) farklılaşır.

## 9. Scheduler ile İlişki

Collectors, kendi başına zamanlama mantığı içermez; "ne zaman çalışacağı" tamamen Scheduler modülünün sorumluluğundadır (bkz. Belge 06). Collectors sadece `jobs/` altında tanımlı, Scheduler tarafından çağrılabilecek giriş noktaları (fonksiyonlar) sunar.

## 10. Hata Yönetimi ve Bildirim

- Kritik hatalar (örn. kaynağın uzun süre erişilemez olması) loglanır ve (Faz 2'de) admin bildirim mekanizmasına bağlanabilecek bir hook noktası bırakılır.
- Kısmi başarı senaryoları (bazı hisseler başarılı, bazıları başarısız) run log'unda ayrıntılı olarak (hisse bazında durum) tutulur.

## 11. Test Stratejisi

- Adapter'lar, gerçek dış servis yerine kaydedilmiş örnek yanıtlarla (fixture/cassette, örn. VCR benzeri yaklaşım) test edilir.
- Validator ve normalizer fonksiyonları saf fonksiyonlar olduğundan yüksek oranda birim testle kapsanır.
- Pipeline bütünlüğü, test veritabanına karşı integration testlerle doğrulanır.
