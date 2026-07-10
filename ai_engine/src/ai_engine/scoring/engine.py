"""AI Scoring Engine — her enstrüman için istatistiksel bileşen skorları üretir.

Bkz. Faz 3 istek listesi (madde 6). Tüm skorlar 0-100 aralığında, geçmiş
veriye dayalı istatistiksel göstergelerdir; hiçbiri "al/sat" tavsiyesi
değildir (bkz. Belge 01, madde 1). Skorlar; teknik gösterge değerlerinin
(features) ve keşfedilen örüntülerin (patterns) ağırlıklı/normalize edilmiş
birleşimidir.
"""

from __future__ import annotations

import math
from dataclasses import dataclass, field

import pandas as pd

from ai_engine.patterns.discovery import PatternResult

#: compute_ai_score için varsayılan bileşen ağırlıkları (toplamı 1.0).
DEFAULT_WEIGHTS: dict[str, float] = {
    "trend_score": 0.30,
    "volume_score": 0.20,
    "pattern_score": 0.30,
    "fresh_money_score": 0.20,
}


def _clip(value: float, low: float = 0.0, high: float = 100.0) -> float:
    return max(low, min(high, value))


@dataclass(slots=True)
class ScoreResult:
    """Bir enstrüman için üretilen tüm skorların birleşik sonucu."""

    ai_score: float
    confidence_score: float
    risk_score: float
    fresh_money_score: float
    trend_score: float
    volume_score: float
    pattern_score: float
    component_weights: dict[str, float] = field(default_factory=dict)
    matched_pattern_count: int = 0


class AIScoringEngine:
    """Feature ve pattern çıktılarından 0-100 aralığında bileşen skorları üretir."""

    def __init__(self, *, weights: dict[str, float] | None = None) -> None:
        self._weights = weights or dict(DEFAULT_WEIGHTS)
        weight_sum = sum(self._weights.values())
        if not math.isclose(weight_sum, 1.0, abs_tol=1e-6):
            raise ValueError(f"Ağırlıkların toplamı 1.0 olmalıdır, bulunan: {weight_sum}")

    def trend_score(self, features: pd.DataFrame) -> float:
        """EMA hizalanması + ADX + trend gücüne dayalı trend skoru (0-100).

        100'e yakın: güçlü, hizalı yükseliş trendi (close > EMA20 > EMA50 >
        EMA100 > EMA200, yüksek ADX). 0'a yakın: güçlü düşüş trendi.
        50: belirgin bir trend yok / karışık sinyal.
        """
        last = features.iloc[-1]
        close = last["close"]

        checks = [
            close > last["ema_20"],
            last["ema_20"] > last["ema_50"],
            last["ema_50"] > last["ema_100"],
            last["ema_100"] > last["ema_200"],
        ]
        valid_checks = [c for c in checks if not pd.isna(c)]
        alignment_score = (
            (sum(bool(c) for c in valid_checks) / len(valid_checks) * 100) if valid_checks else 50.0
        )

        adx = last.get("adx_14", 0.0)
        adx = 0.0 if pd.isna(adx) else adx
        adx_component = _clip(adx / 50 * 100)

        trend_strength = last.get("trend_strength_20", 0.0)
        trend_strength = 0.0 if pd.isna(trend_strength) else trend_strength
        strength_component = _clip(50 + trend_strength * 10)

        return round(0.5 * alignment_score + 0.25 * adx_component + 0.25 * strength_component, 2)

    def volume_score(self, features: pd.DataFrame) -> float:
        """Göreceli hacim + OBV eğilimine dayalı hacim skoru (0-100)."""
        last = features.iloc[-1]

        rel_vol = last.get("relative_volume_20", 1.0)
        rel_vol = 1.0 if pd.isna(rel_vol) or rel_vol <= 0 else rel_vol
        # log2 ölçeklendirme: rel_vol=1 (ortalama hacim) -> 50, rel_vol=2 -> 75, rel_vol=4 -> 100
        volume_component = _clip(50 + 25 * math.log2(rel_vol))

        obv_series = features["obv"].dropna()
        if len(obv_series) >= 20:
            obv_change = obv_series.iloc[-1] - obv_series.iloc[-20]
            obv_std = obv_series.diff().std()
            obv_z = (
                0.0
                if not obv_std or pd.isna(obv_std) or obv_std == 0
                else obv_change / (obv_std * math.sqrt(20))
            )
            obv_component = _clip(50 + obv_z * 15)
        else:
            obv_component = 50.0

        return round(0.6 * volume_component + 0.4 * obv_component, 2)

    def fresh_money_score(self, features: pd.DataFrame) -> float:
        """ "Yeni Para Girişi" metriğine dayalı skor (0-100)."""
        last = features.iloc[-1]
        raw = last.get("fresh_money_inflow_5", 0.0)
        raw = 0.0 if pd.isna(raw) else raw
        # raw tipik olarak [-100, +100] bandında salınır (rel_vol * getiri%);
        # sigmoid ile 0-100'e sıkıştırılır.
        return round(100 / (1 + math.exp(-raw / 20)), 2)

    def risk_score(self, features: pd.DataFrame) -> float:
        """Volatilite + ATR/fiyat oranı + gap büyüklüğüne dayalı risk skoru (0-100).

        Yüksek değer = yüksek risk (oynaklık). Bu bir "kaçının" tavsiyesi
        değildir; yalnızca geçmiş oynaklığın istatistiksel bir ölçüsüdür.
        """
        last = features.iloc[-1]

        volatility = last.get("volatility_20", 0.0)
        volatility = 0.0 if pd.isna(volatility) else volatility
        # Yıllıklaştırılmış volatilite tipik olarak %20-%80 bandında; %50 -> 50 puan.
        volatility_component = _clip(volatility * 100)

        atr = last.get("atr_14", 0.0)
        close = last.get("close", 1.0) or 1.0
        atr = 0.0 if pd.isna(atr) else atr
        atr_pct = (atr / close * 100) if close else 0.0
        # ATR/fiyat oranı tipik olarak %1-%5 bandında; %5 -> 100 puan.
        atr_component = _clip(atr_pct * 20)

        gap = last.get("gap_pct", 0.0)
        gap = 0.0 if pd.isna(gap) else abs(gap)
        gap_component = _clip(gap * 20)

        return round(0.5 * volatility_component + 0.3 * atr_component + 0.2 * gap_component, 2)

    def pattern_score(self, matched_patterns: list[PatternResult]) -> float:
        """Eşleşen örüntülerin lift-ağırlıklı ortalama precision'ına dayalı skor (0-100)."""
        if not matched_patterns:
            return 50.0  # nötr: hiçbir örüntü eşleşmedi

        total_weight = sum(max(p.lift, 0.01) for p in matched_patterns)
        weighted_precision = (
            sum(p.precision * max(p.lift, 0.01) for p in matched_patterns) / total_weight
        )
        return round(_clip(weighted_precision * 100), 2)

    def confidence_score(self, matched_patterns: list[PatternResult]) -> float:
        """Eşleşen örüntülerin istatistiksel güvenilirliğine dayalı güven skoru (0-100).

        Bileşenler: örneklem büyüklüğü yeterliliği, p-value anlamlılığı,
        Wilson güven aralığının darlığı (dar aralık = yüksek güven).
        """
        if not matched_patterns:
            return 0.0

        scores: list[float] = []
        for p in matched_patterns:
            sample_component = _clip(math.log10(max(p.sample_size, 1)) / 3 * 100)  # n=1000 -> 100
            significance_component = _clip((1 - min(p.p_value, 1.0)) * 100)
            ci_width = p.wilson_upper - p.wilson_lower
            ci_component = _clip((1 - ci_width) * 100)
            scores.append(
                0.4 * sample_component + 0.35 * significance_component + 0.25 * ci_component
            )

        return round(sum(scores) / len(scores), 2)

    def compute_ai_score(self, component_scores: dict[str, float], *, risk_score: float) -> float:
        """Bileşen skorlarının ağırlıklı ortalaması, risk skoruyla hafifçe ayarlanır.

        Risk ayarı: yüksek risk, nihai skoru **küçük** bir katsayıyla aşağı
        çeker (yatırım tavsiyesi değil — yalnızca "yüksek oynaklık ortamında
        istatistiksel güven daha temkinli yorumlanmalı" ilkesini yansıtır).
        """
        weighted_sum = sum(
            component_scores.get(name, 50.0) * weight for name, weight in self._weights.items()
        )
        risk_adjustment = 1 - (risk_score / 100) * 0.15  # en fazla %15 aşağı çekme
        return round(_clip(weighted_sum * risk_adjustment), 2)

    def score_instrument(
        self, features: pd.DataFrame, matched_patterns: list[PatternResult]
    ) -> ScoreResult:
        """Bir enstrüman için tüm skorları hesaplayıp tek bir ``ScoreResult`` döner."""
        trend = self.trend_score(features)
        volume = self.volume_score(features)
        fresh_money = self.fresh_money_score(features)
        pattern = self.pattern_score(matched_patterns)
        risk = self.risk_score(features)
        confidence = self.confidence_score(matched_patterns)

        ai_score = self.compute_ai_score(
            {
                "trend_score": trend,
                "volume_score": volume,
                "pattern_score": pattern,
                "fresh_money_score": fresh_money,
            },
            risk_score=risk,
        )

        return ScoreResult(
            ai_score=ai_score,
            confidence_score=confidence,
            risk_score=risk,
            fresh_money_score=fresh_money,
            trend_score=trend,
            volume_score=volume,
            pattern_score=pattern,
            component_weights=dict(self._weights),
            matched_pattern_count=len(matched_patterns),
        )


__all__ = ["ScoreResult", "AIScoringEngine", "DEFAULT_WEIGHTS"]
