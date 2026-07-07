# bist-collectors

Dış veri kaynaklarından (İş Yatırım, KAP, TEFAS) veri toplama, doğrulama ve kalıcılaştırma modülü.

## İçerik

- `interfaces.py` — `IDataSourceAdapter` sözleşmesi, `FetchParams`, `RawDataBatch`.
- `retry.py` — `async_retry` (exponential backoff), `AsyncRateLimiter`.
- `cache.py` — Redis tabanlı `CollectorCache` (aynı sorgunun tekrar tekrar çekilmesini önler).
- `sources/market_data/is_yatirim.py` — İş Yatırım OHLCV adaptörü.
- `sources/kap/kap_adapter.py` — KAP bildirimleri adaptörü.
- `sources/tefas/tefas_adapter.py` — TEFAS fon verisi adaptörü (ileriye dönük).
- `normalizers/` — ham veriyi ortak şemaya dönüştüren fonksiyonlar.
- `validators/` — veri kalitesi kontrolleri (fiyat tutarlılığı, tarih sürekliliği, tekrar kaydı).
- `repository/` — PostgreSQL upsert (idempotent) yazım katmanı.
- `pipelines/` — adapter → normalize → validate → repository orkestrasyonu.
- `jobs/` — Scheduler'ın (ileriki faz) tetikleyeceği job giriş noktaları.

## Not (Dış API Uç Noktaları)

İş Yatırım/KAP/TEFAS'ın resmi, kararlı bir genel API sözleşmesi yayınlanmadığından,
adaptörlerdeki `base_url`/endpoint yolları **yapılandırılabilir** tutulmuştur;
üretime almadan önce sağlayıcının o anki şemasına göre doğrulanmalıdır (bkz.
ilgili adaptör dosyalarındaki docstring'ler).

## Test

```bash
pip install -e .[dev]
pytest ../collectors/tests
```

Testler `httpx.MockTransport` ve sahte (fake) Redis/repository nesneleri
kullanır; gerçek ağ veya veritabanı bağlantısı gerektirmez.

Detay: [../docs/05-veri-toplama-mimarisi.md](../docs/05-veri-toplama-mimarisi.md)
