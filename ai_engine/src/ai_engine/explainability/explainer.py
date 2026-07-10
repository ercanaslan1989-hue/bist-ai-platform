"""Explainability Engine — skorlar için otomatik, insan tarafından okunabilir açıklama üretir.

Bkz. Faz 3 istek listesi (madde 7). Üretilen açıklamalar yalnızca geçmiş
istatistiksel gözlemleri anlatır; hiçbir "al/sat" ifadesi içermez (bkz.
Belge 01, madde 1). Her açıklama otomatik olarak bir yasal uyarı ile
sonlanır.
"""

from __future__ import annotations

from dataclasses import dataclass

import pandas as pd

from ai_engine.patterns.discovery import PatternResult
from ai_engine.scoring.engine import ScoreResult

DISCLAIMER = (
    "Bu içerik geçmiş veriye dayalı istatistiksel bir analizdir; " "yatırım tavsiyesi değildir."
)


@dataclass(frozen=True, slots=True)
class ExplanationBullet:
    """Tek bir açıklama maddesi + onu üreten ham değer(ler)."""

    text: str
    category: str  # "volume" | "momentum" | "trend" | "pattern" | "risk"


def _rsi_bullet(rsi_value: float) -> ExplanationBullet | None:
    if pd.isna(rsi_value):
        return None
    if rsi_value <= 30:
        return ExplanationBullet(
            f"RSI {rsi_value:.0f} seviyesinde (aşırı satım bölgesi).", "momentum"
        )
    if rsi_value >= 70:
        return ExplanationBullet(
            f"RSI {rsi_value:.0f} seviyesinde (aşırı alım bölgesi).", "momentum"
        )
    return ExplanationBullet(f"RSI {rsi_value:.0f} seviyesinde.", "momentum")


def _volume_bullet(relative_volume: float) -> ExplanationBullet | None:
    if pd.isna(relative_volume) or relative_volume <= 1.05:
        return None
    pct_increase = (relative_volume - 1) * 100
    return ExplanationBullet(
        f"Güncel hacim, son 20 günlük ortalamanın %{pct_increase:.0f} üzerinde.", "volume"
    )


def _macd_crossover_bullet(macd_histogram: pd.Series) -> ExplanationBullet | None:
    """Son 3 günde histogramın negatiften pozitife (veya tersi) geçip
    geçmediğini kontrol eder (kesişim tespiti)."""
    recent = macd_histogram.dropna().tail(4)
    if len(recent) < 2:
        return None
    previous, current = recent.iloc[-2], recent.iloc[-1]
    if previous <= 0 < current:
        return ExplanationBullet(
            "MACD, sinyal çizgisinin üzerine yeni pozitif kesişim yaptı.", "trend"
        )
    if previous >= 0 > current:
        return ExplanationBullet(
            "MACD, sinyal çizgisinin altına yeni negatif kesişim yaptı.", "trend"
        )
    return None


def _ema_alignment_bullet(last_row: pd.Series) -> ExplanationBullet | None:
    ema20, ema50 = last_row.get("ema_20"), last_row.get("ema_50")
    if pd.isna(ema20) or pd.isna(ema50):
        return None
    if ema20 > ema50:
        return ExplanationBullet(
            "EMA20, EMA50 üzerine çıktı (kısa vadeli yükseliş eğilimi).", "trend"
        )
    return ExplanationBullet("EMA20, EMA50 altında (kısa vadeli düşüş eğilimi).", "trend")


def _fresh_money_bullet(fresh_money_score: float) -> ExplanationBullet | None:
    if fresh_money_score >= 65:
        return ExplanationBullet("Yeni Para Girişi metriği güçlü pozitif bölgede.", "volume")
    if fresh_money_score <= 35:
        return ExplanationBullet("Yeni Para Girişi metriği zayıf/negatif bölgede.", "volume")
    return None


def _pattern_bullet(pattern: PatternResult) -> ExplanationBullet:
    target_horizon = (
        pattern.target_column.split("_")[1] if "_" in pattern.target_column else "belirli süre"
    )
    return ExplanationBullet(
        f"Son {pattern.sample_size} benzer örneğin %{pattern.precision * 100:.0f}'i "
        f"{target_horizon} içinde hedef yönde hareket etmiştir "
        f"(lift={pattern.lift:.2f}, p={pattern.p_value:.4f}).",
        "pattern",
    )


def _risk_bullet(risk_score: float) -> ExplanationBullet | None:
    if risk_score >= 65:
        return ExplanationBullet("Oynaklık (volatilite) geçmiş ortalamalara göre yüksek.", "risk")
    return None


def generate_bullets(
    features: pd.DataFrame,
    score: ScoreResult,
    matched_patterns: list[PatternResult],
    *,
    max_patterns: int = 2,
) -> list[ExplanationBullet]:
    """Skor ve feature'lardan sıralı bir açıklama maddesi listesi üretir."""
    last_row = features.iloc[-1]
    bullets: list[ExplanationBullet] = []

    for bullet_fn, arg in (
        (_volume_bullet, last_row.get("relative_volume_20")),
        (_rsi_bullet, last_row.get("rsi_14")),
        (_macd_crossover_bullet, features["macd_histogram"]),
        (_ema_alignment_bullet, last_row),
        (_fresh_money_bullet, score.fresh_money_score),
        (_risk_bullet, score.risk_score),
    ):
        bullet = bullet_fn(arg)  # type: ignore[arg-type]
        if bullet is not None:
            bullets.append(bullet)

    top_patterns = sorted(matched_patterns, key=lambda p: p.lift, reverse=True)[:max_patterns]
    bullets.extend(_pattern_bullet(p) for p in top_patterns)

    return bullets


def generate_explanation(
    symbol: str,
    features: pd.DataFrame,
    score: ScoreResult,
    matched_patterns: list[PatternResult],
) -> str:
    """Bir enstrüman için tam, Türkçe, madde madde açıklama metni üretir.

    Örnek çıktı formatı (bkz. Faz 3 istek listesi, madde 7):
        "{symbol} için AI skoru {ai_score:.0f} çünkü:
         - ...
         - ...
         {DISCLAIMER}"
    """
    bullets = generate_bullets(features, score, matched_patterns)

    level = "yüksek" if score.ai_score >= 65 else ("düşük" if score.ai_score <= 35 else "orta")
    header = f"{symbol} için AI skoru {score.ai_score:.0f} ({level}) çünkü:"

    if not bullets:
        body = "- Şu an için belirgin bir istatistiksel örüntü/sinyal tespit edilmedi."
    else:
        body = "\n".join(f"- {b.text}" for b in bullets)

    return f"{header}\n{body}\n\n{DISCLAIMER}"


__all__ = [
    "DISCLAIMER",
    "ExplanationBullet",
    "generate_bullets",
    "generate_explanation",
]
