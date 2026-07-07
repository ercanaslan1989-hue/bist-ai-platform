# 04 — AI Engine Mimarisi

## 1. Amaç

AI Engine, geçmiş piyasa verilerinden **istatistiksel olasılık/örüntü analizleri** üreten bağımsız bir modüldür. Bu modül **yatırım tavsiyesi üretmez**; ürettiği her çıktı "X koşulu geçmişte gerçekleştiğinde, Y sonucu %Z olasılıkla gözlemlenmiştir" formatında, açıkça istatistiksel bir çerçevede sunulur.

## 2. Genel Yaklaşım

AI Engine, Backend'den **bağımsız bir Python paketi** olarak tasarlanır ve iki temel sorumluluğu vardır:

1. **Eğitim (Training) Hattı**: Scheduler tarafından tetiklenen, geçmiş veriden feature üreten ve modelleri eğiten toplu (batch) süreç.
2. **Çıkarım (Inference) Hattı**: Backend'in (API üzerinden gelen kullanıcı talebiyle) çağırdığı, eğitilmiş modelden hızlı tahmin/olasılık üreten servis.

Bu ayrım önemlidir: eğitim ağır ve periyodik, çıkarım hafif ve senkron/hızlı olmalıdır.

## 3. İç Katmanlar

```
ai_engine/
├── features/         # Feature engineering (teknik göstergeler, istatistiksel özetler)
├── models/            # Model tanımları ve wrapper'lar (XGBoost, LightGBM, Scikit-learn)
├── training/          # Eğitim pipeline'ı, cross-validation, Optuna hyperparameter tuning
├── inference/         # Yüklü modelden tahmin üretme servisi
├── evaluation/        # Model performans metrikleri, backtesting
├── registry/          # Model versiyonlama, artifact saklama/yükleme
└── interfaces/        # Backend'in kullanacağı sözleşme (Protocol) tanımları
```

## 4. Feature Engineering Katmanı

- Teknik göstergeler: hareketli ortalamalar (SMA/EMA), RSI, MACD, Bollinger Bantları, volatilite ölçütleri, hacim bazlı göstergeler.
- İstatistiksel özellikler: getiri dağılımları, otokorelasyon, rejim (trend/yatay/oynak) sınıflandırması.
- Feature üretimi, **Pandas/NumPy** ile deterministik ve tekrarlanabilir fonksiyonlar olarak yazılır; her feature fonksiyonu bağımsız test edilebilir.
- Feature seti versiyonlanır (`feature_set_version`) — model hangi feature setiyle eğitildiyse o bilgi model metadata'sında saklanır (drift/uyumsuzluk önlemi).

## 5. Model Katmanı

- Kullanılacak algoritmalar: **Scikit-learn** (baseline modeller, örn. lojistik regresyon, random forest), **XGBoost**, **LightGBM** (gradyan artırma tabanlı ana modeller).
- Her model, ortak bir `IPredictiveModel` arayüzü implemente eder (`fit`, `predict_proba`, `get_metadata`), böylece training/inference kodu belirli bir algoritmaya sıkı bağımlı olmaz.
- Hedef değişkenler örnek olarak: "N gün sonra fiyatın X yönde hareket etme olasılığı", "belirli bir volatilite rejiminin devam etme olasılığı" gibi **olasılıksal/istatistiksel** çıktılardır; kesin fiyat tahmini veya "al/sat" sinyali üretilmez.

## 6. Hiperparametre Optimizasyonu

- **Optuna** ile otomatik hiperparametre araması yapılır.
- Her optimizasyon çalışması (study) sonucu, en iyi parametre seti + performans metrikleriyle birlikte `registry` katmanına kaydedilir.
- Aşırı öğrenmeyi (overfitting) önlemek için **time-series cross-validation** (walk-forward validation) zorunlu kılınır; rastgele k-fold kullanılmaz (finansal zaman serilerinde veri sızıntısını önlemek için kritik).

## 7. Model Registry ve Versiyonlama

- Her eğitilen model şu metadata ile saklanır: `model_id`, `algorithm`, `feature_set_version`, `training_data_range`, `metrics` (accuracy, AUC, Brier score vb.), `created_at`, `status` (`staging`/`production`/`archived`).
- Model artifact'leri dosya sistemi/nesne depolama üzerinde saklanır (Faz 1'de yerel disk + versiyon klasörü; ileride S3-uyumlu depolamaya taşınabilir).
- Yalnızca `status=production` olan modeller inference'ta kullanılır; yeni model, belirlenen değerlendirme eşiğini geçmeden production'a alınmaz (manuel onay adımı Faz 2'de eklenebilir).

## 8. Inference (Çıkarım) Servisi

- Backend, `IAIEngineClient` arayüzü üzerinden AI Engine'i çağırır (bkz. Belge 02, madde 5).
- Faz 1'de bu çağrı **in-process** (aynı Python process'i içinde, ayrı paket olarak import edilerek) yapılır; ileride bağımsız bir servise (FastAPI tabanlı ayrı bir `ai_engine` mikroservisi) dönüştürülmesi mimariyi bozmadan mümkündür çünkü arayüz zaten soyutlanmıştır.
- Inference sonuçları Redis'te cache'lenir (aynı hisse + aynı model versiyonu için tekrar hesaplama yapılmaz).

## 9. Backtesting ve Değerlendirme

- Her model, production'a alınmadan önce **backtesting** modülünden geçer: geçmiş dönemde model çıktılarının gerçekleşen sonuçlarla ne ölçüde örtüştüğü ölçülür.
- Değerlendirme metrikleri: doğruluk (accuracy), AUC-ROC, Brier score (olasılık kalibrasyonu için özellikle önemli), kalibrasyon eğrileri.
- Kalibrasyon önemlidir çünkü platform "%70 olasılık" dediğinde bunun gerçekten istatistiksel olarak %70'e yakın bir tutarlılık taşıması beklenir.

## 10. Veri Sızıntısı (Data Leakage) Önlemleri

- Feature üretiminde yalnızca "o anda mevcut olan" veri kullanılır (look-ahead bias önlenir).
- Train/validation/test bölünmesi her zaman **zaman bazlı** yapılır (kronolojik sıra korunur).
- Bu kurallar `training` katmanında otomatik doğrulama testleriyle güvence altına alınır.

## 11. Modülün Bağımsızlığı ve Genişletilebilirliği

- Yeni bir model algoritması eklemek, sadece `IPredictiveModel` arayüzünü implemente eden yeni bir sınıf yazmayı gerektirir; training/inference pipeline'ları değişmez.
- Yeni bir feature eklemek, `features/` altına yeni bir fonksiyon eklemeyi ve feature setini versiyonlamayı gerektirir.
- Bu genişletilebilirlik, uzun vadeli (yıllar süren) geliştirme hedefiyle doğrudan uyumludur.

## 12. Async-Safe Çıkarım — **[REVİZYON — Denetim Belgesi 12]**

Backend, `IAIEngineClient.predict(...)` çağrısını FastAPI'nin async route handler'ından yapar. Ancak Scikit-learn/XGBoost/LightGBM'in `predict`/`predict_proba` metodları **senkron ve CPU-bound**'dur; bunları doğrudan `await` edilen bir coroutine içinde çağırmak event loop'u bloklar ve o an sunucudaki **tüm diğer isteklerin** yanıt süresini bozar.

**Kural**: `IAIEngineClient` implementasyonu, gerçek `predict` çağrısını mutlaka `loop.run_in_executor(thread_pool, ...)` (I/O-hafif, kısa süren tahminler için ThreadPoolExecutor yeterlidir; model boyutu/hesaplama yükü arttıkça ProcessPoolExecutor'a geçilir) üzerinden yapar. Eğitim (training) gibi çok daha ağır işler ise hiçbir zaman backend process'inde çalıştırılmaz; bunlar Scheduler tarafından tetiklenen **ayrı bir worker process/container**'da yürütülür (bkz. Belge 06).

## 13. Genişletilebilirlik — Yeni Veri Kaynakları (KAP, Sosyal Medya, TEFAS, Haberler) — **[REVİZYON — Denetim Belgesi 12]**

Denetimde tespit edilen gerçek bir mimari boşluk: mevcut tasarım, feature engineering katmanını **tamamen fiyat/hacim (OHLCV) tabanlı teknik göstergeler** üzerine kurgulamıştı. KAP bildirimleri, X/Telegram gibi sosyal medya, haberler ve TEFAS (yatırım fonları) gibi kaynaklar eklendiğinde bu tasarım **değişiklik gerektirmeden** genişleyemezdi. Bu nedenle aşağıdaki revizyonlar yapılmıştır:

### 13.1 Feature Katmanının Veri Türüne Göre Ayrıştırılması

```
ai_engine/src/ai_engine/features/
├── price/            # Mevcut: teknik göstergeler (SMA, RSI, MACD vb.)
├── fundamental/       # Bilanço/oran bazlı feature'lar
├── text/              # YENİ: haber/KAP bildirimi/sosyal medya metinlerinden üretilen feature'lar
│   ├── sentiment.py     # Duygu analizi skorları (NLP modeli ile)
│   ├── embeddings.py    # Metin gömme (embedding) vektörleri
│   └── event_extraction.py  # KAP bildirimi gibi yapılandırılmış olay çıkarımı
└── registry.py         # Tüm feature grup'larını tek bir feature vektöründe birleştiren orkestratör
```

Her feature grubu (`price`, `fundamental`, `text`) ortak bir `IFeatureProvider` arayüzünü (`compute(instrument_id, as_of_date) -> dict`) implemente eder. `registry.py`, hangi feature gruplarının bir modelde kullanılacağını `feature_set` tanımı (bkz. Belge 08, `feature_sets` tablosu) üzerinden birleştirir. **Yeni bir veri türü eklemek, mevcut `price`/`fundamental` kodunu hiç değiştirmeden yeni bir `IFeatureProvider` implementasyonu yazmakla sınırlı kalır** — bu, Open/Closed prensibinin doğrudan uygulanmasıdır.

### 13.2 Metin/Alternatif Veri için Ayrı Depolama İhtiyacı

Ham metin verisi (haber, sosyal medya gönderisi, KAP bildirimi) yapısal olarak OHLCV'den çok farklıdır (değişken uzunlukta metin, kaynak/güvenilirlik meta verisi, dil). Bu nedenle Belge 08'e `raw_text_items` tablosu eklenmiştir (bkz. Belge 08, revize edilmiş şema) — collectors bu tabloya yazar, `text` feature grubu buradan okuyup sayısal feature'a dönüştürür. Ham metin asla doğrudan model girdisine dönüştürülmeden saklanmaz; NLP pipeline'ının (embedding/sentiment modeli) çıktısı feature olarak saklanır.

### 13.3 TEFAS ve Farklı Varlık Sınıfları için Genelleştirme

Mevcut şema `stocks` tablosunu tüm analiz zincirinin merkezi varsayıyordu; TEFAS fonları hisse senedi değildir. Bu nedenle Belge 08'de `instruments` (genel enstrüman) soyutlaması eklenmiştir; `stocks`, bunun hisse senedine özgü bir uzantısı haline getirilmiştir. AI Engine tarafında bu, `IFeatureProvider.compute()` imzasının `stock_id` yerine `instrument_id` alması ve fon-özgü feature'ların (`fundamental` yerine `fund/` adlı ayrı bir feature grubunda, örn. NAV/getiri oranı) eklenebilmesi anlamına gelir. Detay için Belge 08, madde 9'a bakınız.

## 14. Sınırlamalar ve Etik Çerçeve

- AI Engine, hiçbir çıktısında "al", "sat", "tut" gibi eylem önerileri üretmez.
- Tüm çıktılar olasılık/güven aralığı ile birlikte sunulur ve belirsizlik açıkça belirtilir.
- Model performansı hakkında şeffaflık: kullanıcı arayüzünde (Faz sonrası) modelin geçmiş doğruluk/kalibrasyon bilgisi de gösterilebilir; bu, kullanıcının çıktıyı doğru bağlamda değerlendirmesini sağlar.
