# 08 — Database Şeması (Taslak)

## 1. Genel Yaklaşım

- **PostgreSQL**, **SQLAlchemy 2.0** (declarative models) ve **Alembic** (migration) kullanılır.
- Şema tasarımı, hem işlemsel (auth, kullanıcı) hem de analitik (fiyat geçmişi, model sonuçları) verileri aynı veritabanında tutar. **[REVİZYON — Denetim Belgesi 12: netleştirme]** Önceki sürümde "ayrı şema ya da tablo grupları" ifadesi belirsizdi. Karar: Faz 1-2'de **tek PostgreSQL şeması (`public`)** içinde, isimlendirme ile net tablo grupları (madde 2) kullanılır; ayrı Postgres schema'larına bölünme, yalnızca erişim kontrolü (örn. sadece admin'in görebileceği operasyonel tablolar için `GRANT` bazlı izolasyon) ihtiyacı somutlaştığında (Faz 8+) değerlendirilir.
- Zaman serisi verilerinin hacmi büyüyeceğinden, `price_history` gibi tablolar için **partitioning** (tarih bazlı) ileride değerlendirilir (Faz 1'de düz tablo, indeksleme ile başlanır).

## 2. Mantıksal Şema Grupları

1. **Kimlik/Yetkilendirme** (`auth` şeması ya da `usr_` önekli tablolar)
2. **Referans Veri** (`stocks`, `sectors`, `indices`)
3. **Piyasa Verisi** (`price_history`, `fundamentals`)
4. **AI/Model** (`model_registry`, `model_predictions`, `feature_sets`)
5. **Operasyonel** (`collection_runs`, `job_execution_log`, `refresh_tokens`)
6. **Raporlama** (`reports`, `report_items`)

## 3. Ana Tablolar (Taslak)

### 3.1 `users`

> **[REVİZYON — Denetim Belgesi 12]** `role` alanı, sistem yetkisi ile ticari planı karıştırıyordu (bkz. Belge 07, madde 4.1). İki ayrı alana bölünmüştür.

| Kolon | Tip | Açıklama |
|---|---|---|
| id | UUID PK | |
| email | VARCHAR UNIQUE | |
| password_hash | VARCHAR | |
| full_name | VARCHAR | |
| role | ENUM(user, admin) | Sistem yetkisi (RBAC) |
| subscription_tier | ENUM(free, premium) | Ticari plan — **[REVİZYON]** `role`'den ayrıştırıldı |
| is_active | BOOLEAN | |
| created_at / updated_at | TIMESTAMP | |

**[REVİZYON — İleriye dönük genişleme noktası]** Ödeme entegrasyonu eklendiğinde, `subscription_tier` alanı aşağıdaki `subscriptions` tablosundan türetilecek/senkronize edilecektir (Faz 11+ kapsamı, şimdiden şema olarak not edilir):

```
subscriptions (id, user_id FK, plan, started_at, expires_at, payment_provider_ref, status)
```

### 3.2 `refresh_tokens`
| Kolon | Tip | Açıklama |
|---|---|---|
| id | UUID PK | |
| user_id | UUID FK → users.id | |
| token_hash | VARCHAR | (ham token DB'de tutulmaz, hash'i tutulur) |
| issued_at / expires_at | TIMESTAMP | |
| revoked_at | TIMESTAMP NULL | |

### 3.3 `instruments` — **[REVİZYON — Denetim Belgesi 12: Enstrüman Genelleştirmesi]**

**Tespit edilen sorun**: Önceki şemada her şey (`price_history`, `model_predictions`, `reports`) doğrudan `stocks` tablosuna bağlıydı. Bu, TEFAS yatırım fonları gibi hisse senedi olmayan varlık sınıfları eklendiğinde **şemanın kökten değişmesini** gerektirirdi — yani AI Engine ve DB, "değişiklik gerektirmeden genişleme" kriterini karşılamıyordu. Çözüm: genel bir `instruments` (enstrüman) tablosu tanımlanmış, `stocks` bunun hisse senedine özgü bir **uzantısı** haline getirilmiştir. Bu değişiklik henüz kod yazılmadığı için **sıfır migration maliyetiyle** şimdi yapılmaktadır.

| Kolon | Tip | Açıklama |
|---|---|---|
| id | UUID PK | |
| symbol | VARCHAR UNIQUE | Örn: THYAO, AFA (TEFAS fon kodu) |
| name | VARCHAR | |
| instrument_type | ENUM(stock, fund, index) | Genişletilebilir: yeni tür eklemek migration + enum güncellemesi gerektirir, ama tablo yapısı değişmez |
| is_active | BOOLEAN | |
| listed_at | DATE NULL | |
| created_at | TIMESTAMP | |

### 3.3.1 `stock_details` (eski `stocks`, uzantı tablosu)

| Kolon | Tip | Açıklama |
|---|---|---|
| instrument_id | UUID PK, FK → instruments.id | 1:1 ilişki |
| sector_id | UUID FK → sectors.id | |
| isin | VARCHAR NULL | |

### 3.3.2 `fund_details` (TEFAS için — **[REVİZYON, yeni]**)

| Kolon | Tip | Açıklama |
|---|---|---|
| instrument_id | UUID PK, FK → instruments.id | 1:1 ilişki |
| fund_type | VARCHAR | Örn: hisse senedi fonu, borçlanma araçları fonu |
| management_company | VARCHAR | |

> **Not**: `price_history`, `model_predictions`, `reports` gibi tablolardaki `stock_id` alanları bu revizyonla **`instrument_id`** olarak yeniden adlandırılmıştır (aşağıdaki ilgili tablo tanımlarında güncellenmiştir). API seviyesinde `/api/v1/stocks/...` endpoint'leri Faz 1-2 kapsamında (sadece hisse senedi) korunur; `instrument_type=fund` desteği eklendiğinde `/api/v1/instruments/...` endpoint'i eklenecektir (bkz. Belge 09).

### 3.4 `sectors`
| Kolon | Tip |
|---|---|
| id | UUID PK |
| name | VARCHAR |

### 3.5 `price_history`
| Kolon | Tip | Açıklama |
|---|---|---|
| id | BIGSERIAL PK | |
| instrument_id | UUID FK → instruments.id | **[REVİZYON]** eski adı `stock_id` |
| trade_date | DATE | |
| open / high / low / close | NUMERIC(18,4) | |
| volume | BIGINT | |
| source | VARCHAR | Hangi collector kaynağından geldiği |
| created_at | TIMESTAMP | |

- **Unique constraint**: (`instrument_id`, `trade_date`) — idempotent upsert için.
- **Index**: (`instrument_id`, `trade_date DESC`) sorgu performansı için. **[REVİZYON]** FK kolonlarının hepsinde (bu tablo dahil tüm tablolarda) index bulunması bu belgede madde 5'te açıkça zorunlu kılınmıştır — önceki sürümde bu örtük bırakılmıştı.

### 3.6 `fundamentals`
| Kolon | Tip | Açıklama |
|---|---|---|
| id | BIGSERIAL PK | |
| instrument_id | UUID FK → instruments.id | **[REVİZYON]** eski adı `stock_id` |
| period | VARCHAR | Örn: 2025-Q4 |
| metric_name | VARCHAR | Örn: net_profit, pe_ratio |
| value | NUMERIC | |
| source | VARCHAR | |

- **[REVİZYON — eksik kısıt düzeltmesi]** **Unique constraint**: (`instrument_id`, `period`, `metric_name`) — önceki sürümde bu kısıt tanımlanmamıştı; bu eksiklik aynı dönem/metrik için yinelenen (duplicate) kayıtların birikmesine yol açabilirdi (collector'ın idempotency ilkesiyle de çelişirdi).
- **Not (EAV deseni üzerine)**: Bu tablo bilinçli olarak Entity-Attribute-Value (EAV) desenini kullanır (metrik başına satır) çünkü finansal metrik seti zamanla genişleyebilir (yeni oran/kalem eklemek migration gerektirmez). Trade-off: tip güvenliği zayıflar, sorgular `metric_name` üzerinde filtreleme gerektirir. Sabit ve sık sorgulanan birkaç metrik (örn. `pe_ratio`, `market_cap`) için ileride `instruments` üzerinde denormalize edilmiş "özet" kolonlar (materialized view veya cache) eklenmesi performans optimizasyonu olarak değerlendirilebilir (Faz 8+).

### 3.6.1 `raw_text_items` — **[REVİZYON — Denetim Belgesi 12, yeni tablo]**

Haber, KAP bildirimi ve sosyal medya gönderileri gibi **yapısal olmayan (metin) veri** için, sayısal tablolardan (`price_history`, `fundamentals`) ayrı bir tablo:

| Kolon | Tip | Açıklama |
|---|---|---|
| id | UUID PK | |
| instrument_id | UUID FK NULL → instruments.id | Belirli bir enstrümanla ilişkiliyse; genel piyasa haberiyse NULL |
| source_type | ENUM(kap, news, social_media) | |
| source_name | VARCHAR | Örn: "Anadolu Ajansı", "KAP", "X" |
| published_at | TIMESTAMP | |
| raw_content | TEXT | Ham metin |
| language | VARCHAR | |
| processed_at | TIMESTAMP NULL | NLP pipeline tarafından işlenip feature'a dönüştürüldüğü an |
| created_at | TIMESTAMP | |

- **Index**: (`instrument_id`, `published_at DESC`), (`source_type`, `published_at DESC`).
- Bu tablodan üretilen sentiment/embedding feature'ları `ai_engine/features/text/` katmanında hesaplanır ve ayrı bir feature cache'inde saklanır (bkz. Belge 04, madde 13.2); ham metin asla doğrudan model girdisi olarak kullanılmaz.

### 3.7 `feature_sets`
| Kolon | Tip | Açıklama |
|---|---|---|
| id | UUID PK | |
| version | VARCHAR UNIQUE | |
| description | TEXT | |
| feature_list | JSONB | Hangi feature'ların dahil olduğu |
| created_at | TIMESTAMP | |

### 3.8 `model_registry`
| Kolon | Tip | Açıklama |
|---|---|---|
| id | UUID PK | |
| model_name | VARCHAR | |
| algorithm | VARCHAR | xgboost / lightgbm / sklearn_* |
| feature_set_id | UUID FK → feature_sets.id | |
| training_data_start / end | DATE | |
| metrics | JSONB | AUC, Brier score, vb. |
| artifact_path | VARCHAR | Model dosyasının konumu |
| status | ENUM(staging, production, archived) | |
| created_at | TIMESTAMP | |

### 3.9 `model_predictions`
| Kolon | Tip | Açıklama |
|---|---|---|
| id | BIGSERIAL PK | |
| model_id | UUID FK → model_registry.id | |
| instrument_id | UUID FK → instruments.id | **[REVİZYON]** eski adı `stock_id` |
| prediction_date | DATE | Tahminin üretildiği gün |
| target_horizon_days | INT | Örn: 5, 10, 20 gün |
| probability | NUMERIC(5,4) | 0–1 arası olasılık |
| direction | ENUM(up, down, neutral) | |
| confidence_interval | JSONB | Alt/üst sınır |

- **Unique**: (`model_id`, `instrument_id`, `prediction_date`, `target_horizon_days`)
- **Not (redundancy)**: `direction` alanı teknik olarak `probability > 0.5` üzerinden türetilebilir; yine de sorgu/gösterim performansı ve olası çok-sınıflı (multi-class, örn. up/down/neutral eşik bantları) modellere geçiş esnekliği için ayrı bir kolon olarak **bilinçli şekilde** tutulmaktadır (denormalize edilmiş, hesaplanan alan). Bu, uygulamanın yazma yolunda (application katmanında) tutarlılığı garanti etmesini gerektirir.

### 3.10 `collection_runs`
| Kolon | Tip | Açıklama |
|---|---|---|
| id | UUID PK | |
| source_name | VARCHAR | |
| started_at / finished_at | TIMESTAMP | |
| status | ENUM(success, partial, failed) | |
| records_processed | INT | |
| error_summary | JSONB NULL | |

### 3.11 `job_execution_log`
| Kolon | Tip | Açıklama |
|---|---|---|
| id | UUID PK | |
| job_name | VARCHAR | |
| started_at / finished_at | TIMESTAMP | |
| status | ENUM(success, failed, running) | |
| detail | JSONB NULL | |

### 3.12 `reports`
| Kolon | Tip | Açıklama |
|---|---|---|
| id | UUID PK | |
| instrument_id | UUID FK NULL | **[REVİZYON]** eski adı `stock_id`; genel piyasa raporuysa NULL |
| report_type | VARCHAR | Örn: daily_summary, instrument_deep_dive |
| generated_at | TIMESTAMP | |
| content | JSONB | Yapılandırılmış rapor içeriği |

## 4. İlişki Diyagramı (Basitleştirilmiş) — **[REVİZYON — Denetim Belgesi 12]**

```
users ──< refresh_tokens
users ──< subscriptions                (ileriye dönük, madde 3.1)

sectors ──< stock_details
instruments ──1:1── stock_details      (instrument_type = stock)
instruments ──1:1── fund_details       (instrument_type = fund, TEFAS)

instruments ──< price_history
instruments ──< fundamentals
instruments ──< raw_text_items          (haber / KAP / sosyal medya)
instruments ──< model_predictions >── model_registry ── feature_sets
instruments ──< reports
```

## 5. İndeksleme Stratejisi

- Zaman serisi sorgularının en sık kullanılan filtresi (`instrument_id + tarih aralığı`) için composite index'ler.
- `model_predictions` üzerinde `(instrument_id, prediction_date DESC)` sorgu hızlandırıcı index.
- Metin arama gereken alanlarda (`instruments.name`) trigram/GIN index değerlendirilebilir (Faz 2+).
- **[REVİZYON — Denetim Belgesi 12]** **Kural**: Her yabancı anahtar (FK) kolonu üzerinde en az bir index bulunması zorunludur (PostgreSQL, FK'lere otomatik index eklemez). Önceki sürümde bu örtük varsayılıyordu; artık açık bir kural olarak burada belirtilmiştir. Migration review sürecinde (bkz. Belge 11, CI/CD bölümü) bu kural otomatik bir kontrol listesi maddesidir.
- **[REVİZYON]** Birincil anahtar stratejisi netleştirilmiştir: yüksek yazma hacimli, saf ekleme (append-only) tablolar (`price_history`, `fundamentals`, `model_predictions`) performans ve depolama verimliliği için `BIGSERIAL` kullanır; düşük/orta hacimli, dış sistemlerde referans edilmesi muhtemel entity'ler (`users`, `instruments`, `model_registry` vb.) `UUID` kullanır (dağıtık üretim/öngörülemez ID çakışmasını önlemek ve API'de iç sıra numarasını sızdırmamak için). Bu, önceki sürümde açıklanmayan ama kasıtlı olan bir tutarsızlık gibi görünen karara **gerekçe** kazandırır.

## 6. Migration Stratejisi

- Tüm şema değişiklikleri **Alembic** migration dosyaları ile yapılır; doğrudan DB üzerinde manuel değişiklik yapılmaz.
- Her migration, `upgrade`/`downgrade` fonksiyonlarını eksiksiz içerir.
- Migration dosyaları `database/migrations/versions/` altında tutulur (bkz. Belge 10).

## 7. Veri Saklama ve Arşivleme (İleriye Dönük Not)

- `price_history` gibi hızla büyüyecek tablolar için tarih bazlı partitioning ve eski veri arşivleme stratejisi, veri hacmi belirli bir eşiği geçtiğinde (Faz 3+ önerisi) değerlendirilir.
