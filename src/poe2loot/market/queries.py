"""Construtores de queries para o Trade2 (search) por família de item."""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from math import ceil, floor
from typing import Any

from poe2loot.models.item import ItemRarity, ParsedItem
from poe2loot.models.market import StatFilter

#: Chaves de defesa em `ParsedItem.defences` -> filtros de `equipment_filters` do Trade2.
DEFENCE_FILTER_KEYS: dict[str, str] = {
    "armour": "ar",
    "evasion": "ev",
    "energy_shield": "es",
    "ward": "ward",
}


def defence_equipment_filters(item: ParsedItem, ratio: float = 0.8) -> dict[str, dict[str, float]]:
    """Faixa de defesa total (ex.: Energy Shield) em torno do item para achar bases parecidas.

    Sem essa faixa, um raro de base fraca (ex.: Bone Raiment com 106 de Energy Shield)
    entra na mesma busca de raros de bases de endgame (Vile Robe/Sacramental Robe com
    400+ ES) só por compartilhar os mesmos modificadores, inflando o preço.
    """
    filters: dict[str, dict[str, float]] = {}
    if not (0 < ratio <= 1):
        return filters
    for stat, key in DEFENCE_FILTER_KEYS.items():
        value = float(item.defences.get(stat) or 0.0)
        if value <= 0:
            continue
        low = max(1, floor(value * ratio))
        high = max(low + 1, ceil(value / ratio))
        filters[key] = {"min": low, "max": high}
    return filters


def weapon_equipment_filters(item: ParsedItem, ratio: float = 0.8) -> dict[str, dict[str, float]]:
    """Faixa de DPS total em torno da arma para comparar armas de poder parecido.

    Sem essa faixa, uma arma rara fraca (ex.: Bladed Spear de 105 DPS) entra na mesma
    busca de armas com 200+ DPS só por ter 2 mods em comum, e os pedidos altos dessas
    armas muito melhores inflam o preço sugerido.
    """
    filters: dict[str, dict[str, float]] = {}
    if not (0 < ratio <= 1):
        return filters
    dps = float(item.weapon.get("total_dps") or 0.0)
    if dps > 0:
        low = max(1, floor(dps * ratio))
        high = max(low + 1, ceil(dps / ratio))
        filters["dps"] = {"min": low, "max": high}
    return filters


def _num(value: float) -> int | float:
    rounded = round(float(value), 2)
    if abs(rounded - round(rounded)) < 1e-9:
        return int(round(rounded))
    return rounded


def category_for_item(item: ParsedItem) -> str | None:
    """Mapeia o item para uma categoria oficial de `type_filters.category` do Trade2.

    Consultas de raras usam categoria (ex.: armour.boots) + stats, pois `type` com o nome
    da base retornou 0 resultados em teste real (26/12/2026).
    """
    cls = item.item_class.lower()
    if "boots" in cls:
        return "armour.boots"
    if "gloves" in cls or "gauntlets" in cls:
        return "armour.gloves"
    if "helmet" in cls or "helmets" in cls or "circlet" in cls or "hood" in cls or "crown" in cls:
        return "armour.helmet"
    if any(keyword in cls for keyword in ("body armour", "body armours", "chest", "robe", "vest", "tunic", "coat")):
        return "armour.chest"
    if "shield" in cls or "shields" in cls:
        return "armour.shield"
    if "focus" in cls or "foci" in cls:
        return "armour.focus"
    if "quiver" in cls or "quivers" in cls:
        return "armour.quiver"
    if "ring" in cls:
        return "accessory.ring"
    if "amulet" in cls:
        return "accessory.amulet"
    if "belt" in cls:
        return "accessory.belt"
    if "jewel" in cls:
        return "jewel"
    if "flask" in cls or "charm" in cls:
        return "flask"
    if "tablet" in cls:
        return "map.tablet"
    if "waystone" in cls:
        return "map.waystone"

    weapon_keywords: tuple[tuple[str, str], ...] = (
        ("crossbow", "weapon.crossbow"),
        ("bow", "weapon.bow"),
        ("quarterstaff", "weapon.warstaff"),
        ("quarterstaves", "weapon.warstaff"),
        ("staff", "weapon.staff"),
        ("staves", "weapon.staff"),
        ("wand", "weapon.wand"),
        ("sceptre", "weapon.sceptre"),
        ("dagger", "weapon.dagger"),
        ("claw", "weapon.claw"),
        ("spear", "weapon.spear"),
        ("flail", "weapon.flail"),
        ("talisman", "weapon.talisman"),
        ("two hand sword", "weapon.twosword"),
        ("one hand sword", "weapon.onesword"),
        ("two hand axe", "weapon.twoaxe"),
        ("one hand axe", "weapon.oneaxe"),
        ("two hand mace", "weapon.twomace"),
        ("one hand mace", "weapon.onemace"),
    )
    for keyword, category in weapon_keywords:
        if keyword in cls:
            return category
    if "sword" in cls:
        return "weapon.onesword"
    if "axe" in cls:
        return "weapon.oneaxe"
    if "mace" in cls:
        return "weapon.onemace"
    if "weapon" in cls:
        return "weapon"
    return None


def build_query(
    *,
    type_text: str | None = None,
    name: str | None = None,
    category: str | None = None,
    rarity: str | None = None,
    stat_filters: Sequence[StatFilter] = (),
    status: str = "online",
    collapse: bool = True,
    misc_filters: Mapping[str, Any] | None = None,
    equipment_filters: Mapping[str, Any] | None = None,
) -> dict[str, Any]:
    """Monta o JSON de busca do Trade2 (status, tipo/nome, filtros e ordenação por preço)."""
    query: dict[str, Any] = {"status": {"option": status}}
    if name:
        query["name"] = name
    if type_text:
        query["type"] = type_text

    filters: dict[str, Any] = {}
    type_filters: dict[str, Any] = {}
    if category:
        type_filters["category"] = {"option": category}
    if rarity:
        type_filters["rarity"] = {"option": rarity.lower()}
    if type_filters:
        filters["type_filters"] = {"filters": type_filters}
    if equipment_filters:
        filters["equipment_filters"] = {"filters": dict(equipment_filters)}
    if misc_filters:
        filters["misc_filters"] = {"filters": dict(misc_filters)}
    if stat_filters:
        # Trade2 (PoE 2): grupos de stats ficam no nível raiz de `query`, como array `stats`.
        # Validado ao vivo em 26/12/2026: dentro de `filters` a API responde "Unknown filter group: stats".
        query["stats"] = [
            {
                "type": "and",
                "filters": [
                    {"id": stat_filter.stat_id, "value": {"min": _num(stat_filter.min_value)}, "disabled": False}
                    for stat_filter in stat_filters
                ],
            }
        ]
    filters["trade_filters"] = {"filters": {"collapse": {"option": "true" if collapse else "false"}}}
    if filters:
        query["filters"] = filters
    return {"query": query, "sort": {"price": "asc"}}


def unique_query(item: ParsedItem, *, status: str = "online", collapse: bool = True) -> dict[str, Any]:
    return build_query(
        name=item.name or None,
        type_text=item.base_type or item.name or None,
        rarity="unique",
        status=status,
        collapse=collapse,
    )


def type_query(
    type_text: str | None,
    *,
    rarity: str | None = None,
    status: str = "online",
    collapse: bool = True,
    misc_filters: Mapping[str, Any] | None = None,
) -> dict[str, Any]:
    return build_query(
        type_text=type_text,
        rarity=rarity,
        status=status,
        collapse=collapse,
        misc_filters=misc_filters,
    )


def rare_like_query(
    type_text: str | None = None,
    stat_filters: Sequence[StatFilter] = (),
    *,
    category: str | None = None,
    rarity: str | None = "rare",
    status: str = "online",
    collapse: bool = True,
    equipment_filters: Mapping[str, Any] | None = None,
) -> dict[str, Any]:
    return build_query(
        type_text=type_text,
        category=category,
        rarity=rarity,
        stat_filters=stat_filters,
        status=status,
        collapse=collapse,
        equipment_filters=equipment_filters,
    )


def waystone_type_text(item: ParsedItem) -> str:
    name = item.name or ""
    base = item.base_type or ""
    if "waystone (tier" in name.lower():
        return name
    if "waystone (tier" in base.lower():
        return base
    if item.waystone_tier is not None:
        return f"Waystone (Tier {item.waystone_tier})"
    return base or name


def waystone_query(item: ParsedItem, *, status: str = "online", collapse: bool = True) -> dict[str, Any]:
    return build_query(type_text=waystone_type_text(item) or None, status=status, collapse=collapse)


def gem_query(item: ParsedItem, *, status: str = "online", collapse: bool = True) -> dict[str, Any]:
    type_text = item.name or item.base_type or None
    misc: dict[str, Any] = {}
    if item.gem_level is not None:
        misc["gem_level"] = {"min": item.gem_level}
    return build_query(
        type_text=type_text,
        status=status,
        collapse=collapse,
        misc_filters=misc or None,
    )


def commodity_query(item: ParsedItem, *, status: str = "online", collapse: bool = True) -> dict[str, Any]:
    return build_query(type_text=item.name or item.base_type or None, status=status, collapse=collapse)


def tablet_rarity_option(item: ParsedItem) -> str | None:
    if item.rarity == ItemRarity.MAGIC:
        return "magic"
    if item.rarity == ItemRarity.RARE:
        return "rare"
    if item.rarity == ItemRarity.UNIQUE:
        return "unique"
    if item.rarity == ItemRarity.NORMAL:
        return "normal"
    return None
