# 03 — Frontend Mimarisi

## 1. Genel Yaklaşım

Frontend, **React 19 + TypeScript + Vite** ile geliştirilen bir SPA (Single Page Application)'dır. Mimari, **feature-based (özellik bazlı) klasörleme** ve **katmanlı sorumluluk ayrımı** ilkesine dayanır. Arayüz tamamen Türkçe'dir; kod/dosya isimleri İngilizce kalır.

## 2. Katmanlar

```
┌───────────────────────────────────────────┐
│  Pages (Route seviyesi bileşenler)          │
│  - Her sayfa bir route'a karşılık gelir      │
└───────────────────┬───────────────────────┘
                     ▼
┌───────────────────────────────────────────┐
│  Features (Özellik modülleri)                │
│  - UI bileşenleri + o özelliğe özgü hooks    │
└───────────────────┬───────────────────────┘
                     ▼
┌───────────────────────────────────────────┐
│  Shared/Common (Paylaşılan UI ve util'ler)   │
│  - shadcn/ui bileşenleri, ortak hook'lar      │
└───────────────────┬───────────────────────┘
                     ▼
┌───────────────────────────────────────────┐
│  API Layer (Data fetching)                    │
│  - TanStack Query + tip güvenli API client'lar │
└───────────────────────────────────────────┘
```

## 3. Teknoloji Kullanım İlkeleri

| Teknoloji | Kullanım Amacı |
|---|---|
| **React 19** | Bileşen tabanlı UI, Server Actions'a benzer pattern'ler gerekirse ileride değerlendirilir (Faz 1'de SPA + REST yeterli) |
| **TypeScript** | Uçtan uca tip güvenliği; backend Pydantic şemalarından türetilen tipler `shared` tip paketiyle senkron tutulur |
| **Vite** | Hızlı geliştirme sunucusu, optimize prod build |
| **TailwindCSS** | Utility-first stil; tasarım token'ları `tailwind.config.ts` içinde merkezi tanımlanır |
| **shadcn/ui** | Erişilebilir, özelleştirilebilir temel bileşen kütüphanesi (buton, dialog, tablo vb.) |
| **TanStack Query** | Sunucu state yönetimi: caching, yeniden deneme, arka planda yenileme, mutation yönetimi |
| **React Router** | Sayfa yönlendirme, korumalı rotalar (auth guard) |
| **Recharts** | Fiyat grafikleri, olasılık dağılımları, göstergelerin görselleştirilmesi |

## 4. State Yönetimi Stratejisi

İki tür state net biçimde ayrılır:

1. **Sunucu State'i (Server State)**: API'den gelen veriler → **TanStack Query** ile yönetilir. Global bir Redux/Zustand store'a kopyalanmaz.
2. **İstemci State'i (Client/UI State)**: Form durumları, modal açık/kapalı, filtre seçimleri → React'in yerel state'i (`useState`/`useReducer`) veya gerektiğinde hafif bir **Zustand** store'u ile (Faz 1'de opsiyonel, ihtiyaç doğarsa Faz 2'de eklenir).

Bu ayrım, gereksiz global state karmaşasını önler ve TanStack Query'nin cache/invalidation mekanizmalarından tam olarak yararlanılmasını sağlar.

## 5. Klasör Yapısı (Özet — detay Belge 10'da)

```
frontend/src/
├── app/                # Uygulama girişi, router tanımı, providers
├── pages/              # Route bazlı sayfa bileşenleri
├── features/           # Özellik modülleri (stocks, analysis, auth, reports)
│   └── stocks/
│       ├── components/
│       ├── hooks/
│       ├── api/
│       └── types/
├── shared/
│   ├── components/     # shadcn/ui tabanlı ortak bileşenler
│   ├── hooks/
│   ├── lib/             # yardımcı fonksiyonlar
│   └── types/
├── api/                # Merkezi API client (axios/fetch wrapper), interceptor'lar
└── styles/
```

## 6. API İletişim Katmanı

- Merkezi bir `apiClient` (fetch veya axios tabanlı) tüm HTTP isteklerini yönetir.
- Base URL, timeout, hata formatı (backend'in standart hata gövdesiyle uyumlu) merkezi olarak tanımlanır.
- Her feature kendi `api/` alt klasöründe TanStack Query `useQuery`/`useMutation` hook'larını sarmalar (örn: `useStockAnalysis(ticker)`).
- Access token, `Authorization: Bearer` header'ı ile eklenir; 401 durumunda otomatik refresh-token akışı (interceptor) devreye girer.

## 7. Kimlik Doğrulama Akışı (Frontend Tarafı)

- Login sonrası access + refresh token güvenli şekilde saklanır (access token memory/state'te, refresh token httpOnly cookie — detay Belge 07).
- `ProtectedRoute` bileşeni, React Router seviyesinde yetkisiz erişimi engeller.
- Rol bazlı UI gizleme (örn: admin paneli sadece admin rolüne sahip kullanıcıya görünür).

## 8. Tasarım Sistemi ve Türkçe Yerelleştirme

- Tüm metinler bir `i18n`/mesaj sözlüğü yaklaşımıyla merkezi tutulur (ileride çoklu dil ihtiyacı çıkarsa `react-i18next`'e kolay geçiş için). Faz 1'de tek dil (Türkçe) olsa da metinler kod içine gömülmez, `locales/tr.ts` gibi merkezi bir dosyada tutulur.
- Sayı/tarih formatlama `Intl` API'leri ile Türkiye lokaline (₺, gün.ay.yıl) göre yapılır.
- Tüm istatistiksel/AI çıktılarının yanında sabit bir "Bu içerik yatırım tavsiyesi değildir" bileşeni (`DisclaimerBanner`) gösterilir — bu bileşen `shared/components` altında merkezi olarak tanımlanır ve ilgili tüm sayfalarda zorunlu kullanılır.

## 9. Performans Yaklaşımı

- Route bazlı **code-splitting** (React.lazy + Suspense).
- Grafik bileşenleri büyük veri setlerinde sanallaştırma/örnekleme (downsampling) ile render edilir.
- TanStack Query'nin `staleTime`/`cacheTime` ayarları veri türüne göre (statik referans verisi vs sık değişen fiyat verisi) farklılaştırılır.

## 10. Test Stratejisi

- **Birim testler**: Vitest + React Testing Library (bileşen ve hook testleri).
- **API mock'lama**: MSW (Mock Service Worker) ile backend bağımsız test.
- **E2E testler**: Playwright (kritik akışlar: login, hisse arama, analiz görüntüleme) — Faz ilerledikçe eklenir.

## 11. Erişilebilirlik ve Kalite

- shadcn/ui'ın erişilebilirlik temelleri (Radix primitives) korunur.
- Renk kontrastları, klavye navigasyonu, ARIA etiketleri gözetilir.
- ESLint + Prettier + TypeScript strict mode zorunludur.
