# bist-ai-engine

BIST AI Platformu'nun istatistiksel analiz motoru. **Yatırım tavsiyesi üretmez** —
yalnızca geçmiş veriye dayalı istatistiksel olasılıklar ve örüntüler üretir.

## İçerik

- `features/price.py` — 19 teknik gösterge (RSI, MACD, EMA/SMA, Bollinger, ATR,
  ADX, OBV, VWAP, ROC, Momentum, Relative Volume, Gap, Volatilite, Likidite,
  Trend Gücü, Destek/Direnç, Yeni Para Girişi, Kurumsal Para Girişi/CMF).
- `features/registry.py` — tüm göstergeleri tek DataFrame'de birleştiren `compute_price_features`.
- `targets.py` — +1/+3/+5 gün, %3/%5/%10 eşikli ikili hedef etiketleri (`TargetSpec`).
- `patterns/statistics.py` — Lift, Precision, Recall, F1, Wilson CI, Z-score, iki-oranlı p-value testi.
- `patterns/discovery.py` — `PatternDiscoveryEngine`: tekli/ikili/üçlü/sıralı örüntü keşfi.
- `validation/walk_forward.py` — Rolling/expanding window walk-forward validation, look-ahead bias koruması.
- `scoring/engine.py` — `AIScoringEngine`: AI Score, Confidence, Risk, Fresh Money, Trend, Volume, Pattern skorları.
- `explainability/explainer.py` — Skorlar için otomatik Türkçe açıklama üretimi.
- `ranking/engine.py` — `RankingEngine`: çoklu enstrümanı skora göre sıralar.
- `radar/opportunity_radar.py` — `OpportunityRadar`: çoklu kritere göre dikkat çekici durumları tarar.
- `pipeline/daily_ranking.py` — `DailyRankingPipeline`: feature→score→rank→radar→açıklama uçtan uca akışı.
- `accuracy/` — **Faz 4: Prediction Accuracy Optimization.** Mevcut Pattern Discovery,
  AI Scoring Engine, Walk-Forward Validation ve Explainability'nin ÜRETTİĞİ tahminlerin
  ne kadar doğru çıktığını ölçen, salt-okunur bir analiz katmanı:
  - `error_analyzer.py` — `ErrorAnalyzer`: başarısız tahminleri kategorize eder.
  - `confidence_calibrator.py` — `ConfidenceCalibrator`: güven skorlarının gerçek
    doğrulukla uyumunu ölçer (ECE, Brier score, Wilson-ayarlı güven).
  - `weight_optimizer.py` — `WeightOptimizer`: `AIScoringEngine` ağırlıklarını geçmiş
    sonuçlara göre değerlendirir (yalnızca raporlar, otomatik uygulamaz).
  - `drift_detector.py` — `DriftDetector`: performans/feature dağılımı driftini tespit eder.
  - `signal_analyzer.py` — `SignalAnalyzer`: hangi göstergelerin gerçekten katkı
    sağladığını / sürekli yanıltıcı olduğunu bulur.
  - `strategy_comparison.py` — `StrategyComparisonEngine`: farklı ağırlık
    stratejilerini karşılaştırır (Champion-Challenger yerine — bkz. modül docstring'i).
  - `engine.py` — `AccuracyEngine`: tüm bileşenleri birleştiren orkestratör.
  - `daily_evaluation.py` — günlük sürekli değerlendirme job giriş noktası.

## Test

```bash
pip install -e .[dev]
pytest ../ai_engine/tests --cov=ai_engine --cov-report=term-missing
```

Testler sentetik (rastgele yürüyüş tabanlı) OHLCV verisi ve kontrollü
senaryolarla çalışır; gerçek piyasa verisi veya ağ bağlantısı gerektirmez.

Detay: [../docs/04-ai-engine-mimarisi.md](../docs/04-ai-engine-mimarisi.md)
