"""Heurística de pesos para itens raros: pontuação, fatores de valor e seleção de mods para busca."""

from __future__ import annotations

import math
from collections.abc import Mapping, Sequence
from dataclasses import dataclass

from poe2loot.models.item import Modifier, ModifierKind, ParsedItem
from poe2loot.models.market import StatFilter
from poe2loot.parser.families import detect_slot

#: Pesos iniciais por slot (calibráveis em config.yaml → pricing.weights).
DEFAULT_WEIGHTS: dict[str, dict[str, float]] = {
    "boots": {
        "movement_speed": 10.0,
        "maximum_life": 6.0,
        "elemental_resistance": 4.0,
        "defences": 3.0,
        "attributes": 1.5,
        "rarity": 1.0,
    },
    "gloves": {
        "maximum_life": 6.0,
        "elemental_resistance": 4.0,
        "attack_speed": 3.0,
        "defences": 3.0,
        "attributes": 1.5,
        "gem_levels": 5.0,
    },
    "helmet": {
        "maximum_life": 6.0,
        "defences": 4.0,
        "elemental_resistance": 4.0,
        "gem_levels": 5.0,
        "rarity": 1.5,
    },
    "body_armour": {
        "maximum_life": 6.0,
        "defences": 5.0,
        "elemental_resistance": 4.0,
        "spirit": 4.0,
        "gem_levels": 4.0,
        "attributes": 1.2,
    },
    "belt": {
        "maximum_life": 6.0,
        "elemental_resistance": 4.0,
        "charm_slots": 5.0,
        "attributes": 2.0,
        "rarity": 1.5,
    },
    "ring": {
        "maximum_life": 5.0,
        "elemental_resistance": 4.0,
        "added_damage": 4.0,
        "attributes": 3.0,
        "gem_levels": 5.0,
        "rarity": 2.0,
        "spirit": 3.0,
    },
    "amulet": {
        "maximum_life": 5.0,
        "elemental_resistance": 4.0,
        "added_damage": 4.0,
        "attributes": 3.0,
        "gem_levels": 5.0,
        "rarity": 2.0,
        "spirit": 3.0,
    },
    "jewel": {
        "maximum_life": 5.0,
        "elemental_resistance": 3.0,
        "damage": 4.0,
        "attributes": 3.0,
        "rarity": 1.5,
        "attack_speed": 3.0,
    },
    "weapon": {
        "damage": 8.0,
        "attack_speed": 6.0,
        "critical": 5.0,
        "gem_levels": 6.0,
        "spirit": 3.0,
        "attributes": 1.0,
        "life_leech": 6.0,
        "mana_leech": 3.0,
    },
    "offhand": {
        "defences": 5.0,
        "maximum_life": 5.0,
        "elemental_resistance": 4.0,
        "spirit": 4.0,
        "gem_levels": 4.0,
        "attributes": 1.5,
    },
    "generic": {
        "maximum_life": 5.0,
        "elemental_resistance": 4.0,
        "defences": 3.0,
        "attributes": 2.0,
        "gem_levels": 3.0,
        "rarity": 1.5,
    },
    "flask": {},
}

RESISTANCE_KEYWORDS = (
    "fire resistance",
    "cold resistance",
    "lightning resistance",
    "elemental resistance",
    "all elemental resistances",
    "chaos resistance",
)
ATTRIBUTE_KEYWORDS = ("strength", "dexterity", "intelligence", "all attributes")
DEFENCE_KEYWORDS = ("armour", "evasion", "energy shield", "ward")


@dataclass(frozen=True)
class ScoredMod:
    modifier: Modifier
    categories: tuple[str, ...]
    weight: float
    factor: float
    contribution: float


@dataclass(frozen=True)
class ItemScore:
    slot: str
    score: float
    ranked: list[ScoredMod]


def classify_mod_categories(modifier: Modifier) -> set[str]:
    """Mapeia o texto/template do mod para categorias de peso (movement_speed, maximum_life...)."""
    text = (modifier.template or modifier.text).lower()
    categories: set[str] = set()
    if "movement speed" in text:
        categories.add("movement_speed")
    if "maximum life" in text:
        categories.add("maximum_life")
    if any(keyword in text for keyword in RESISTANCE_KEYWORDS):
        categories.add("elemental_resistance")
    if any(keyword in text for keyword in DEFENCE_KEYWORDS):
        categories.add("defences")
    if any(keyword in text for keyword in ATTRIBUTE_KEYWORDS):
        categories.add("attributes")
    if "rarity" in text:
        categories.add("rarity")
    if "to level of" in text or "level of all" in text:
        categories.add("gem_levels")
    if "spirit" in text:
        categories.add("spirit")
    if "attack speed" in text:
        categories.add("attack_speed")
    if "critical" in text:
        categories.add("critical")
    if "charm slot" in text:
        categories.add("charm_slots")
    if "leech" in text:
        if "life" in text:
            categories.add("life_leech")
        elif "mana" in text:
            categories.add("mana_leech")
    if "damage" in text and "leech" not in text:
        categories.add("damage")
        if "adds" in text:
            categories.add("added_damage")
    return categories


def value_factor(categories: set[str], values: Sequence[float]) -> float:
    """Bônus de relevância pelo valor rolado (ex.: 30%+ movement speed vale mais)."""
    largest = max((abs(value) for value in values), default=0.0)
    factor = 1.0
    if "movement_speed" in categories:
        if largest >= 30:
            factor = max(factor, 1.5)
        elif largest >= 25:
            factor = max(factor, 1.25)
    if "maximum_life" in categories:
        if largest >= 80:
            factor = max(factor, 1.25)
        elif largest >= 50:
            factor = max(factor, 1.1)
    if "elemental_resistance" in categories and largest >= 30:
        factor = max(factor, 1.15)
    if "gem_levels" in categories:
        if largest >= 2:
            factor = max(factor, 1.5)
        elif largest >= 1:
            factor = max(factor, 1.25)
    if "defences" in categories and largest >= 100:
        factor = max(factor, 1.1)
    if "spirit" in categories and largest >= 20:
        factor = max(factor, 1.15)
    return factor


def resolve_weights(slot: str, weights_override: Mapping[str, Mapping[str, float]] | None = None) -> dict[str, float]:
    profile = dict(DEFAULT_WEIGHTS.get(slot, DEFAULT_WEIGHTS["generic"]))
    if weights_override:
        override = weights_override.get(slot)
        if override:
            profile.update({key: float(value) for key, value in override.items()})
    return profile


def score_item(
    item: ParsedItem,
    weights_override: Mapping[str, Mapping[str, float]] | None = None,
    *,
    slot: str | None = None,
) -> ItemScore:
    """Pontua os mods explícitos do item conforme o perfil do slot."""
    target_slot = slot or item.slot or detect_slot(item)
    profile = resolve_weights(target_slot, weights_override)
    ranked: list[ScoredMod] = []
    for modifier in item.modifiers:
        if modifier.kind != ModifierKind.EXPLICIT:
            continue
        categories = classify_mod_categories(modifier)
        matched_weights = [profile[category] for category in categories if profile.get(category, 0.0) > 0]
        if not matched_weights:
            continue
        weight = max(matched_weights)
        factor = value_factor(categories, modifier.values)
        ranked.append(
            ScoredMod(
                modifier=modifier,
                categories=tuple(sorted(categories)),
                weight=weight,
                factor=factor,
                contribution=weight * factor,
            )
        )
    ranked.sort(key=lambda scored: (-scored.contribution, scored.modifier.text))
    return ItemScore(slot=target_slot, score=round(sum(item.contribution for item in ranked), 4), ranked=ranked)


def select_query_mods(
    item_score: ItemScore,
    *,
    top_k: int,
    similarity_ratio: float,
) -> list[tuple[ScoredMod, StatFilter]]:
    """Escolhe até top_k mods com stat_id e monta filtros `min = floor(valor * similaridade)`."""
    selected: list[tuple[ScoredMod, StatFilter]] = []
    seen_stat_ids: set[str] = set()
    for scored in item_score.ranked:
        modifier = scored.modifier
        if not modifier.stat_id or not modifier.values:
            continue
        if modifier.stat_id in seen_stat_ids:
            continue
        value = modifier.values[0]
        if value <= 0:
            continue
        minimum = max(1, math.floor(value * similarity_ratio))
        seen_stat_ids.add(modifier.stat_id)
        selected.append((scored, StatFilter(stat_id=modifier.stat_id, min_value=float(minimum))))
        if len(selected) >= top_k:
            break
    return selected
