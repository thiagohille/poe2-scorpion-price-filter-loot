"""Planejamento das tentativas de busca para itens raros (escada de relaxamento)."""

from __future__ import annotations

from dataclasses import dataclass, field

from poe2loot.config import PricingSection
from poe2loot.models.market import StatFilter
from poe2loot.pricing.scoring import ItemScore, select_query_mods


@dataclass(frozen=True)
class RareAttempt:
    level: int
    label: str
    stat_filters: list[StatFilter] = field(default_factory=list)


def plan_rare_attempts(item_score: ItemScore, pricing: PricingSection) -> list[RareAttempt]:
    """Monta a escada: top_k mods @ razão → 3 mods @ 70% → 2 mods @ 60% → base + raridade."""
    base_ratio = pricing.similarity_ratio
    raw: list[tuple[str, list[StatFilter]]] = []
    ladder = (
        (pricing.top_k_mods, base_ratio),
        (3, max(0.5, base_ratio * 0.875)),
        (2, max(0.5, base_ratio * 0.75)),
    )
    for top_k, ratio in ladder:
        picked = select_query_mods(item_score, top_k=top_k, similarity_ratio=ratio)
        if not picked:
            continue
        filters = [stat_filter for _, stat_filter in picked]
        raw.append((f"{len(filters)} mods @ {int(round(ratio * 100))}%", filters))
    raw.append(("base + raridade (sem mods)", []))

    attempts: list[RareAttempt] = []
    seen: set[tuple[tuple[str, float], ...]] = set()
    for label, filters in raw:
        signature = tuple((stat_filter.stat_id, stat_filter.min_value) for stat_filter in filters)
        if signature in seen:
            continue
        seen.add(signature)
        attempts.append(RareAttempt(level=len(attempts), label=label, stat_filters=filters))
    return attempts
