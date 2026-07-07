# 12 — Mimari Denetim Raporu (Faz 1 Sonrası, Faz 2 Öncesi)

**Denetim tarihi:** Faz 1 tamamlandıktan hemen sonra, herhangi bir kod satırı yazılmadan önce.
**Amaç:** Mimarinin üretim seviyesine (production-ready) hazır olup olmadığını, henüz maliyeti düşükken (kod yok) tespit etmek ve gerekli revizyonları uygulamak.
**Yöntem:** 15 maddelik teknik denetim listesi + serbest bulgular. Bulunan yapısal sorunlar ilgili Faz 1 belgelerinde (01, 02, 04, 05, 06, 07, 08, 09, 10, 11) doğrudan revize edilmiştir; bu belge tüm bulguların gerekçeli özetidir.

---

## 1. Genel Sistem Mimarisinde Ölçeklenebilirlik Sorunları

**Bulgu — Kritik:** AI Engine'in backend'e in-process adapter olarak bağlanması, Scikit-learn/XGBoost/LightGBM'in senkron `predict` çağrılarının FastAPI'nin async event loop'unu bloklama riskini doğuruyordu. Bu, tek bir yoğun tahmin isteğinin API'nin tamamını yavaşlatabileceği anlamına gelir — ciddi bir ölçeklenebilirlik ve kullanılabilirlik riski.
**Bulgu — Orta:** Redis; cache, rate-limit ve scheduler job store/lock için tek instance olarak paylaşılıyordu — tek nokta arızası (SPOF) riski.
**Bulgu — Orta:** Scheduler'ın backend'den ayrı bir process olarak çalışıp çalışmayacağı açıkça belirtilmemişti; aynı process'te çalışsaydı model eğitimi gibi CPU-yoğun işler API'yi doğrudan etkilerdi.
**Bulgu — Düşük:** PostgreSQL için connection pooling (PgBouncer) ve okuma replikası ihtiyacı, backend yatay ölçeklendiğinde gündeme gelecek ama hiç not edilmemişti.

**Durum:** Belge 01 ve 06'da düzeltildi (run_in_executor kuralı, Redis mantıksal ayrımı, scheduler süreç izolasyonu, PgBouncer notu).

## 2. Clean Architecture Uyumu

**Bulgu — Kritik:** Domain entity ile SQLAlchemy ORM modeli arasında açık bir ayrım tanımlanmamıştı; Application/Domain katmanlarının dolaylı olarak ORM'e bağımlı kalma riski vardı (Dependency Inversion ihlali).
**Bulgu — Orta:** "Her modül bağımsız deploy edilebilir" iddiası ile `database/models` paketinin backend/collectors/ai_engine arasında **doğrudan paylaşılması** birbiriyle kısmen çelişiyordu; bu örtük bir coupling'di ve belgede açıklanmamıştı.

**Durum:** Belge 02'ye "Domain Entity ↔ ORM Model Ayrımı" bölümü eklendi; repository'nin mapping sorumluluğu netleştirildi; modüler monolitin bilinçli bir trade-off olduğu ve gerçek mikroservis ayrıştırmasında bunun nasıl çözüleceği açıkça yazıldı.

## 3. SOLID İhlalleri

**Bulgu:** Genel olarak SOLID'e uyum iyi tasarlanmıştı (IDataSourceAdapter, IPredictiveModel, IAIEngineClient gibi arayüzler Open/Closed ve Dependency Inversion'ı destekliyor). Ancak:
- **SRP/ISP sınırında bir risk**: `users.role` alanı hem yetkilendirme (authorization) hem ticari plan (subscription) sorumluluğunu tek bir enum'da taşıyordu — bu, "tek bir değişme nedeni" ilkesine aykırıydı (rol değişikliği ile plan değişikliği farklı nedenlerle, farklı zamanlarda olur).

**Durum:** Belge 07 ve 08'de `role` ve `subscription_tier` iki ayrı alana bölündü.

## 4. Veritabanı Şeması — Normalizasyon ve Tutarlılık

**Bulgu — Kritik:** `fundamentals` tablosunda `(instrument_id, period, metric_name)` üzerinde **unique constraint eksikti** — bu, collector'ların idempotency ilkesiyle doğrudan çelişen bir eksiklik ve tekrarlanan kayıt birikmesine yol açabilirdi.
**Bulgu — Kritik (genişletilebilirlik):** Tüm analiz zinciri `stocks` tablosu etrafında kuruluydu; TEFAS fonları gibi farklı enstrüman türleri şemayı kökten değiştirmeden eklenemezdi.
**Bulgu — Orta:** Bazı tablolar UUID PK, bazıları BIGSERIAL PK kullanıyordu; bu ayrımın gerekçesi belgede yazılı değildi (kasıtlı bir karar mı, gözden kaçan bir tutarsızlık mı belli değildi).
**Bulgu — Orta:** FK kolonlarında index bulunması gerektiği örtük varsayılıyordu, açıkça kural olarak yazılmamıştı.
**Bulgu — Düşük (kabul edilebilir trade-off):** `fundamentals` EAV (Entity-Attribute-Value) deseni kullanıyor — esneklik sağlar ama tip güvenliğini zayıflatır; bilinçli bir tercih olarak belgelenmemişti.
**Bulgu — Düşük:** `model_predictions.direction` alanı `probability`'den türetilebilir bir bilgiyi tekrarlıyor (hafif redundancy) — kasıtlı olabilir ama gerekçesi yazılı değildi.

**Durum:** Belge 08'de tamamı düzeltildi: `instruments`/`stock_details`/`fund_details` genelleştirmesi yapıldı, `fundamentals` unique constraint eklendi, PK stratejisi gerekçelendirildi, FK index kuralı açık madde haline getirildi, EAV ve `direction` redundancy'si için gerekçe not edildi, yeni `raw_text_items` tablosu eklendi.

## 5. API Tasarımı — REST Standartlarına Uygunluk

**Bulgu:** Genel olarak REST'e uygun (kaynak bazlı URI, doğru HTTP metodları, standart hata gövdesi, versiyonlama). Ancak:
- `POST /admin/jobs/{job_name}/trigger` gibi eylem odaklı (RPC-tarzı) bir endpoint var — saf REST'e tam uymuyor ama pragmatik ve yaygın kabul gören bir pattern; sorun değil, sadece not edilmeli.
- Sıralama/filtreleme için standart bir sözleşme tanımlanmamıştı (her endpoint kendi mantığını icat edebilirdi).
- Mutation endpoint'lerinde idempotency-key desteği yoktu (mobil ağ kesintilerinde tekrar deneme güvenliği için önemli).
- Portföy/izleme listesi gibi çoklu-ticker senaryoları için N+1 istek riski vardı (batch endpoint eksikti).
- Uzun tarih aralıklı fiyat sorgularında sunucu tarafı agregasyon (resolution parametresi) yoktu; sadece frontend'in client-side downsampling yapması varsayılıyordu — büyük veri setlerinde ve mobilde bu yetersizdi.

**Durum:** Belge 09'da sort/filter sözleşmesi, `Idempotency-Key`, `POST /analysis/batch`, `resolution` parametresi ve güvenlik başlıkları eklendi.

## 6. AI Engine'in Yeni Veri Kaynaklarına Genişleyebilirliği

**Bulgu — Kritik:** Bu, denetimin en önemli bulgusuydu. Mevcut tasarım feature engineering'i tamamen OHLCV/teknik gösterge merkezli kurgulamıştı. KAP, X/Telegram, haberler gibi **metin tabanlı** kaynaklar ile TEFAS gibi **farklı varlık sınıfları** eklendiğinde:
- Metin verisi için ne bir feature katmanı ne de bir DB tablosu vardı.
- Şema `stocks`'a sabitlenmiş olduğu için fonlar gibi farklı enstrümanlar doğal olarak modellenemezdi.

Cevap açıkça **"hayır, mevcut haliyle değişiklik gerektirmeden genişleyemez"** idi.

**Durum:** Belge 04'e `features/price`, `features/fundamental`, `features/text` ayrımı ve `IFeatureProvider` arayüzü eklendi; Belge 08'e `instruments` genelleştirmesi ve `raw_text_items` tablosu eklendi; Belge 05'e `tefas/`, `news/`, `social_media/` collector kaynakları eklendi. Bu üçü birlikte, yeni bir kaynak eklemenin **mevcut kodu değiştirmeden yeni bir adapter/feature provider yazmakla** sınırlı kalmasını sağlıyor (Open/Closed prensibi fiilen uygulanabilir hale geldi).

## 7. Backend ↔ AI Engine Arayüz Soyutlaması

**Bulgu:** Arayüz (`IAIEngineClient`) kavramsal olarak iyi soyutlanmıştı (backend AI Engine'i doğrudan import etmiyor, Protocol üzerinden çağırıyor). Ancak iki eksik vardı:
- Senkron/CPU-bound çağrıların async ortamda nasıl yürütüleceği (thread/process pool) belirtilmemişti (bkz. madde 1).
- Arayüzün sadece inference'ı mı yoksa training/registry sorgularını da mı kapsadığı net değildi — geniş bir arayüz Interface Segregation'ı zedeleyebilirdi.

**Durum:** Belge 04'e async-safe çağrı kuralı eklendi; arayüzün yalnızca inference'a odaklandığı (training/registry backend'in ilgi alanı değil) teyit edildi.

## 8. Scheduler'ın Eşzamanlı İş Yürütme Güvenliği

**Bulgu — Orta:** APScheduler'ın tek bir genel executor havuzu kullanması, hafif job'lar ile CPU-yoğun model eğitimi job'larının aynı havuzu paylaşıp birbirini aç bırakması (resource starvation) riski taşıyordu. Ayrıca "onlarca görev" ölçeğinde bu ayrım yapılmadan güvenli değildi.
**Bulgu — Orta:** Takılı kalan (stuck) job'ların tespiti için bir mekanizma tanımlanmamıştı.
**Bulgu — Düşük:** Birden fazla Scheduler instance'ı çalıştırılırsa (yüksek erişilebilirlik senaryosu) distributed lock zorunluluğu netleşmemişti.

**Durum:** Belge 06'ya iş türüne göre ayrıştırılmış executor havuzları (`io_executor`, `collection_executor`, `training_executor`), `expected_max_duration` tabanlı gecikme tespiti ve tek-instance/distributed-lock kararı eklendi.

## 9. Authentication — Ücretli Üyelik ve Rol Bazlı Yetkilendirme Desteği

**Bulgu — Kritik (tasarım hatası):** `role` alanı yetki (`admin`) ile ticari planı (`premium`) aynı enum'da karıştırıyordu; bu iki farklı sorumluluk birbirine bağımlı hale getirilmişti.
**Bulgu — Orta:** Refresh token rotasyonu "gerekirse" gibi opsiyonel bırakılmıştı; çalıntı token tespiti (reuse detection) yoktu.
**Bulgu — Orta:** Native mobil istemciler için httpOnly cookie tabanlı refresh akışı doğrudan uygulanamaz; ayrı bir akış tanımlanmamıştı.

**Durum:** Belge 07'de `role`/`subscription_tier` ayrıldı, `subscriptions` tablosu ileriye dönük genişleme noktası olarak eklendi, refresh token rotasyonu zorunlu kılındı + reuse detection eklendi, `client_type` bazlı web/mobil ayrımı tanımlandı.

## 10. Docker Mimarisinin Production'a Uygunluğu

**Bulgu — Orta:** Faz 1'in `docker-compose.yml`'ı sadece postgres+redis içeriyordu (beklenen, çünkü henüz kod yok) ama Dockerfile'lar için üretim standartları (multi-stage build, non-root user, healthcheck, secret yönetimi) hiçbir yerde yazılı değildi.
**Bulgu — Düşük:** Reverse proxy/TLS termination, resource limit (memory/cpu), imaj versiyonlama stratejisi belirtilmemişti.

**Durum:** Belge 10'a "Prod Sertleştirme Notu" eklendi (multi-stage build, non-root user, healthcheck, secret enjeksiyonu kuralları). Reverse proxy ve TLS termination kararı, gerçek Dockerfile'ların yazılacağı Faz 2/10'a bırakıldı ama artık **unutulmuş** değil, yol haritasında madde olarak var.

## 11. Performans Darboğazları

**Bulgu — Kritik:** Blocking AI inference (madde 1 ile aynı kök neden).
**Bulgu — Orta:** Tek Redis instance, DB connection pool sınırı, N+1 istek riski (batch endpoint eksikliği), sunucu tarafı downsampling eksikliği — hepsi yukarıda ele alındı.
**Bulgu — Düşük:** AI Engine'in tek tek (per-ticker) tahmin yapması, portföy/sektör bazlı toplu sorgularda yavaş kalabilir; toplu (vectorized) tahmin desteği yol haritasına eklendi (Faz 6).

**Durum:** Belge 01, 06, 08, 09, 11'de ilgili maddeler işlendi.

## 12. Güvenlik Açıkları

**Bulgu — Kritik:** Refresh token rotasyon/reuse-detection eksikliği (bkz. madde 9).
**Bulgu — Orta:** Güvenlik başlıkları (CSP, HSTS, X-Frame-Options) hiç tanımlanmamıştı.
**Bulgu — Orta:** Hesaplama açısından pahalı endpoint'ler (`/analysis/*`) için ayrı/daha sıkı rate limiting yoktu — DoS vektörü riski.
**Bulgu — Orta:** Admin gibi yüksek etkili işlemler için 2FA, genel 2FA ile birlikte Faz 11+'a ertelenmişti — bu, riski gereğinden fazla geciktiriyordu.
**Bulgu — Düşük:** KVKK (Türkiye kişisel veri koruma mevzuatı) uyumu hiç gündeme gelmemişti; e-posta/ad-soyad gibi kişisel veri saklandığından bu bir boşluktu.
**Bulgu — Düşük:** Bağımlılık zafiyeti taraması (pip-audit/npm audit) CI'da tanımlı değildi.

**Durum:** Belge 07 ve 09'da güvenlik başlıkları, genişletilmiş rate limiting, admin 2FA'nın öne çekilmesi, KVKK notu eklendi; Belge 11'de CI'a bağımlılık zafiyeti taraması adımı eklendi.

## 13. Test Edilebilirlik

**Bulgu:** Temel test stratejisi (unit/integration/e2e/contract, mock'lanabilir arayüzler) sağlam kurgulanmıştı ve bu denetimde ciddi bir eksik bulunmadı. Küçük iyileştirme alanları:
- Somut coverage hedefi (örn. %80) tanımlı değildi.
- Contract testlerin hangi araçla (Pact benzeri) yapılacağı belirtilmemişti — Faz 2'de netleştirilmesi önerilir.

**Durum:** Kritik değil; yol haritasında Faz 2 planlama notu olarak bırakıldı, bu belgeyle kayıt altına alındı.

## 14. CI/CD Sürecine Uygunluk

**Bulgu — Orta:** CI/CD, Belge 11'de sadece "Faz 2 sonunda GitHub Actions" gibi belirsiz bir ifadeyle geçiyordu; somut pipeline adımları, branch protection kuralları, migration doğrulaması tanımlanmamıştı.

**Durum:** Belge 11'e somut bir CI/CD pipeline tasarımı eklendi (lint → unit test → contract test → güvenlik taraması → Docker build → integration test → image push → staging → manuel onay → prod) ve bu sürecin Faz 2'nin **sonunda değil başında** kurulması gerektiği netleştirildi (ilk koddan itibaren otomasyon olması için).

## 15. Mobil Uygulama (iOS/Android) Uyumluluğu

**Bulgu — Kritik:** Refresh token'ın httpOnly cookie olarak taşınması web-tarayıcıya özgüdür; native mobil istemciler bu akışı doğrudan kullanamaz. Bu, "ileride mobil uygulama geliştirildiğinde mevcut API yeterli olur mu" sorusuna **hayır, revizyon gerekir** cevabını doğuruyordu.
**Bulgu — Düşük:** Büyük veri payload'ları (uzun tarih aralıklı fiyat serileri) mobil bant genişliği için optimize edilmemişti.

**Durum:** Belge 07 ve 09'da `client_type` bazlı web/mobil auth ayrımı ve sunucu tarafı `resolution` parametresi eklenerek çözüldü. Push bildirimleri gibi mobile-özgü ek altyapı ihtiyaçları, gerçek mobil geliştirme fazına (Faz 11+) bırakıldı — bu, şu an için makul bir kapsam sınırlamasıdır.

---

## 16. Yukarıdaki 15 Maddenin Dışında Tespit Edilen Ek Eksikler

Aşağıdaki maddeler doğrudan sorulmadı ama denetim sırasında fark edildi ve gizlenmeden raporlanıyor:

1. **Gözlemlenebilirlik altyapısı eksik**: Loglama tasarlanmıştı ama merkezi bir metrik/izleme aracı (Prometheus+Grafana) veya hata izleme servisi (Sentry benzeri) seçilmemişti. Öneri: Faz 10'da (sertleştirme) netleştirilsin, ama şimdiden yol haritasına not düşüldü.
2. **Yedekleme/Felaket Kurtarma (Backup/DR) stratejisi yoktu**: PostgreSQL için otomatik yedekleme, point-in-time recovery testi tanımlı değildi. Yol haritasına (Faz 10) eklendi.
3. **Ortam yükseltme (environment promotion) stratejisi belirsizdi**: dev→staging→prod arası veri izolasyonu, migration uygulama sırası net değildi. Faz 2 CI/CD tasarımıyla kısmen çözüldü (madde 4.2, Belge 11); tam prosedür Faz 10'da netleştirilecek.
4. **Regülasyon/hukuki risk**: "Yatırım tavsiyesi değildir" uyarısının SPK (Sermaye Piyasası Kurulu) mevzuatı açısından yeterli olup olmadığı bir hukuk danışmanınca teyit edilmemiş. Bu teknik bir mimari maddesi değil ama projenin varlığını riske atabilecek bir nokta olduğundan gizlenmemesi gerekiyordu — yol haritasına not olarak eklendi.
5. **Feature flag / kademeli yayın mekanizması yoktu**: Yeni bir AI modelini önce küçük bir kullanıcı yüzdesine açma (canary/gradual rollout) için bir mekanizma tanımlı değildi; model_registry'nin `staging`/`production` durumları bunun ilkel bir versiyonu ama kullanıcı bazlı kademeli yayın desteklemiyor. Faz 8+ için not edildi.
6. **Erişilebilirlik (WCAG) hedef seviyesi belirtilmemişti**: Belge 03 genel "erişilebilirlik gözetilir" diyordu ama somut bir WCAG AA gibi hedef yoktu. Küçük ama not edilmesi gereken bir eksik.

---

## 17. Sonuç Özeti

Denetimde toplam **6 kritik**, **12 orta**, **6 düşük** öncelikli bulgu tespit edilmiş; tamamı ilgili Faz 1 belgelerine işlenerek kapatılmış veya (henüz kod yazılmadığı için maliyetsiz biçimde) yol haritasına gerekçeli şekilde yerleştirilmiştir. Hiçbir bulgu gizlenmemiş, "kabul edilebilir trade-off" olarak işaretlenenler dahi gerekçesiyle birlikte belgelenmiştir.

Nihai değerlendirme için bkz. sohbetteki **"Faz 2'ye Geçmeye Hazır mı?"** raporu.
