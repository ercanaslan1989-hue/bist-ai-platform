# 02 — Backend Mimarisi

## 1. Genel Yaklaşım

Backend, **FastAPI** üzerine kurulu, **Clean Architecture** (a.k.a. Katmanlı/Hexagonal yaklaşımın pratik uyarlaması) prensipleriyle tasarlanır. Amaç: iş kurallarının framework'ten, veritabanından ve dış servislerden bağımsız olması.

## 2. Katmanlar

```
┌─────────────────────────────────────────────────────────┐
│  Presentation Layer (API)                                │
│  - FastAPI routers, request/response şemaları (Pydantic) │
│  - HTTP status kodları, exception handler'lar             │
└───────────────────────┬───────────────────────────────────┘
                         ▼
┌─────────────────────────────────────────────────────────┐
│  Application Layer (Use Cases / Services)                 │
│  - İş akışlarını orkestre eder (örn: "GetStockAnalysis")  │
│  - Domain nesnelerini kullanır, DTO'lara çevirir           │
└───────────────────────┬───────────────────────────────────┘
                         ▼
┌─────────────────────────────────────────────────────────┐
│  Domain Layer (Core Business Logic)                        │
│  - Entity'ler, value object'ler, domain servisleri          │
│  - Framework'e bağımsız saf Python sınıfları                │
└───────────────────────┬───────────────────────────────────┘
                         ▼
┌─────────────────────────────────────────────────────────┐
│  Infrastructure Layer                                       │
│  - SQLAlchemy repository implementasyonları                 │
│  - Redis client, dış servis adapter'ları (AI Engine client)  │
└─────────────────────────────────────────────────────────┘
```

**Bağımlılık kuralı**: Oklar sadece içe doğru işler. Domain katmanı hiçbir dış katmanı (FastAPI, SQLAlchemy) bilmez. Infrastructure, Domain'de tanımlı interface'leri (Protocol/ABC) implemente eder.

## 3. Dependency Injection

- FastAPI'nin yerleşik `Depends()` sistemi kullanılır.
- Repository ve servisler, `Protocol` tabanlı interface'ler üzerinden inject edilir (örn: `IStockRepository`, `IAIEngineClient`).
- Test ortamında bu interface'ler kolayca mock/fake implementasyonlarla değiştirilebilir (unit test izolasyonu).
- Bir DI container helper modülü (`backend/core/dependencies.py`) tüm bağımlılık kurulumunu merkezi olarak yönetir.

```python
# Kavramsal örnek (kod fazında uygulanacak)
class IStockRepository(Protocol):
    async def get_by_ticker(self, ticker: str) -> Stock | None: ...

class StockAnalysisService:
    def __init__(self, repo: IStockRepository, ai_client: IAIEngineClient):
        self._repo = repo
        self._ai_client = ai_client
```

## 4. Modül (Feature) Bazlı İç Klasörleme

Backend, katman bazlı değil **feature (domain) bazlı** modüllere ayrılır; her feature içinde katman alt klasörleri bulunur (bkz. Belge 10 - Klasör Yapısı). Örnek feature'lar:

- `auth` — Kimlik doğrulama, token yönetimi, kullanıcı işlemleri
- `stocks` — Hisse verisi sorgulama, geçmiş fiyat, temel göstergeler
- `analysis` — İstatistiksel/AI analiz sonuçlarının sunumu
- `reports` — Kullanıcıya özel/genel raporların oluşturulması ve listelenmesi
- `admin` — Yönetimsel işlemler (kullanıcı yönetimi, sistem durumu)

## 5. Ana Sorumluluklar

| Alt Modül | Sorumluluk |
|---|---|
| **core** | Ayarlar (Pydantic Settings), DI, exception handler'lar, logging config |
| **auth** | JWT üretimi/doğrulanması, şifre hash'leme, rol/izin kontrolü |
| **stocks** | Hisse, sektör, endeks verilerine erişim endpoint'leri |
| **analysis** | AI Engine'den gelen tahmin/olasılık sonuçlarının API'ye taşınması |
| **reports** | Zamanlanmış/anlık rapor oluşturma ve sunma |
| **middlewares** | CORS, rate limiting, request logging, hata yakalama |
| **infrastructure** | DB session yönetimi, Redis client, AI Engine adapter |

## 6. Hata Yönetimi

- Domain seviyesinde özel exception sınıfları (`shared/exceptions.py`): `StockNotFoundError`, `InsufficientDataError`, `ModelNotReadyError` vb.
- FastAPI seviyesinde merkezi `exception_handler`'lar bu domain hatalarını standart HTTP hata gövdesine çevirir:

```json
{
  "error_code": "STOCK_NOT_FOUND",
  "message": "Belirtilen hisse senedi bulunamadı.",
  "detail": null
}
```

## 7. Veritabanı Erişimi

- **SQLAlchemy 2.0** (async engine, `asyncpg` sürücüsü) kullanılır.
- Repository Pattern: Her ana entity için bir repository interface + implementasyon (`stocks/infrastructure/repository.py`).
- **Unit of Work** deseni ile transaction sınırları açıkça yönetilir (özellikle çoklu tablo yazımı gereken senaryolarda).
- **Alembic** ile migration yönetimi; migration'lar `database/migrations` altında (bkz. Belge 08).

### 7.1 Domain Entity ↔ ORM Model Ayrımı — **[REVİZYON — Denetim Belgesi 12]**

Faz 1'in ilk sürümünde bu ayrım örtük bırakılmıştı; bu bir Clean Architecture ihlaliydi çünkü Domain katmanı dolaylı da olsa SQLAlchemy'ye bağımlı hale geliyordu. Netleştirilen kural:

- `database/models/` altındaki SQLAlchemy sınıfları **sadece kalıcılık (persistence) detayıdır**; bunlar Domain katmanının parçası değildir.
- Her feature'ın `domain/` klasöründe, hiçbir ORM/Pydantic bağımlılığı olmayan **saf Python veri sınıfları** (`@dataclass` veya benzeri) tanımlanır (örn. `domain/entities.py` içinde `Stock`, `PriceBar`).
- `infrastructure/repository.py` içindeki repository implementasyonu, ORM modelini okuyup **Domain entity'sine map eden** (ve tersi) açık dönüştürme fonksiyonları içerir (`_to_domain()`, `_to_orm()`).
- Application katmanı (use case'ler) ve Domain katmanı **asla** SQLAlchemy modelini doğrudan görmez/döndürmez; sadece Domain entity'leriyle çalışır.
- Bu ayrım, "her modül bağımsız deploy edilebilir" iddiasıyla çelişen bir başka noktayı da netleştirir: `database/models` paketi collectors, ai_engine ve backend tarafından **ortak** kullanılan tek bir şema temsilcisidir — yani bu üç modül, ORM şeması seviyesinde birbirine bağımlıdır (bu, modüler monolit için kabul edilebilir ve bilinçli bir trade-off'tur, ancak "tamamen bağımsız" ifadesi yanıltıcı olmamalıdır). İleride gerçek mikroservis ayrıştırması yapılırsa, her serviste kendi şema kopyası/kendi migration geçmişi olur ve senkronizasyon API sözleşmeleri üzerinden yapılır.

## 8. Caching Stratejisi (Redis)

- Sık sorgulanan ama az değişen veriler (örn: hisse listesi, sektör bilgisi) Redis'te TTL'li cache'lenir.
- Cache-aside deseni: Servis önce Redis'e bakar, yoksa DB'den çeker ve Redis'e yazar.
- AI Engine'den gelen tahmin sonuçları da (yeniden hesaplanana kadar) Redis'te cache'lenerek tekrar tekrar model çağrısı yapılması engellenir.

## 9. API Versiyonlama

- Tüm endpoint'ler `/api/v1/...` altında sunulur.
- Gelecekteki breaking değişiklikler `/api/v2/` ile paralel yürütülür; eski versiyon belirli bir süre daha desteklenir (deprecation policy Belge 09'da).

## 10. Konfigürasyon Yönetimi

- `pydantic-settings` ile `.env` tabanlı config.
- Ortam bazlı ayarlar: `development`, `staging`, `production`.
- Hassas bilgiler (DB şifresi, JWT secret) asla repoya commit edilmez; `.env.example` şablon olarak tutulur.

## 11. Loglama ve İzlenebilirlik

- `structlog` veya standart `logging` + JSON formatter ile yapılandırılmış loglar.
- Her istek için `request_id` üretilir ve log kayıtlarına eklenir (traceability).
- Kritik iş akışları (auth başarısız denemeleri, AI Engine hataları) ayrı log seviyesinde izlenir.

## 12. Test Stratejisi

- **Unit testler**: Domain ve Application katmanları, repository/AI client mock'lanarak.
- **Integration testler**: Gerçek (test) PostgreSQL ve Redis container'ları ile (Docker Compose test profili).
- **Contract testler**: Backend ↔ AI Engine arasındaki DTO sözleşmelerinin bozulmadığını doğrulayan testler.
- Test klasörü yapısı backend'in feature yapısını yansıtır (bkz. Belge 10).
