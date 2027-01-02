"""Pricing Engine ("The Brain"): orquestra estratégias por família e produz Valuation explicável."""

from __future__ import annotations

from collections.abc import Callable, Mapping, Sequence
from dataclasses import asdict, dataclass, field
from datetime import datetime
from typing import Any

from poe2loot.config import AppConfig
from poe2loot.market.currency import suggest_display
from poe2loot.market.http import MarketError
from poe2loot.market.queries import (
    category_for_item,
    commodity_query,
    defence_equipment_filters,
    gem_query,
    rare_like_query,
    tablet_rarity_option,
    type_query,
    unique_query,
    waystone_query,
    weapon_equipment_filters,
)
from poe2loot.market.trade2 import Trade2Client
from poe2loot.models.item import ItemFamily, ParsedItem
from poe2loot.models.market import CurrencySnapshot, Listing, UnknownCurrencyError
from poe2loot.models.valuation import Confidence, PriceQuote, Tier, Valuation
from poe2loot.pricing.queue import BudgetExhausted, RequestBudget
from poe2loot.pricing.scoring import (
    POWER_MOD_KINDS,
    ItemScore,
    score_item,
    score_mod_descriptions,
)
from poe2loot.pricing.statistics import (
    PRICING_MODEL_VERSION,
    PriceSample,
    RobustSummary,
    choose_price,
    choose_price_ranked,
    classify_tier,
    confidence_from_summary,
    summarize_prices,
)
from poe2loot.pricing.strategies import RareAttempt, plan_rare_attempts
from poe2loot.timeutil import utcnow

#: Nomes de moeda (texto do jogo) → chave de taxa no CurrencySnapshot.
CURRENCY_REFERENCE_NAMES: dict[str, str] = {
    "exalted orb": "exalted",
    "divine orb": "divine",
    "chaos orb": "chaos",
}

STRATEGY_LABELS: dict[str, str] = {
    "balanced": "preço para vender (p25 + 25% até a mediana)",
    "quick_sale": "percentil 25 (venda rápida)",
    "patient": "percentil 75 (paciente)",
}


def sample_fetch_ids(ids: Sequence[str], limit: int) -> list[str]:
    """Escolhe até `limit` ids distribuídos ao longo da lista ordenada por preço.

    A busca do Trade2 devolve os ids ordenados do mais barato para o mais caro (até ~50).
    Pegar só os N primeiros (mais baratos) enviesa o preço para baixo em bases populares;
    amostrar de forma espaçada cobre do anúncio mais barato até o mais caro da lista.
    """
    if limit <= 0 or not ids:
        return []
    if len(ids) <= limit:
        return list(ids)
    if limit == 1:
        return [ids[0]]
    step = (len(ids) - 1) / (limit - 1)
    picked: list[str] = []
    seen: set[int] = set()
    for position in range(limit):
        index = round(position * step)
        if index not in seen:
            seen.add(index)
            picked.append(ids[index])
    return picked


@dataclass
class MarketResult:
    query: dict[str, Any]
    relaxation_level: int = 0
    search_id: str | None = None
    trade_url: str | None = None
    summary: RobustSummary | None = None
    quotes: list[PriceQuote] = field(default_factory=list)
    total_listings: int = 0
    listings_fetched: int = 0
    raw_samples: int = 0
    error: str | None = None
    notes: list[str] = field(default_factory=list)
    label: str = ""
    #: Força dos mods de cada anúncio (listing_id → pontuação), usada no preço por ranking de força.
    listing_scores: dict[str, float] = field(default_factory=dict)


class PricingEngine:
    """Precifica um ParsedItem com Trade2 + snapshot cambial, respeitando orçamento e cache."""

    def __init__(
        self,
        *,
        trade2: Trade2Client,
        snapshot: CurrencySnapshot,
        config: AppConfig,
        budget: RequestBudget | None = None,
        scout_prices: Mapping[str, float] | None = None,
        now_fn: Callable[[], datetime] = utcnow,
    ) -> None:
        self._trade2 = trade2
        self._snapshot = snapshot
        self._config = config
        self._pricing = config.pricing
        self._query_cfg = config.market.query
        self._budget = budget or RequestBudget(max_searches=config.market.budget.search_per_session)
        self._scout_prices = {key.lower(): float(value) for key, value in (scout_prices or {}).items()}
        self._now = now_fn

    @property
    def budget(self) -> RequestBudget:
        return self._budget

    @property
    def snapshot(self) -> CurrencySnapshot:
        return self._snapshot

    def set_snapshot(self, snapshot: CurrencySnapshot) -> None:
        self._snapshot = snapshot

    # ------------------------------------------------------------------ fachada
    async def price(self, item: ParsedItem) -> Valuation:
        handlers = {
            ItemFamily.UNIQUE: self._price_unique,
            ItemFamily.WAYSTONE: self._price_waystone,
            ItemFamily.TABLET: self._price_tablet,
            ItemFamily.RARE_GEAR: self._price_rare_gear,
            ItemFamily.COMMODITY: self._price_commodity,
            ItemFamily.GEM: self._price_gem,
        }
        handler = handlers.get(item.family)
        if handler is not None:
            return await handler(item)
        return await self._price_fallback(item)

    # ------------------------------------------------------------------ execução de query
    async def _run_query(
        self,
        query: dict[str, Any],
        *,
        relaxation_level: int = 0,
        score_slot: str | None = None,
    ) -> MarketResult:
        if not self._budget.can_search():
            raise BudgetExhausted("orçamento de buscas da sessão esgotado")
        result = MarketResult(query=query, relaxation_level=relaxation_level)
        try:
            search = await self._trade2.search(self._config.league, query)
        except MarketError as exc:
            result.error = f"falha na busca: {exc}"
            return result
        self._budget.note_search()
        result.search_id = search.search_id
        result.total_listings = search.total
        result.trade_url = self._trade2.trade_url(self._config.league, search.search_id)

        batches = max(1, self._config.market.budget.fetch_batches_per_item)
        ids = sample_fetch_ids(search.ids, batches * 10)
        listings: list[Listing] = []
        for start in range(0, len(ids), 10):
            chunk = ids[start : start + 10]
            try:
                fetched = await self._trade2.fetch(chunk, search.search_id)
            except MarketError as exc:
                result.error = f"falha no fetch: {exc}"
                break
            self._budget.note_fetch()
            listings.extend(fetched)
        result.listings_fetched = len(listings)

        now = self._now()
        samples: list[PriceSample] = []
        quotes: list[PriceQuote] = []
        for listing in listings:
            age_hours = (
                round((now - listing.indexed_at).total_seconds() / 3600.0, 2)
                if listing.indexed_at is not None
                else None
            )
            try:
                price_ex = self._snapshot.to_exalted(listing.price_amount, listing.currency)
            except UnknownCurrencyError:
                quotes.append(
                    PriceQuote(
                        listing_id=listing.listing_id,
                        price_ex=None,
                        currency=listing.currency,
                        amount=listing.price_amount,
                        seller=listing.seller,
                        indexed_at=listing.indexed_at,
                        age_hours=age_hours,
                        included=False,
                        reason="unconvertible_currency",
                    )
                )
                continue
            quotes.append(
                PriceQuote(
                    listing_id=listing.listing_id,
                    price_ex=round(price_ex, 4),
                    currency=listing.currency,
                    amount=listing.price_amount,
                    seller=listing.seller,
                    indexed_at=listing.indexed_at,
                    age_hours=age_hours,
                    included=True,
                )
            )
            if score_slot and listing.listing_id and listing.explicit_mods:
                result.listing_scores[listing.listing_id] = score_mod_descriptions(
                    listing.explicit_mods,
                    slot=score_slot,
                    weights_override=self._pricing.weights,
                )
            samples.append(
                PriceSample(
                    price_ex=price_ex,
                    seller=listing.seller,
                    indexed_at=listing.indexed_at,
                    listing_id=listing.listing_id,
                )
            )

        clean = summarize_prices(
            samples,
            now=now,
            min_samples=self._pricing.min_samples,
            max_listing_age_days=self._pricing.max_listing_age_days,
            # Raros com ranking de força: sem piso por mediana/p25 (ele descartava anúncios
            # baratos legítimos, ex.: 1 Ex, quando os comparáveis eram itens melhores e mais caros).
            # O IQR continua removendo outliers e o preço sai do percentil de força do item.
            floor_ratio=0.0 if score_slot else self._pricing.price_fixer_floor_ratio,
            iqr_factor=self._pricing.outlier_iqr_factor,
        )
        excluded_reasons = {sample.listing_id: reason for sample, reason in clean.excluded if sample.listing_id}
        for quote in quotes:
            if quote.included and quote.listing_id in excluded_reasons:
                quote.included = False
                quote.reason = excluded_reasons[quote.listing_id]
        result.quotes = quotes
        result.summary = clean.summary
        result.raw_samples = len(samples)
        result.notes = clean.notes
        return result

    # ------------------------------------------------------------------ finalização
    def _high_threshold_ex(self) -> float:
        return self._snapshot.divine_rate * self._pricing.high_from_divine

    def _finalize(
        self,
        item: ParsedItem,
        strategy: str,
        result: MarketResult,
        *,
        relaxation_level: int,
        extra_details: Mapping[str, Any] | None = None,
        item_mod_score: float | None = None,
    ) -> Valuation:
        now = self._now()
        base_details: dict[str, Any] = {
            "divine_rate": self._snapshot.divine_rate,
            "chaos_rate": self._snapshot.rates.get("chaos"),
            "currency_source": self._snapshot.source,
            "notes": result.notes,
            "total_listings": result.total_listings,
            "listings_fetched": result.listings_fetched,
            "label": result.label,
        }
        if extra_details:
            base_details.update(extra_details)

        if result.summary is None:
            reasons: list[str] = []
            if result.error:
                reasons.append(result.error)
            reasons.extend(result.notes)
            if not reasons:
                reasons.append("nenhum anúncio válido encontrado")
            uncovered = sum(1 for quote in result.quotes if not quote.included)
            return Valuation(
                strategy=strategy,
                family=item.family,
                tier=Tier.UNKNOWN,
                confidence=Confidence.LOW,
                reason="; ".join(reasons),
                samples_used=0,
                samples_total=result.raw_samples,
                outliers_removed=uncovered,
                query=result.query,
                relaxation_level=relaxation_level,
                trade_search_id=result.search_id,
                trade_url=result.trade_url,
                quotes=result.quotes,
                details=base_details,
                created_at=now,
            )

        summary = result.summary
        chosen = choose_price(summary, self._pricing.strategy)
        strength_rank: float | None = None
        if item_mod_score is not None and self._pricing.strategy == "balanced":
            included = [quote for quote in result.quotes if quote.included and quote.price_ex is not None]
            priced_scores: list[tuple[float, float]] = []
            for quote in included:
                if quote.listing_id and quote.listing_id in result.listing_scores and quote.price_ex is not None:
                    priced_scores.append((float(quote.price_ex), result.listing_scores[quote.listing_id]))
            # O ranking de força só vale se TODOS os anúncios mantidos têm mods explícitos
            # disponíveis e há amostra mínima; senão (ex.: raros não identificados), fallback clássico.
            if (
                len(included) == summary.n
                and len(priced_scores) == len(included)
                and len(priced_scores) >= self._pricing.min_samples
            ):
                ranked = choose_price_ranked(priced_scores, item_mod_score, strategy=self._pricing.strategy)
                if ranked is not None:
                    chosen, strength_rank = ranked
        display = suggest_display(
            chosen, self._snapshot, divine_display_threshold=self._pricing.divine_display_threshold
        )
        tier = classify_tier(
            chosen,
            junk_below_exalted=self._pricing.junk_below_exalted,
            high_threshold_exalted=self._high_threshold_ex(),
        )
        confidence = confidence_from_summary(summary, min_samples=self._pricing.min_samples)
        stale_sample = any("recente insuficiente" in note for note in result.notes)
        if stale_sample:
            confidence = Confidence.LOW
        label = STRATEGY_LABELS.get(self._pricing.strategy, self._pricing.strategy)
        if strength_rank is not None:
            label = "preço para vender (ajustado à força do item na amostra)"
        reason = (
            f"{summary.n} anúncios válidos de {summary.raw_n} convertidos ({len(result.quotes)} coletados); "
            f"preço sugerido = {label} = {display.text}."
        )
        if strength_rank is not None:
            reason += f" Força dos mods do item: percentil {int(round(strength_rank * 100))}% da amostra."
        if result.error:
            reason += f" Aviso: {result.error}."
        details = {
            **base_details,
            "strategy": self._pricing.strategy,
            "pricing_version": PRICING_MODEL_VERSION,
            "summary": asdict(summary),
        }
        if stale_sample:
            details["stale_sample"] = True
        if item_mod_score is not None:
            details["item_mod_score"] = round(item_mod_score, 4)
        if strength_rank is not None:
            details["strength_rank"] = strength_rank
        return Valuation(
            strategy=strategy,
            family=item.family,
            tier=tier,
            confidence=confidence,
            estimated_ex=round(chosen, 4),
            estimated_div=round(self._snapshot.to_divine(chosen), 4),
            low_ex=summary.p25_ex,
            high_ex=summary.p75_ex,
            suggested_amount=display.amount,
            suggested_currency=display.currency,
            suggested_text=display.text,
            reason=reason,
            samples_used=summary.n,
            samples_total=summary.raw_n,
            outliers_removed=summary.raw_n - summary.n,
            query=result.query,
            relaxation_level=relaxation_level,
            trade_search_id=result.search_id,
            trade_url=result.trade_url,
            quotes=result.quotes,
            details=details,
            created_at=now,
        )

    @staticmethod
    def _is_better(candidate: MarketResult, current: MarketResult | None) -> bool:
        if current is None:
            return True
        cand_ok = candidate.summary is not None
        curr_ok = current.summary is not None
        if cand_ok != curr_ok:
            return cand_ok
        if cand_ok and curr_ok:
            assert candidate.summary is not None and current.summary is not None
            return candidate.summary.n > current.summary.n
        cand_ok = candidate.error is None
        curr_ok = current.error is None
        if cand_ok != curr_ok:
            return cand_ok
        return len(candidate.quotes) > len(current.quotes)

    async def _price_variants(
        self,
        item: ParsedItem,
        strategy: str,
        variants: list[tuple[int, str, dict[str, Any]]],
        *,
        extra_details: Mapping[str, Any] | None = None,
    ) -> Valuation:
        best: MarketResult | None = None
        best_level = 0
        best_label = variants[0][1] if variants else ""
        for level, label, query in variants:
            if not self._budget.can_search():
                if best is None:
                    raise BudgetExhausted("orçamento de buscas da sessão esgotado")
                break
            result = await self._run_query(query, relaxation_level=level)
            result.label = label
            if self._is_better(result, best):
                best = result
                best_level = level
                best_label = label
            if result.summary is not None and result.summary.n >= self._pricing.min_samples:
                break
        if best is None:
            best = MarketResult(query=variants[0][2] if variants else {})
        details = {**(extra_details or {}), "variant": best_label}
        return self._finalize(
            item, f"{strategy}:{best_label}", best, relaxation_level=best_level, extra_details=details
        )

    # ------------------------------------------------------------------ estratégias por família
    async def _price_unique(self, item: ParsedItem) -> Valuation:
        cfg = self._query_cfg
        variants: list[tuple[int, str, dict[str, Any]]] = [
            (0, "unique exato (nome + base)", unique_query(item, status=cfg.status, collapse=cfg.collapse_by_account))
        ]
        base = item.base_type or item.name
        if base and item.name and base.lower() != item.name.lower():
            variants.append(
                (
                    1,
                    "base + raridade unique",
                    type_query(base, rarity="unique", status=cfg.status, collapse=cfg.collapse_by_account),
                )
            )
            variants.append(
                (2, "mercado geral da base", type_query(base, status=cfg.status, collapse=cfg.collapse_by_account))
            )
        elif base:
            variants.append(
                (1, "mercado geral da base", type_query(base, status=cfg.status, collapse=cfg.collapse_by_account))
            )
        return await self._price_variants(item, "unique", variants)

    async def _price_waystone(self, item: ParsedItem) -> Valuation:
        cfg = self._query_cfg
        variants: list[tuple[int, str, dict[str, Any]]] = [
            (0, "waystone por tier", waystone_query(item, status=cfg.status, collapse=cfg.collapse_by_account))
        ]
        fallback_type = item.base_type if "waystone (tier" in (item.base_type or "").lower() else item.name
        if fallback_type and "waystone (tier" not in fallback_type.lower() and item.waystone_tier is None:
            variants.append(
                (
                    1,
                    "mercado geral da base",
                    type_query(fallback_type, status=cfg.status, collapse=cfg.collapse_by_account),
                )
            )
        return await self._price_variants(item, "waystone", variants)

    async def _run_rare_like(
        self,
        item: ParsedItem,
        strategy: str,
        type_text: str | None,
        rarity: str | None,
        category: str | None = None,
        *,
        prefer_base_type: bool = False,
        use_strength_rank: bool = False,
    ) -> Valuation:
        cfg = self._query_cfg
        item_score: ItemScore = score_item(item, self._pricing.weights)
        attempts: list[RareAttempt] = plan_rare_attempts(item_score, self._pricing)
        max_attempts = 1 + self._config.market.budget.max_relaxations_per_item
        attempts = attempts[:max_attempts]
        defence_filters = defence_equipment_filters(item, self._pricing.defence_band_ratio)
        offence_filters = weapon_equipment_filters(item, self._pricing.defence_band_ratio)
        equipment_filters = {**defence_filters, **offence_filters}
        score_slot = item_score.slot if use_strength_rank else None
        item_power = (
            score_item(item, self._pricing.weights, slot=item_score.slot, kinds=POWER_MOD_KINDS).score
            if use_strength_rank
            else None
        )

        # Fases da busca: raros com base conhecida comparam primeiro com a MESMA base
        # (`type`, sem `category`) e só caem para a categoria ampla se a base não tiver
        # nenhum anúncio utilizável — evita comparar uma base fraca (ex.: Bone Raiment,
        # 106 ES) com bases de endgame (Vile Robe, 400+ ES) ou um Wrath Sceptre com
        # sceptros caros de outras bases/ilvl alto.
        phases: list[tuple[str | None, str | None, str]] = []
        if prefer_base_type and type_text:
            phases.append((type_text, None, "base_type"))
            if category:
                phases.append((None, category, "category"))
        else:
            phases.append((None if category else type_text, category, "category"))

        best: MarketResult | None = None
        best_level = 0
        best_label = attempts[0].label if attempts else ""
        best_mods = 0
        best_scope = phases[0][2] if phases else "category"
        budget_stop = False
        for phase_index, (phase_type, phase_category, scope) in enumerate(phases):
            if phase_index > 0 and best is not None and best.summary is not None:
                break  # a mesma base já rendeu amostra válida; não mistura categorias
            found_enough = False
            for attempt in attempts:
                if not self._budget.can_search():
                    if best is None:
                        raise BudgetExhausted("orçamento de buscas da sessão esgotado")
                    budget_stop = True
                    break
                query = rare_like_query(
                    phase_type,
                    attempt.stat_filters,
                    category=phase_category,
                    rarity=rarity,
                    status=cfg.status,
                    collapse=cfg.collapse_by_account,
                    equipment_filters=equipment_filters or None,
                )
                result = await self._run_query(query, relaxation_level=attempt.level, score_slot=score_slot)
                result.label = attempt.label
                if self._is_better(result, best):
                    best = result
                    best_level = attempt.level
                    best_label = attempt.label
                    best_mods = len(attempt.stat_filters)
                    best_scope = scope
                if result.summary is not None and result.summary.n >= self._pricing.min_samples:
                    found_enough = True
                    break
            if found_enough or budget_stop:
                break
        if best is None:
            best = MarketResult(query={})

        details = {
            "slot": item_score.slot,
            "score": round(item_score.score, 2),
            "top_mods": [
                {
                    "text": scored.modifier.text,
                    "stat_id": scored.modifier.stat_id,
                    "contribution": round(scored.contribution, 2),
                }
                for scored in item_score.ranked[: self._pricing.top_k_mods]
            ],
            "attempt_label": best_label,
            "mods_matched": best_mods,
            "defence_filters": defence_filters,
            "offence_filters": offence_filters,
            "query_scope": best_scope,
            "base_type": item.base_type or None,
        }
        return self._finalize(
            item,
            f"{strategy}:{best_label}",
            best,
            relaxation_level=best_level,
            extra_details=details,
            item_mod_score=item_power,
        )

    async def _price_rare_gear(self, item: ParsedItem) -> Valuation:
        category = category_for_item(item)
        base_type = (item.base_type or "").strip() or None
        return await self._run_rare_like(
            item,
            "rare",
            base_type,
            "rare",
            category,
            prefer_base_type=bool(base_type and category),
            use_strength_rank=True,
        )

    async def _price_tablet(self, item: ParsedItem) -> Valuation:
        category = category_for_item(item)
        return await self._run_rare_like(
            item,
            "tablet",
            None if category else (item.base_type or item.name or None),
            tablet_rarity_option(item),
            category or "map.tablet",
        )

    async def _price_commodity(self, item: ParsedItem) -> Valuation:
        name = (item.name or item.base_type or "").strip()
        name_key = name.lower()
        unit_ex: float | None = None
        origin = ""
        currency_key = CURRENCY_REFERENCE_NAMES.get(name_key)
        if currency_key and currency_key in self._snapshot.rates:
            unit_ex = self._snapshot.rates[currency_key]
            origin = f"taxa de referência do PoE2Scout para {name}"
        elif name_key in self._scout_prices:
            unit_ex = self._scout_prices[name_key]
            origin = f"referência PoE2Scout para {name}"
        elif item.base_type and item.base_type.lower() in self._scout_prices:
            unit_ex = self._scout_prices[item.base_type.lower()]
            origin = f"referência PoE2Scout para {item.base_type}"

        if unit_ex is not None:
            total = unit_ex * item.stack_quantity
            display = suggest_display(
                total, self._snapshot, divine_display_threshold=self._pricing.divine_display_threshold
            )
            tier = classify_tier(
                total,
                junk_below_exalted=self._pricing.junk_below_exalted,
                high_threshold_exalted=self._high_threshold_ex(),
            )
            return Valuation(
                strategy="commodity_reference",
                family=item.family,
                tier=tier,
                confidence=Confidence.HIGH,
                estimated_ex=round(total, 4),
                estimated_div=round(self._snapshot.to_divine(total), 4),
                low_ex=round(total, 4),
                high_ex=round(total, 4),
                suggested_amount=display.amount,
                suggested_currency=display.currency,
                suggested_text=display.text,
                reason=f"{origin}; quantidade = {item.stack_quantity}.",
                samples_used=0,
                samples_total=0,
                outliers_removed=0,
                details={
                    "unit_ex": unit_ex,
                    "stack_quantity": item.stack_quantity,
                    "divine_rate": self._snapshot.divine_rate,
                    "chaos_rate": self._snapshot.rates.get("chaos"),
                    "currency_source": self._snapshot.source,
                    "pricing_version": PRICING_MODEL_VERSION,
                },
                created_at=self._now(),
            )

        cfg = self._query_cfg
        query = commodity_query(item, status=cfg.status, collapse=cfg.collapse_by_account)
        result = await self._run_query(query, relaxation_level=0)
        result.label = "preço de mercado por tipo"
        return self._finalize(
            item,
            "commodity_market",
            result,
            relaxation_level=0,
            extra_details={"stack_quantity": item.stack_quantity},
        )

    async def _price_gem(self, item: ParsedItem) -> Valuation:
        cfg = self._query_cfg
        variants: list[tuple[int, str, dict[str, Any]]] = [
            (0, "gema (tipo + nível)", gem_query(item, status=cfg.status, collapse=cfg.collapse_by_account))
        ]
        type_text = item.name or item.base_type
        if type_text:
            variants.append(
                (1, "mercado geral da gema", type_query(type_text, status=cfg.status, collapse=cfg.collapse_by_account))
            )
        return await self._price_variants(item, "gem", variants)

    async def _price_fallback(self, item: ParsedItem) -> Valuation:
        cfg = self._query_cfg
        type_text = item.base_type or item.name or None
        query = type_query(type_text, status=cfg.status, collapse=cfg.collapse_by_account)
        result = await self._run_query(query, relaxation_level=0)
        result.label = "busca genérica por tipo"
        return self._finalize(item, "fallback", result, relaxation_level=0)
