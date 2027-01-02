"""Estatística robusta e anti-price-fixer para amostras de anúncios."""

from __future__ import annotations

import math
from collections.abc import Sequence
from dataclasses import dataclass
from datetime import datetime

from poe2loot.models.valuation import Confidence, Tier

#: Versão do modelo de precificação; valuations antigos sem esta versão não são reutilizados do cache.
PRICING_MODEL_VERSION = "7"

#: Acima desta dispersão (faixa p25-p75 / mediana) a amostra é larga demais para confiança média.
MEDIUM_MAX_DISPERSION = 1.0

#: Na estratégia `balanced` com força dos mods, o peso do caminho p25→mediana é proporcional ao
#: rank suavizado (`BALANCED_P25_WEIGHT * rank`, no máximo o peso clássico de 25%).
BALANCED_P25_WEIGHT = 0.25
STRENGTH_RANK_PRIOR = 1.0


@dataclass(frozen=True)
class PriceSample:
    """Amostra mínima para o cálculo (preço já convertido para Exalted)."""

    price_ex: float
    seller: str | None = None
    indexed_at: datetime | None = None
    listing_id: str | None = None


@dataclass(frozen=True)
class RobustSummary:
    median_ex: float
    p25_ex: float
    p75_ex: float
    min_ex: float
    max_ex: float
    n: int
    raw_n: int
    raw_median_ex: float
    dispersion: float


@dataclass(frozen=True)
class CleanResult:
    summary: RobustSummary | None
    kept: list[PriceSample]
    excluded: list[tuple[PriceSample, str]]
    notes: list[str]


def percentile(sorted_values: Sequence[float], p: float) -> float:
    """Percentil com interpolação linear (p em 0..100); `sorted_values` deve estar ordenado."""
    if not sorted_values:
        raise ValueError("percentil de sequência vazia")
    if len(sorted_values) == 1:
        return float(sorted_values[0])
    position = (len(sorted_values) - 1) * (p / 100.0)
    lower = math.floor(position)
    upper = math.ceil(position)
    if lower == upper:
        return float(sorted_values[lower])
    fraction = position - lower
    return float(sorted_values[lower] + (sorted_values[upper] - sorted_values[lower]) * fraction)


def median(values: Sequence[float]) -> float:
    return percentile(sorted(values), 50.0)


def summarize_prices(
    samples: Sequence[PriceSample],
    *,
    now: datetime,
    min_samples: int = 5,
    max_listing_age_days: int = 5,
    floor_ratio: float = 0.02,
    iqr_factor: float = 1.5,
) -> CleanResult:
    """Limpa amostras (vendedor duplicado, idade, piso anti-fixer, IQR) e resume."""
    excluded: list[tuple[PriceSample, str]] = []
    notes: list[str] = []

    valid: list[PriceSample] = []
    for sample in samples:
        if not math.isfinite(sample.price_ex) or sample.price_ex <= 0:
            excluded.append((sample, "invalid_price"))
        else:
            valid.append(sample)
    if not valid:
        return CleanResult(None, [], excluded, notes)

    # 1) Colapso por vendedor: mantém o anúncio mais barato de cada conta.
    cheapest_by_seller: dict[str, PriceSample] = {}
    collapsed: list[PriceSample] = []
    for sample in sorted(valid, key=lambda item: item.price_ex):
        seller = (sample.seller or "").strip()
        if seller:
            if seller in cheapest_by_seller:
                excluded.append((sample, "duplicate_seller"))
                continue
            cheapest_by_seller[seller] = sample
        collapsed.append(sample)

    # 2) Filtro de idade: só descarta antigos se houver amostra recente suficiente.
    def age_days(sample: PriceSample) -> float | None:
        if sample.indexed_at is None:
            return None
        return (now - sample.indexed_at).total_seconds() / 86400.0

    recent = [sample for sample in collapsed if (days := age_days(sample)) is None or days <= max_listing_age_days]
    if len(recent) >= min_samples:
        for sample in collapsed:
            days = age_days(sample)
            if days is not None and days > max_listing_age_days:
                excluded.append((sample, "too_old"))
        phase = recent
    else:
        notes.append("amostra recente insuficiente; anúncios antigos foram mantidos")
        phase = collapsed

    # 3) Piso anti-price-fixer: descarta anúncios abaixo de floor_ratio * p25 da amostra.
    #    Ancorar no p25 (e não na mediana) evita descartar anúncios baratos legítimos quando
    #    a mediana está inflada por pedidos altos de itens melhores (ex.: 1 Ex num mercado de 1-2 chaos).
    phase_prices = sorted(sample.price_ex for sample in phase)
    raw_median = median(phase_prices)
    floor = percentile(phase_prices, 25.0) * floor_ratio
    after_floor = [sample for sample in phase if sample.price_ex >= floor]
    for sample in phase:
        if sample.price_ex < floor:
            excluded.append((sample, "below_floor"))
    if not after_floor:
        return CleanResult(None, [], excluded, [*notes, "todas as amostras abaixo do piso anti-price-fixer"])

    # 4) Outliers por IQR (quando há dispersão; IQR == 0 mantém tudo).
    sorted_values = sorted(sample.price_ex for sample in after_floor)
    q1 = percentile(sorted_values, 25.0)
    q3 = percentile(sorted_values, 75.0)
    iqr = q3 - q1
    if iqr > 0:
        low_fence = q1 - iqr_factor * iqr
        high_fence = q3 + iqr_factor * iqr
        kept: list[PriceSample] = []
        for sample in after_floor:
            if sample.price_ex < low_fence:
                excluded.append((sample, "outlier_low"))
            elif sample.price_ex > high_fence:
                excluded.append((sample, "outlier_high"))
            else:
                kept.append(sample)
    else:
        kept = list(after_floor)
    if not kept:
        return CleanResult(None, [], excluded, [*notes, "todas as amostras restantes eram outliers"])

    kept_sorted = sorted(sample.price_ex for sample in kept)
    final_median = percentile(kept_sorted, 50.0)
    p25 = percentile(kept_sorted, 25.0)
    p75 = percentile(kept_sorted, 75.0)
    summary = RobustSummary(
        median_ex=round(final_median, 4),
        p25_ex=round(p25, 4),
        p75_ex=round(p75, 4),
        min_ex=round(kept_sorted[0], 4),
        max_ex=round(kept_sorted[-1], 4),
        n=len(kept),
        raw_n=len(valid),
        raw_median_ex=round(raw_median, 4),
        dispersion=round((p75 - p25) / final_median, 4) if final_median > 0 else 0.0,
    )
    return CleanResult(summary, kept, excluded, notes)


def confidence_from_summary(summary: RobustSummary | None, *, min_samples: int = 5) -> Confidence:
    if summary is None or summary.n < min_samples:
        return Confidence.LOW
    if summary.dispersion > MEDIUM_MAX_DISPERSION:
        return Confidence.LOW
    if summary.n >= 2 * min_samples and summary.dispersion <= 0.5:
        return Confidence.HIGH
    return Confidence.MEDIUM


def choose_price(summary: RobustSummary, strategy: str) -> float:
    """Preço sugerido por estratégia (fallback sem força dos mods dos comparáveis).

    - `balanced` (padrão): preço para vender = `p25 + 25% * (mediana - p25)`.
      A mediana é o preço pedido típico (anúncios parados incluem asks otimistas);
      começar no piso da faixa e subir pouco coloca o anúncio à frente da concorrência
      sem cair no menor anúncio isolado (que pode ser isca/baixa).
    - `quick_sale`: p25 (venda mais rápida).
    - `patient`: p75 (espera um comprador menos sensível a preço).
    """
    if strategy == "quick_sale":
        return summary.p25_ex
    if strategy == "patient":
        return summary.p75_ex
    price = summary.p25_ex + BALANCED_P25_WEIGHT * (summary.median_ex - summary.p25_ex)
    return round(price, 4)


def choose_price_ranked(
    priced_scores: Sequence[tuple[float, float]],
    item_score: float,
    *,
    strategy: str = "balanced",
) -> tuple[float, float] | None:
    """Preço `balanced` ajustado pela posição do item na força dos comparáveis.

    `priced_scores` são pares (preço_em_ex, força_de_mods_do_anúncio) da amostra limpa.
    A busca por raros exige "pelo menos" os mods do item; os comparáveis podem ser mais
    fortes/mais caros que o item. O preço parte do p25 e sobe até 25% do caminho até a
    mediana, proporcionalmente ao rank de força suavizado (`BALANCED_P25_WEIGHT * rank`):
    item mais fraco que a amostra fica no p25; item forte chega ao clássico
    `p25 + 25% * (mediana - p25)`. O preço fica sempre dentro de [p25, mediana] ⊆ [p25, p75],
    então nunca contradiz a faixa exibida nem herda o topo de preços de anúncios melhores.
    Devolve (preço, percentil_de_força) ou None para fallback.
    """
    if strategy != "balanced" or not priced_scores:
        return None
    scores = [score for _, score in priced_scores]
    below = sum(1 for score in scores if score < item_score)
    equal = sum(1 for score in scores if score == item_score)
    rank = (below + 0.5 * equal + 0.5 * STRENGTH_RANK_PRIOR) / (len(scores) + STRENGTH_RANK_PRIOR)
    prices = sorted(price for price, _ in priced_scores)
    p25 = percentile(prices, 25.0)
    median = percentile(prices, 50.0)
    weight = BALANCED_P25_WEIGHT * rank
    price = p25 + weight * (median - p25)
    return round(price, 4), round(rank, 4)


def classify_tier(price_ex: float, *, junk_below_exalted: float, high_threshold_exalted: float) -> Tier:
    if price_ex < junk_below_exalted:
        return Tier.JUNK
    if price_ex >= high_threshold_exalted:
        return Tier.HIGH
    return Tier.MEDIUM
