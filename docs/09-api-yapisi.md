# 09 — API Yapısı (Taslak)

## 1. Genel Kurallar

- Tüm endpoint'ler `/api/v1/` öneki altında.
- REST tabanlı, JSON gövde.
- Kimlik doğrulama gereken tüm endpoint'ler `Authorization: Bearer <access_token>` header'ı bekler.
- Standart hata gövdesi:
```json
{
  "error_code": "STOCK_NOT_FOUND",
  "message": "Belirtilen hisse senedi bulunamadı.",
  "detail": null
}
```
- Sayfalama (pagination) yapan tüm listeleme endpoint'leri `page`, `page_size` query parametrelerini ve response'da `total_count`, `total_pages` alanlarını destekler.
- Tüm tarihler ISO 8601 formatında (`YYYY-MM-DD` veya tam timestamp).
- **[REVİZYON — Denetim Belgesi 12]** Standart sıralama/filtreleme sözleşmesi: tüm listeleme endpoint'leri `sort` (örn. `sort=-created_at`, `-` azalan sırayı belirtir) ve alan bazlı filtre query parametrelerini (`sector=teknoloji`, `min_market_cap=...`) destekler. Bu sözleşme her yeni endpoint'te tekrar tasarlanmaz, buradaki standart uygulanır.
- **[REVİZYON]** Durum değiştiren (mutation) endpoint'ler (`POST`/`PATCH`/`DELETE`) `Idempotency-Key` header'ını destekler; aynı anahtarla yapılan tekrar istekler yan etkiyi tekrarlamaz (özellikle mobil istemcilerde ağ kesintisi sonrası güvenli yeniden deneme için önemlidir).

## 2. Auth Endpoint'leri

| Method | Path | Açıklama |
|---|---|---|
| POST | `/api/v1/auth/register` | Yeni kullanıcı kaydı |
| POST | `/api/v1/auth/login` | Giriş, access + refresh token üretimi |
| POST | `/api/v1/auth/refresh` | Access token yenileme (rotasyonlu — bkz. Belge 07, madde 5.1) |
| POST | `/api/v1/auth/logout` | Refresh token iptali |
| GET | `/api/v1/auth/me` | Giriş yapmış kullanıcının bilgisi |

> **[REVİZYON — Denetim Belgesi 12]** `login` ve `refresh` istekleri, gövdede/header'da `client_type: web | mobile` alanı taşır (bkz. Belge 07, madde 9.1). `client_type=web` için refresh token httpOnly cookie'de, `client_type=mobile` için response body'de döner. Bu, native mobil istemcilerin (cookie jar kullanmayan) aynı API'yi güvenli biçimde tüketebilmesini sağlar.

## 3. Stocks Endpoint'leri

| Method | Path | Açıklama |
|---|---|---|
| GET | `/api/v1/stocks` | Hisse listesi (filtre: sektör, arama metni) |
| GET | `/api/v1/stocks/{ticker}` | Tek hisse detayı |
| GET | `/api/v1/stocks/{ticker}/prices` | Geçmiş fiyat verisi (query: `start_date`, `end_date`) |
| GET | `/api/v1/stocks/{ticker}/fundamentals` | Temel finansal veriler |
| GET | `/api/v1/sectors` | Sektör listesi |

> **[REVİZYON — Denetim Belgesi 12]** `GET /api/v1/stocks/{ticker}/prices` için, uzun tarih aralıklarında (örn. 5 yıllık günlük veri) yanıt boyutunu ve mobil bant genişliği tüketimini sınırlamak amacıyla opsiyonel bir `resolution` query parametresi eklenmiştir: `resolution=daily|weekly|monthly` — sunucu tarafında agregasyon yapılır (ham veri her seferinde istemciye gönderilip orada aggregate edilmez). Bu, Belge 03'te frontend'in yalnızca client-side downsampling yapması varsayımını da düzeltir; büyük veri setlerinde agregasyon sunucu tarafında da desteklenmelidir.
>
> Ayrıca, ileride TEFAS fonları eklendiğinde `stocks` endpoint'leri değişmeden kalacak, yeni bir `/api/v1/instruments?type=fund` endpoint'i eklenecektir (bkz. Belge 08, madde 3.3 revizyonu).

## 4. Analysis Endpoint'leri

| Method | Path | Açıklama |
|---|---|---|
| GET | `/api/v1/analysis/{ticker}` | Bir hisse için güncel istatistiksel/AI analiz özeti |
| GET | `/api/v1/analysis/{ticker}/history` | Geçmişte üretilmiş tahminlerin doğruluk/performans geçmişi |
| GET | `/api/v1/analysis/{ticker}/indicators` | Teknik gösterge değerleri (RSI, MACD vb.) |
| POST | `/api/v1/analysis/batch` | **[REVİZYON — Denetim Belgesi 12]** Birden fazla ticker için tek istekte analiz özeti (gövdede ticker listesi) |

> **[REVİZYON]** `batch` endpoint'i, frontend/mobil istemcinin bir portföy/izleme listesi için N ayrı HTTP isteği yapmak zorunda kalmasını (N+1 istek sorunu) önlemek amacıyla eklenmiştir. Backend tarafında bu, AI Engine'e tek tek değil toplu (vectorized) çağrı yaparak da performans kazancı sağlar (bkz. Belge 04/11 — AI Engine'in toplu tahmin desteği ileriye dönük geliştirme maddesi olarak yol haritasına eklenmiştir).

**Örnek response — `/api/v1/analysis/{ticker}`:**
```json
{
  "ticker": "THYAO",
  "as_of_date": "2026-07-03",
  "model_version": "xgb_v12",
  "predictions": [
    {
      "horizon_days": 10,
      "direction": "up",
      "probability": 0.63,
      "confidence_interval": [0.55, 0.71]
    }
  ],
  "disclaimer": "Bu içerik istatistiksel analiz sonucudur, yatırım tavsiyesi değildir."
}
```

## 5. Reports Endpoint'leri

| Method | Path | Açıklama |
|---|---|---|
| GET | `/api/v1/reports/daily` | Günlük genel piyasa özeti raporu |
| GET | `/api/v1/reports/{report_id}` | Belirli bir raporun detayı |
| GET | `/api/v1/reports` | Rapor listesi (filtre: tip, tarih aralığı) |

## 6. Admin Endpoint'leri (Rol: admin)

| Method | Path | Açıklama |
|---|---|---|
| GET | `/api/v1/admin/users` | Kullanıcı listesi |
| PATCH | `/api/v1/admin/users/{id}` | Kullanıcı rolü/durumu güncelleme |
| GET | `/api/v1/admin/jobs` | Zamanlanmış işlerin durumu |
| POST | `/api/v1/admin/jobs/{job_name}/trigger` | Manuel job tetikleme |
| GET | `/api/v1/admin/collection-runs` | Veri toplama çalışmalarının geçmişi |
| GET | `/api/v1/admin/models` | Model registry listesi ve durumları |

## 7. Versiyonlama ve Geriye Dönük Uyumluluk (Deprecation Policy)

- Breaking değişiklik gerektiren güncellemeler yeni bir `/api/v2/` altında sunulur.
- Eski versiyon en az bir "geçiş dönemi" (örn. 6 ay, ürün olgunlaştıkça netleşecek) boyunca desteklenmeye devam eder; response header'ında `Deprecation` ve `Sunset` başlıkları ile kullanıcı bilgilendirilir.
- Breaking olmayan eklemeler (yeni opsiyonel alan, yeni endpoint) aynı versiyon içinde yapılabilir.

## 8. OpenAPI / Dokümantasyon

- FastAPI'nin otomatik ürettiği OpenAPI şeması `/api/v1/openapi.json` üzerinden, interaktif dokümantasyon `/docs` (Swagger UI) ve `/redoc` üzerinden sunulur.
- Tüm request/response modelleri Pydantic ile tanımlanır; bu modeller aynı zamanda dokümantasyonun kaynağıdır (tek doğruluk kaynağı — single source of truth).

## 9. Hata Kodları (Örnek Sözlük)

| error_code | HTTP Status | Açıklama |
|---|---|---|
| `VALIDATION_ERROR` | 422 | Girdi doğrulama hatası |
| `UNAUTHORIZED` | 401 | Kimlik doğrulama eksik/geçersiz |
| `FORBIDDEN` | 403 | Yetki yetersiz |
| `STOCK_NOT_FOUND` | 404 | Hisse bulunamadı |
| `INSUFFICIENT_DATA` | 409 | Analiz için yeterli geçmiş veri yok |
| `MODEL_NOT_READY` | 503 | İlgili model henüz eğitilmemiş/production'da değil |
| `RATE_LIMITED` | 429 | İstek sınırı aşıldı |
| `INTERNAL_ERROR` | 500 | Beklenmeyen sunucu hatası |

## 10. Rate Limiting

- Kullanıcı bazlı (kimlik doğrulamalı istekler) ve IP bazlı (public/login) olmak üzere iki katmanlı rate limiting Redis üzerinde uygulanır.
- Limit aşımında `429 RATE_LIMITED` döner, `Retry-After` header'ı eklenir.
- **[REVİZYON — Denetim Belgesi 12]** Rate limiting sadece `auth` endpoint'leriyle sınırlı değildir; AI Engine'i tetikleyen ve hesaplama maliyeti yüksek olan `/api/v1/analysis/*` ve özellikle yeni eklenen `/api/v1/analysis/batch` endpoint'i, kullanıcı bazlı **ayrı ve daha sıkı** bir rate limit kategorisine tabidir (aksi halde bu uç noktalar bir kaynak tüketimi/DoS vektörü olurdu).

## 11. Güvenlik Başlıkları — **[REVİZYON — Denetim Belgesi 12]**

Önceki sürümde API yanıtlarına eklenecek güvenlik başlıkları tanımlanmamıştı. Eklenen kural: tüm yanıtlarda `Strict-Transport-Security`, `X-Content-Type-Options: nosniff`, `X-Frame-Options: DENY`, uygun bir `Content-Security-Policy` (frontend'in sunulduğu domain için) middleware seviyesinde zorunlu kılınır (bkz. Belge 02, `middlewares/`).
