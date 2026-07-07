# 07 — Authentication (Kimlik Doğrulama) Mimarisi

## 1. Amaç

Kullanıcıların güvenli şekilde kayıt olması, giriş yapması, oturumlarının yönetilmesi ve yetkilendirme (authorization) kurallarının uygulanması.

## 2. Genel Yaklaşım

- **JWT (JSON Web Token)** tabanlı stateless authentication.
- **Access Token** (kısa ömürlü, örn. 15 dakika) + **Refresh Token** (uzun ömürlü, örn. 7 gün) ikili yapısı.
- Refresh token, **httpOnly + Secure + SameSite=Strict** cookie olarak saklanır (XSS'e karşı korunur); access token frontend'in bellek/state'inde tutulur (localStorage'da tutulmaz).

## 3. Akış

### 3.1 Kayıt (Register)
1. Kullanıcı e-posta + şifre ile kayıt olur.
2. Şifre **bcrypt/argon2** ile hash'lenerek saklanır (asla düz metin saklanmaz).
3. E-posta doğrulama akışı (Faz 2'de eklenebilir bir genişletme noktası olarak bırakılır — Faz 1'de temel kayıt yeterlidir).

### 3.2 Giriş (Login)
1. Kullanıcı e-posta + şifre gönderir.
2. Backend, hash karşılaştırması yapar.
3. Başarılıysa: access token + refresh token üretilir; refresh token httpOnly cookie olarak set edilir, access token response body'de döner.

### 3.3 Token Yenileme (Refresh)
1. Access token süresi dolduğunda, frontend otomatik olarak `/api/v1/auth/refresh` endpoint'ini (cookie'deki refresh token ile) çağırır.
2. Backend, refresh token'ı doğrular (imza + veritabanındaki "iptal edilmiş token" listesi kontrolü — bkz. madde 5).
3. Yeni bir access token (ve gerekirse rotasyonlu yeni refresh token) döner.

### 3.4 Çıkış (Logout)
1. Refresh token, sunucu tarafında **iptal edilenler listesine** (revocation) eklenir.
2. Cookie temizlenir.

## 4. Rol Bazlı Yetkilendirme (RBAC)

### 4.1 Rol (Yetki) ve Abonelik Katmanı (Ticari Plan) Ayrımı — **[REVİZYON — Denetim Belgesi 12]**

Faz 1'in ilk sürümünde `role` alanı hem **sistem yetkisini** (`admin` mi değil mi) hem de **ticari planı** (`premium` mi değil mi) tek bir enum'da karıştırıyordu. Bu gerçek bir tasarım hatasıdır: bir kullanıcı hem `admin` hem ücretsiz planda olabilir, ya da sıradan bir kullanıcı premium plana geçebilir — bunlar birbirinden bağımsız iki boyuttur. Bu nedenle **iki ayrı alan** olarak yeniden tanımlanmıştır:

| Alan | Değerler | Anlamı |
|---|---|---|
| `role` (yetki/authorization) | `user`, `admin` | Sistem içindeki idari yetki seviyesi |
| `subscription_tier` (ticari plan) | `free`, `premium` | Kullanıcının erişebileceği analiz/rapor kapsamı |

- `require_role("admin")` sadece `role` alanına bakar; `require_subscription("premium")` ayrı bir bağımlılık olarak `subscription_tier` alanına bakar.
- Bu ayrım Belge 08'deki `users` tablosuna da yansıtılmıştır.

- FastAPI seviyesinde, her endpoint için gerekli rol(ler) bir `Depends(require_role("admin"))` yardımcı fonksiyonu ile tanımlanır.
- Roller/abonelik JWT payload'ında taşınır ancak kritik değişikliklerde (rol düşürme, abonelik iptali) token'ın anlık geçersizleşmesi gerekebileceğinden, hassas endpoint'lerde (admin işlemleri, ödeme durumu) bilgi **ayrıca DB'den de** doğrulanır; sadece JWT payload'ına güvenilmez.
- **[REVİZYON]** İleride ödeme sağlayıcısı entegre edildiğinde, `subscriptions` tablosu (plan, `started_at`, `expires_at`, `payment_provider_ref`, `status`) eklenecek; `users.subscription_tier` bu tablodan webhook ile senkronize edilecektir. Bu, mimaride şimdiden bir genişleme noktası olarak not edilmiştir.

## 5. Token İptali (Revocation) Stratejisi

- Refresh token'lar veritabanında (`refresh_tokens` tablosu) `token_id`, `user_id`, `expires_at`, `revoked_at` alanlarıyla izlenir.
- Access token'lar stateless olduğu için anlık iptal edilemez (kısa ömürleri bu riski sınırlar); kritik durumlarda (şifre değişikliği, hesap askıya alma) tüm refresh token'lar toplu iptal edilerek kullanıcının tüm oturumlardan çıkışı sağlanır.
- Redis, aktif oturum/kara liste (blacklist) kontrolü için hızlı erişim katmanı olarak kullanılabilir (opsiyonel optimizasyon).

### 5.1 Refresh Token Rotasyonu ve Çalıntı Token Tespiti — **[REVİZYON — Denetim Belgesi 12]**

Önceki sürümde refresh token rotasyonu "gerekirse" gibi opsiyonel bir ifadeyle bırakılmıştı; bu bir güvenlik açığıdır. Kesinleştirilen kural:

- Her `/auth/refresh` çağrısında **eski refresh token iptal edilir ve yerine yeni bir tane üretilir** (rotasyon zorunludur, opsiyonel değildir).
- Her refresh token bir "aile" (`token_family_id`) içinde izlenir. İptal edilmiş (kullanılmış) bir refresh token **tekrar** kullanılmaya çalışılırsa, bu token çalınmış ve kullanılmış olabilir demektir — sistem bu durumda **o token ailesindeki tüm token'ları** anında iptal eder ve kullanıcının tekrar giriş yapmasını zorunlu kılar (reuse detection). Bu, çalınan bir refresh token'ın sessizce uzun süre kullanılmasını engeller.

## 6. Şifre Güvenliği

- Minimum şifre karmaşıklığı kuralları (uzunluk, karakter çeşitliliği) backend'de doğrulanır.
- **Argon2** (tercihen) veya bcrypt ile hash'leme; salt otomatik olarak algoritma tarafından yönetilir.
- Şifre sıfırlama akışı: e-posta üzerinden tek kullanımlık, süreli token gönderimi (Faz 2 genişletmesi olarak planlanır).

## 7. Rate Limiting ve Kaba Kuvvet (Brute-Force) Koruması

- Login endpoint'i, IP ve/veya kullanıcı bazlı **rate limiting** ile korunur (Redis tabanlı sliding window).
- Ardışık başarısız giriş denemelerinde geçici hesap kilitleme veya artan gecikme (exponential backoff) uygulanır.

## 8. Güvenlik Başlıkları ve Genel Önlemler

- CORS politikası sadece bilinen frontend origin'lerine izin verir.
- CSRF koruması: refresh cookie `SameSite=Strict` olduğundan CSRF riski büyük ölçüde azalır; ek olarak state-changing isteklerde CSRF token değerlendirilebilir.
- Tüm hassas endpoint'ler HTTPS zorunluluğu ile çalışır (prod ortamda TLS termination reverse proxy/load balancer seviyesinde).

## 9. Frontend Entegrasyonu

- Bkz. Belge 03, madde 7 — `ProtectedRoute`, otomatik refresh interceptor'ı, rol bazlı UI kontrolü.

### 9.1 Mobil (iOS/Android) İstemciler için Auth Farkı — **[REVİZYON — Denetim Belgesi 12]**

Denetimde tespit edilen gerçek bir eksik: refresh token'ın **httpOnly cookie** olarak taşınması tarayıcıya özgü bir mekanizmadır; native mobil uygulamalar (iOS/Android) tarayıcı cookie jar'ı kullanmaz ve bu akış doğrudan uygulanamaz. Bu nedenle auth akışı **istemci türüne göre** ayrıştırılır:

- İstek gövdesinde/header'ında bir `client_type: web | mobile` bilgisi belirtilir.
- `client_type=web` ise: refresh token httpOnly cookie olarak set edilir (mevcut davranış).
- `client_type=mobile` ise: refresh token **response body içinde** döner; mobil istemci bunu **Keychain (iOS) / Keystore (Android)** gibi güvenli cihaz depolamasında saklar (asla düz `localStorage`/`SharedPreferences` benzeri korumasız depoya yazılmaz — bu kural mobil geliştirme fazında zorunlu kılınır).
- Token rotasyonu ve reuse detection kuralları (madde 5.1) her iki istemci türü için de aynen geçerlidir.

Bu ayrım, Belge 09'a (API Yapısı) da yansıtılmıştır.

## 10. Genişletme Noktaları (Faz 1 Kapsamı Dışı, Mimaride Yer Ayrılmış)

- OAuth2/Sosyal giriş (Google vb.) — `auth` modülünün provider-agnostic tasarımı sayesinde ileride eklenebilir.
- İki faktörlü kimlik doğrulama (2FA/TOTP).
- E-posta doğrulama ve şifre sıfırlama tam akışı.

Bu maddeler Faz 1'de **tasarlanmaz, sadece mimarinin buna izin verdiği** belirtilir; yol haritasında hangi fazda ele alınacağı Belge 11'de gösterilir.

## 11. Denetim Sonrası Ek Güvenlik Notları — **[REVİZYON — Denetim Belgesi 12]**

- **Admin işlemleri için önceliklendirilmiş 2FA**: 2FA genel olarak Faz 11+'a ertelenmiş olsa da, `admin` rolündeki kullanıcılar için (kullanıcı yönetimi, manuel job tetikleme gibi yüksek etkili işlemler nedeniyle) 2FA'nın **öne çekilerek Faz 2/3 civarında** ele alınması önerilir; bu bir zorunluluk notu olarak yol haritasına eklenmiştir (bkz. Belge 11).
- **Hesaplama açısından pahalı endpoint'lerde rate limiting**: Sadece login değil, `/api/v1/analysis/*` gibi AI Engine'i tetikleyen endpoint'ler de kullanıcı bazlı rate limiting'e tabi tutulur; aksi halde bu endpoint'ler bir DoS/kaynak tüketim vektörü olabilir.
- **KVKK/kişisel veri uyumu**: Platform e-posta ve ad-soyad gibi kişisel veri sakladığından, Türkiye'de **KVKK (Kişisel Verilerin Korunması Kanunu)** kapsamına girer. Bu teknik bir mimari maddesi değildir ama gözden kaçırılmaması için not edilir: aydınlatma metni, açık rıza akışı ve veri silme talebi (right to erasure) uç noktası gibi gereksinimler ürün/hukuk ekibiyle birlikte Faz 2-3 civarında değerlendirilmelidir.
