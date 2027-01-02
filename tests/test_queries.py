from __future__ import annotations

from pathlib import Path

from poe2loot.market.queries import (
    build_query,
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
from poe2loot.models.item import ItemFamily, ItemRarity, ParsedItem
from poe2loot.models.market import StatFilter
from poe2loot.parser import parse_clipboard


def _read(directory: Path, name: str) -> str:
    return (directory / name).read_text(encoding="utf-8")


def test_unique_query_structure(clipboard_dir: Path) -> None:
    item = parse_clipboard(_read(clipboard_dir, "unique_fixation_of_yix.txt"))
    query = unique_query(item)
    assert query["sort"] == {"price": "asc"}
    inner = query["query"]
    assert inner["status"] == {"option": "online"}
    assert inner["name"] == "Fixation of Yix"
    assert inner["type"] == "Stellar Amulet"
    assert inner["filters"]["type_filters"]["filters"]["rarity"] == {"option": "unique"}
    assert inner["filters"]["trade_filters"]["filters"]["collapse"] == {"option": "true"}


def test_waystone_query_uses_tier_type(clipboard_dir: Path) -> None:
    item = parse_clipboard(_read(clipboard_dir, "waystone_tier15.txt"))
    query = waystone_query(item)
    assert query["query"]["type"] == "Waystone (Tier 15)"
    assert "filters" in query["query"]

    generic = item.model_copy(update={"name": "Waystone", "base_type": "", "waystone_tier": 12})
    assert waystone_query(generic)["query"]["type"] == "Waystone (Tier 12)"


def test_rare_like_query_with_stat_filters() -> None:
    filters = [
        StatFilter(stat_id="explicit.stat_2250533757", min_value=24.0),
        StatFilter(stat_id="explicit.stat_3299347043", min_value=67.2),
    ]
    query = rare_like_query(None, filters, category="armour.boots")
    inner = query["query"]
    assert "type" not in inner
    assert inner["filters"]["type_filters"]["filters"] == {
        "category": {"option": "armour.boots"},
        "rarity": {"option": "rare"},
    }
    assert inner["stats"] == [
        {
            "type": "and",
            "filters": [
                {"id": "explicit.stat_2250533757", "value": {"min": 24}, "disabled": False},
                {"id": "explicit.stat_3299347043", "value": {"min": 67.2}, "disabled": False},
            ],
        }
    ]
    assert "stats" not in inner["filters"]


def test_rare_like_query_without_mods_omits_stats() -> None:
    query = rare_like_query(None, category="armour.boots")
    assert "stats" not in query["query"]
    assert query["query"]["filters"]["type_filters"]["filters"] == {
        "category": {"option": "armour.boots"},
        "rarity": {"option": "rare"},
    }
    # Com type_text (fallback sem categoria) o campo `type` é usado.
    fallback = rare_like_query("Silk Slippers")
    assert fallback["query"]["type"] == "Silk Slippers"


def test_rare_like_query_equipment_filters_and_defence_bands() -> None:
    query = rare_like_query(
        None,
        category="armour.chest",
        equipment_filters={"es": {"min": 84, "max": 133}},
    )
    assert query["query"]["filters"]["equipment_filters"]["filters"] == {"es": {"min": 84, "max": 133}}
    assert "equipment_filters" not in rare_like_query(None, category="armour.chest")["query"]["filters"]

    # Faixa de defesa total em torno do item (80%..125%) para comparar bases parecidas.
    armour = ParsedItem(item_class="Body Armours", defences={"energy_shield": 106.0})
    assert defence_equipment_filters(armour, 0.8) == {"es": {"min": 84, "max": 133}}
    hybrid = ParsedItem(
        item_class="Body Armours",
        defences={"armour": 200.0, "evasion": 150.0, "energy_shield": 50.0, "ward": 20.0},
    )
    assert defence_equipment_filters(hybrid, 0.8) == {
        "ar": {"min": 160, "max": 250},
        "ev": {"min": 120, "max": 188},
        "es": {"min": 40, "max": 63},
        "ward": {"min": 16, "max": 25},
    }
    # Razão 0.75 (padrão do engine): inclui itens ~30% mais fortes (ex.: 248/225 vs 192/174).
    gale = ParsedItem(item_class="Boots", defences={"armour": 192.0, "evasion": 174.0})
    band = defence_equipment_filters(gale, 0.75)
    assert band == {"ar": {"min": 144, "max": 256}, "ev": {"min": 130, "max": 232}}
    assert band["ar"]["max"] >= 248 and band["ev"]["max"] >= 225
    # Sem defesas (anéis, amuletos, cintos, tablets) não adiciona filtro.
    assert defence_equipment_filters(ParsedItem(item_class="Rings")) == {}
    assert defence_equipment_filters(armour, 0) == {}


def test_weapon_equipment_filters_use_total_dps_band() -> None:
    spear = ParsedItem(
        item_class="Spears",
        weapon={"physical_dps": 71.25, "elemental_dps": 34.5, "total_dps": 105.75},
    )
    assert weapon_equipment_filters(spear, 0.75) == {"dps": {"min": 79, "max": 141}}
    # Sceptros/armas sem DPS calculado não recebem filtro de DPS.
    sceptre = ParsedItem(item_class="Sceptres", weapon={})
    assert weapon_equipment_filters(sceptre, 0.75) == {}
    assert weapon_equipment_filters(spear, 0.0) == {}
    query = rare_like_query("Bladed Spear", equipment_filters={"dps": {"min": 79, "max": 141}})
    assert query["query"]["filters"]["equipment_filters"]["filters"] == {"dps": {"min": 79, "max": 141}}


def test_category_for_item_maps_gear_and_weapons() -> None:
    from poe2loot.market.queries import category_for_item

    def item(item_class: str, base: str = "X") -> ParsedItem:
        return ParsedItem(item_class=item_class, base_type=base, rarity=ItemRarity.RARE)

    assert category_for_item(item("Boots")) == "armour.boots"
    assert category_for_item(item("Gloves")) == "armour.gloves"
    assert category_for_item(item("Helmets")) == "armour.helmet"
    assert category_for_item(item("Body Armours")) == "armour.chest"
    assert category_for_item(item("Shields")) == "armour.shield"
    assert category_for_item(item("Foci")) == "armour.focus"
    assert category_for_item(item("Rings")) == "accessory.ring"
    assert category_for_item(item("Amulets")) == "accessory.amulet"
    assert category_for_item(item("Belts")) == "accessory.belt"
    assert category_for_item(item("Jewels")) == "jewel"
    assert category_for_item(item("Quivers")) == "armour.quiver"
    assert category_for_item(item("One Hand Swords")) == "weapon.onesword"
    assert category_for_item(item("Two Hand Maces")) == "weapon.twomace"
    assert category_for_item(item("Crossbows")) == "weapon.crossbow"
    assert category_for_item(item("Bows")) == "weapon.bow"
    assert category_for_item(item("Quarterstaves")) == "weapon.warstaff"
    assert category_for_item(item("Staves")) == "weapon.staff"
    assert category_for_item(item("Precursor Tablets")) == "map.tablet"
    assert category_for_item(item("Waystones")) == "map.waystone"
    assert category_for_item(item("Misc")) is None


def test_type_query_options() -> None:
    query = type_query("Stellar Amulet", rarity="unique", status="any", collapse=False)
    inner = query["query"]
    assert inner["status"] == {"option": "any"}
    assert inner["type"] == "Stellar Amulet"
    assert inner["filters"]["trade_filters"]["filters"]["collapse"] == {"option": "false"}


def test_gem_and_commodity_queries(clipboard_dir: Path) -> None:
    gem_text = """Item Class: Skill Gems
Rarity: Gem
Fireball
--------
Level: 20
Quality: +20% (augmented)
--------
Requires:
Level: 90
Int: 150
"""
    gem = parse_clipboard(gem_text)
    assert gem.family == ItemFamily.GEM
    assert gem.gem_level == 20
    assert gem.requirements == {"level": 90.0, "int": 150.0}
    query = gem_query(gem)
    assert query["query"]["type"] == "Fireball"
    assert query["query"]["filters"]["misc_filters"]["filters"]["gem_level"] == {"min": 20}

    divine = parse_clipboard(_read(clipboard_dir, "currency_divine.txt"))
    commodity = commodity_query(divine)
    assert commodity["query"]["type"] == "Divine Orb"
    assert "type_filters" not in commodity["query"]["filters"]


def test_tablet_rarity_option(clipboard_dir: Path) -> None:
    tablet = parse_clipboard(_read(clipboard_dir, "tablet_rare.txt"))
    assert tablet_rarity_option(tablet) == "rare"
    assert tablet_rarity_option(tablet.model_copy(update={"rarity": tablet.rarity.MAGIC})) == "magic"
    assert tablet_rarity_option(tablet.model_copy(update={"rarity": tablet.rarity.CURRENCY})) is None


def test_build_query_minimal_has_no_type_filters() -> None:
    query = build_query(type_text="Foo")
    assert query == {
        "query": {
            "status": {"option": "online"},
            "type": "Foo",
            "filters": {"trade_filters": {"filters": {"collapse": {"option": "true"}}}},
        },
        "sort": {"price": "asc"},
    }
