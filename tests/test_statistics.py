from __future__ import annotations

from datetime import UTC, datetime, timedelta

import pytest

from poe2loot.models.valuation import Confidence, Tier
from poe2loot.pricing.statistics import (
    PriceSample,
    RobustSummary,
    choose_price,
    choose_price_ranked,
    classify_tier,
    confidence_from_summary,
    percentile,
    summarize_prices,
)

NOW = datetime(2026, 12, 26, 12, 0, tzinfo=UTC)


def _sample(price: float, seller: str | None = None, *, age_days: float | None = 0.0) -> PriceSample:
    indexed = NOW - timedelta(days=age_days) if age_days is not None else None
    return PriceSample(price_ex=price, seller=seller, indexed_at=indexed)


def test_percentile_linear_interpolation() -> None:
    values = [1.0, 2.0, 3.0, 4.0]
    assert percentile(values, 25) == pytest.approx(1.75)
    assert percentile(values, 50) == pytest.approx(2.5)
    assert percentile(values, 75) == pytest.approx(3.25)
    assert percentile([7.0], 90) == 7.0
    with pytest.raises(ValueError):
        percentile([], 50)


def test_clean_drops_price_fixers_and_outliers() -> None:
    samples = [_sample(price, f"seller-{price}") for price in (8, 9, 10, 11, 12, 100, 1)]
    result = summarize_prices(samples, now=NOW)
    assert result.summary is not None
    summary = result.summary
    assert summary.median_ex == 10.0
    assert summary.p25_ex == 9.0
    assert summary.p75_ex == 11.0
    assert summary.n == 5
    assert summary.raw_n == 7
    assert summary.raw_median_ex == 10.0
    assert summary.dispersion == pytest.approx(0.2)
    reasons = {sample.price_ex: reason for sample, reason in result.excluded}
    assert reasons == {1.0: "outlier_low", 100.0: "outlier_high"}
    assert sorted(sample.price_ex for sample in result.kept) == [8.0, 9.0, 10.0, 11.0, 12.0]


def test_duplicate_sellers_are_collapsed_to_cheapest() -> None:
    samples = [
        _sample(10, "A"),
        _sample(11, "A"),
        _sample(12, "B"),
        _sample(13, "C"),
        _sample(14, "D"),
        _sample(15, "E"),
    ]
    result = summarize_prices(samples, now=NOW)
    assert result.summary is not None
    assert result.summary.n == 5
    assert [sample.price_ex for sample, reason in result.excluded if reason == "duplicate_seller"] == [11.0]
    assert result.summary.median_ex == pytest.approx(13.0)


def test_old_listings_dropped_only_with_enough_recent() -> None:
    recent = [_sample(price, f"r{price}", age_days=1.0) for price in (10, 11, 12, 13, 14)]
    old = [_sample(price, f"o{price}", age_days=10.0) for price in (40, 50)]
    result = summarize_prices(recent + old, now=NOW, max_listing_age_days=7)
    assert result.summary is not None
    assert {reason for _, reason in result.excluded} == {"too_old"}
    assert result.summary.n == 5

    few_recent = recent[:3]
    result2 = summarize_prices(few_recent + old, now=NOW, min_samples=5, max_listing_age_days=7)
    assert result2.summary is not None
    assert not any(reason == "too_old" for _, reason in result2.excluded)
    assert any("antigos foram mantidos" in note for note in result2.notes)


def test_invalid_samples_and_empty_results() -> None:
    result = summarize_prices([_sample(0.0), _sample(float("nan")), _sample(-5.0)], now=NOW)
    assert result.summary is None
    assert {reason for _, reason in result.excluded} == {"invalid_price"}
    empty = summarize_prices([], now=NOW)
    assert empty.summary is None and empty.kept == []


def test_equal_prices_with_zero_iqr_keep_everything() -> None:
    samples = [_sample(5.0, f"s{i}") for i in range(6)]
    result = summarize_prices(samples, now=NOW)
    assert result.summary is not None
    assert result.summary.n == 6
    assert result.summary.median_ex == 5.0
    assert result.excluded == []


def test_confidence_levels() -> None:
    def summary(n: int, dispersion: float) -> RobustSummary:
        return RobustSummary(
            median_ex=10.0,
            p25_ex=10.0 - dispersion * 5,
            p75_ex=10.0 + dispersion * 5,
            min_ex=1.0,
            max_ex=30.0,
            n=n,
            raw_n=n,
            raw_median_ex=10.0,
            dispersion=dispersion,
        )

    assert confidence_from_summary(None) == Confidence.LOW
    assert confidence_from_summary(summary(4, 0.1)) == Confidence.LOW
    assert confidence_from_summary(summary(5, 0.1)) == Confidence.MEDIUM
    assert confidence_from_summary(summary(10, 0.6)) == Confidence.MEDIUM
    assert confidence_from_summary(summary(10, 0.5)) == Confidence.HIGH
    assert confidence_from_summary(summary(12, 0.2)) == Confidence.HIGH
    assert confidence_from_summary(summary(5, 1.01)) == Confidence.LOW
    assert confidence_from_summary(summary(12, 3.3)) == Confidence.LOW


def test_low_price_market_keeps_cheap_asks_and_flags_wide_dispersion() -> None:
    prices = [1.0, 1.0, 3.0, 5.0, 10.0, 21.8, 43.6, 109.0, 379.0, 379.0, 654.0]
    samples = [_sample(price, f"s{i}") for i, price in enumerate(prices)]
    result = summarize_prices(samples, now=NOW)
    assert result.summary is not None
    reasons = [reason for _, reason in result.excluded]
    assert "below_floor" not in reasons
    assert reasons == ["outlier_high"]
    assert result.summary.p25_ex == pytest.approx(3.5)
    assert result.summary.median_ex == pytest.approx(15.9)
    assert choose_price(result.summary, "balanced") == pytest.approx(6.6)
    assert confidence_from_summary(result.summary) == Confidence.LOW


def test_floor_is_anchored_to_lower_quartile_not_inflated_median() -> None:
    # Mediana 150 (inflada por pedidos altos) e p25 25,75: o piso de 2% do p25 (0,52)
    # mantém os anúncios baratos legítimos de 1 Ex; o piso antigo (2% da mediana = 3) os descartava.
    samples = [_sample(price, f"s{i}") for i, price in enumerate((1.0, 1.0, 100.0, 200.0, 300.0, 400.0))]
    result = summarize_prices(samples, now=NOW)
    assert result.summary is not None
    assert result.summary.n == 6
    assert not any(reason == "below_floor" for _, reason in result.excluded)
    assert [sample.price_ex for sample in result.kept].count(1.0) == 2


def test_choose_price_ranked_uses_item_strength_percentile() -> None:
    priced = [(1.0, 30.0), (20.0, 24.0), (30.0, 22.0), (40.0, 18.0), (100.0, 10.0)]
    weakest = choose_price_ranked(priced, 5.0)
    # p25=20, mediana=30; item mais fraco (rank 0,0833) sobe só ~2% do caminho até a mediana.
    assert weakest == (20.2083, 0.0833)
    strongest = choose_price_ranked(priced, 50.0)
    assert strongest == (22.2917, 0.9167)  # quase o clássico p25 + 25% até a mediana (22,5)
    middle = choose_price_ranked(priced, 22.0)
    assert middle == (21.25, 0.5)  # rank 0,5 → p25 + 12,5% até a mediana
    assert choose_price_ranked(priced, 22.0, strategy="quick_sale") is None
    assert choose_price_ranked([], 22.0) is None


def test_choose_price_strategies() -> None:
    summary = RobustSummary(
        median_ex=10.0,
        p25_ex=8.0,
        p75_ex=13.0,
        min_ex=7.0,
        max_ex=15.0,
        n=8,
        raw_n=8,
        raw_median_ex=10.0,
        dispersion=0.5,
    )
    # balanced = preco para vender: p25 + 25% do caminho ate a mediana (nunca acima dela)
    assert choose_price(summary, "balanced") == 8.5
    assert choose_price(summary, "quick_sale") == 8.0
    assert choose_price(summary, "patient") == 13.0
    tight = RobustSummary(
        median_ex=10.0,
        p25_ex=9.8,
        p75_ex=10.2,
        min_ex=9.5,
        max_ex=10.5,
        n=10,
        raw_n=10,
        raw_median_ex=10.0,
        dispersion=0.04,
    )
    assert choose_price(tight, "balanced") == pytest.approx(9.85)  # mercado apertado fica perto da mediana


def test_classify_tier_thresholds() -> None:
    kwargs = {"junk_below_exalted": 10.0, "high_threshold_exalted": 100.0}
    assert classify_tier(9.99, **kwargs) == Tier.JUNK
    assert classify_tier(10.0, **kwargs) == Tier.MEDIUM
    assert classify_tier(99.99, **kwargs) == Tier.MEDIUM
    assert classify_tier(100.0, **kwargs) == Tier.HIGH
