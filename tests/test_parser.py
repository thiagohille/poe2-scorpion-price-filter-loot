from __future__ import annotations

from pathlib import Path

import pytest

from poe2loot.models.item import ItemFamily, ItemRarity, ModifierKind
from poe2loot.parser import StatsIndex, compile_template, parse_clipboard, strip_markup


def _read(directory: Path, name: str) -> str:
    return (directory / name).read_text(encoding="utf-8")


def test_unique_fixation_of_yix(clipboard_dir: Path, stats_index: StatsIndex) -> None:
    item = parse_clipboard(_read(clipboard_dir, "unique_fixation_of_yix.txt"), stats_index)
    assert item.rarity == ItemRarity.UNIQUE
    assert item.family == ItemFamily.UNIQUE
    assert item.item_class == "Amulets"
    assert item.name == "Fixation of Yix"
    assert item.base_type == "Stellar Amulet"
    assert item.item_level == 76
    assert item.requirements["level"] == 24.0
    assert item.slot == "amulet"
    assert item.warnings == []

    implicit = [mod for mod in item.modifiers if mod.kind == ModifierKind.IMPLICIT]
    assert len(implicit) == 1
    assert implicit[0].stat_id == "implicit.stat_1379411836"
    assert implicit[0].values == [5.0]

    explicit = item.explicit_mods
    assert len(explicit) == 6
    assert explicit[0].stat_id == "explicit.stat_3299347043"
    assert explicit[0].values == [100.0]
    assert explicit[1].stat_id is not None
    assert explicit[1].values == [34.0]
    assert all(mod.stat_id is not None for mod in explicit)
    # "50% reduced Presence Area of Effect" → mesmo stat de "increased", com valor negativo.
    reduced = explicit[-1]
    assert reduced.stat_id == "explicit.stat_101878827"
    assert reduced.values == [-50.0]
    assert reduced.template == "#% increased Presence Area of Effect"


def test_rare_boots_advanced_copy(clipboard_dir: Path, stats_index: StatsIndex) -> None:
    item = parse_clipboard(_read(clipboard_dir, "rare_boots_advanced.txt"), stats_index)
    assert item.rarity == ItemRarity.RARE
    assert item.family == ItemFamily.RARE_GEAR
    assert item.slot == "boots"
    assert item.name == "Doom Pace"
    assert item.base_type == "Stealth Slippers"
    assert item.quality == 20
    assert item.defences["evasion"] == 412.0
    assert item.requirements == {"level": 65.0, "dex": 130.0}
    assert item.sockets == 2
    assert item.item_level == 82
    assert len(item.modifiers) == 5

    life, movement, fire, cold, chaos = item.modifiers
    assert life.kind == ModifierKind.EXPLICIT
    assert life.tier == 2
    assert life.affix_kind == "prefix"
    assert life.mod_name == "Athletic"
    assert life.tags == ["Life"]
    assert life.stat_id == "explicit.stat_3299347043"
    assert life.values == [84.0]

    assert movement.tier == 1
    assert movement.affix_kind == "suffix"
    assert movement.mod_name == "of the Cheetah"
    assert movement.stat_id == "explicit.stat_2250533757"
    assert movement.values == [30.0]
    assert movement.ranges == [(25.0, 30.0)]
    assert "(25-30)" not in movement.text

    assert fire.stat_id == "explicit.stat_3372524247"
    assert fire.values == [42.0]
    assert fire.ranges == [(36.0, 45.0)]
    assert cold.stat_id == "explicit.stat_4220027924"
    assert cold.values == [38.0]
    assert chaos.stat_id == "explicit.stat_2923486259"
    assert chaos.values == [15.0]
    assert chaos.tier == 3
    assert item.warnings == []


def test_rare_boots_basic_copy_without_headers(clipboard_dir: Path, stats_index: StatsIndex) -> None:
    item = parse_clipboard(_read(clipboard_dir, "rare_boots_basic.txt"), stats_index)
    assert item.family == ItemFamily.RARE_GEAR
    assert item.slot == "boots"
    assert item.quality == 12
    assert item.item_level == 70
    assert len(item.modifiers) == 4
    assert all(mod.kind == ModifierKind.EXPLICIT for mod in item.modifiers)
    assert all(mod.stat_id is not None for mod in item.modifiers)
    assert {mod.stat_id for mod in item.modifiers} == {
        "explicit.stat_3299347043",
        "explicit.stat_2250533757",
        "explicit.stat_4220027924",
        "explicit.stat_1671376347",
    }
    assert [mod.values for mod in item.modifiers] == [[65.0], [25.0], [30.0], [20.0]]
    assert all(mod.tier is None for mod in item.modifiers)


def test_waystone_properties_are_not_mods(clipboard_dir: Path) -> None:
    item = parse_clipboard(_read(clipboard_dir, "waystone_tier15.txt"))
    assert item.family == ItemFamily.WAYSTONE
    assert item.waystone_tier == 15
    assert item.item_level == 82
    assert item.name == "Waystone (Tier 15)"
    assert item.properties["Item Quantity"] == "+18% (augmented)"
    assert item.properties["Monster Pack Size"] == "+8% (augmented)"
    assert item.modifiers == []
    assert item.slot == "generic"


def test_divine_currency(clipboard_dir: Path) -> None:
    item = parse_clipboard(_read(clipboard_dir, "currency_divine.txt"))
    assert item.rarity == ItemRarity.CURRENCY
    assert item.family == ItemFamily.COMMODITY
    assert item.name == "Divine Orb"
    assert item.base_type == ""
    assert item.stack_size == 2
    assert item.max_stack_size == 10
    assert item.stack_quantity == 2
    assert item.modifiers == []


def test_uncut_support_gem(clipboard_dir: Path) -> None:
    item = parse_clipboard(_read(clipboard_dir, "uncut_support_gem.txt"))
    assert item.family == ItemFamily.COMMODITY
    assert item.name == "Uncut Support Gem (Level 5)"
    assert item.gem_level == 5
    assert item.stack_size == 1


def test_weapon_damage_and_crit_properties_are_not_mods(clipboard_dir: Path, stats_index: StatsIndex) -> None:
    item = parse_clipboard(_read(clipboard_dir, "rare_mace_dusk_ram.txt"), stats_index)
    assert item.name == "Dusk Ram"
    assert item.base_type == "Torment Club"
    assert item.rarity == ItemRarity.RARE
    assert item.family == ItemFamily.RARE_GEAR
    assert item.slot == "weapon"
    assert item.item_level == 68
    assert item.weapon["physical_min"] == 41.0
    assert item.weapon["physical_max"] == 69.0
    assert item.weapon["elemental_min"] == 17.0
    assert item.weapon["elemental_max"] == 32.0
    assert item.weapon["crit_chance"] == 5.0
    assert item.weapon["attacks_per_second"] == 1.45
    assert "Cold Damage" in item.properties and "Critical Hit Chance" in item.properties
    assert item.defences == {}
    assert item.warnings == []
    explicit = item.explicit_mods
    assert len(explicit) == 4
    assert [mod.stat_id for mod in explicit] == [
        "explicit.stat_1037193709",
        "explicit.stat_55876295",
        "explicit.stat_1368271171",
        "explicit.stat_669069897",
    ]
    assert not any("Damage:" in mod.text for mod in explicit)
    assert [mod.tier for mod in explicit] == [6, 1, 4, 3]


def test_real_advanced_boots_copy_from_game(clipboard_dir: Path, stats_index: StatsIndex) -> None:
    """Fixture copiada do jogo real via Ctrl+Alt+C (formato: '(Tier: N)', '+42(35-54)', linhas em branco)."""
    item = parse_clipboard(_read(clipboard_dir, "rare_boots_real_advanced.txt"), stats_index)
    assert item.name == "Hypnotic March"
    assert item.base_type == "Embroidered Boots"
    assert item.rarity == ItemRarity.RARE
    assert item.family == ItemFamily.RARE_GEAR
    assert item.slot == "boots"
    assert item.item_level == 69
    assert item.defences["evasion"] == 332.0
    assert item.requirements == {"level": 61.0, "dex": 81.0}
    assert item.warnings == []
    assert len(item.modifiers) == 4
    assert all(mod.kind == ModifierKind.EXPLICIT for mod in item.modifiers)
    assert [mod.tier for mod in item.modifiers] == [6, 2, 7, 2]
    assert [mod.affix_kind for mod in item.modifiers] == ["prefix", "prefix", "prefix", "suffix"]
    mana, evasion, life, rarity = item.modifiers
    assert mana.stat_id == "explicit.stat_1050105434"
    assert mana.values == [42.0] and mana.ranges == [(35.0, 54.0)] and mana.tags == ["Mana"]
    # Em botas, "+# to Evasion Rating" é o mod LOCAL (afeta a defesa do próprio item),
    # que é o stat que os anúncios do Trade2 usam (explicit.stat_53045048).
    assert evasion.stat_id == "explicit.stat_53045048"
    assert evasion.values == [123.0] and evasion.ranges == [(117.0, 146.0)]
    assert life.stat_id == "explicit.stat_3299347043"
    assert life.values == [34.0] and life.ranges == [(30.0, 39.0)]
    assert rarity.stat_id == "explicit.stat_3917489142"
    assert rarity.values == [14.0] and rarity.ranges == [(11.0, 14.0)]


def test_weapon_local_attack_speed_vs_global_on_gloves(stats_index: StatsIndex) -> None:
    template = """Item Class: {cls}
Rarity: Rare
Test Item
{base}
--------
--------
{{ Suffix Modifier "of Ease" (Tier: 7) }}
15% increased Attack Speed
"""
    weapon = parse_clipboard(template.format(cls="Bows", base="Recurve Bow"), stats_index)
    gloves = parse_clipboard(template.format(cls="Gloves", base="Silk Gloves"), stats_index)
    assert weapon.explicit_mods[0].stat_id == "explicit.stat_210067635"  # #% increased Attack Speed (Local)
    assert gloves.explicit_mods[0].stat_id == "explicit.stat_681332047"  # #% increased Attack Speed (global)


def test_grim_cloak_properties_runic_ward_local_armour_and_augmented_requirements(
    clipboard_dir: Path, stats_index: StatsIndex
) -> None:
    item = parse_clipboard(_read(clipboard_dir, "rare_body_armour_grim_cloak.txt"), stats_index)
    assert item.base_type == "Runeforged Abyssal Cuirass"
    assert item.item_class == "Body Armours"
    assert item.slot == "body_armour"
    assert item.quality == 20
    assert item.defences == {"armour": 766.0, "ward": 361.0}
    assert item.requirements == {"level": 73.0, "str": 121.0}
    assert item.warnings == []
    # Nenhuma linha de propriedade (Quality/Armour/Runic Ward) vira "mod" falso.
    assert all(mod.kind == ModifierKind.RUNE or mod.kind == ModifierKind.EXPLICIT for mod in item.modifiers)
    assert all(not mod.text.startswith(("Quality:", "Armour:", "Runic Ward:")) for mod in item.modifiers)
    assert len(item.explicit_mods) == 8
    explicit = {mod.text: mod.stat_id for mod in item.explicit_mods}
    assert explicit["+52 to Armour"] == "explicit.stat_3484657501"  # # to Armour (Local)
    assert explicit["+36 to Armour"] == "explicit.stat_3484657501"
    assert explicit["31% increased Armour"] == "explicit.stat_1062208444"  # #% increased Armour (Local)
    assert explicit["41% increased Armour"] == "explicit.stat_1062208444"
    assert explicit["+44 to maximum Life"] == "explicit.stat_3299347043"


def test_ghoul_edge_grants_skill_is_property_and_augmented_requirements_parse(
    clipboard_dir: Path, stats_index: StatsIndex
) -> None:
    item = parse_clipboard(_read(clipboard_dir, "rare_bladed_spear_ghoul_edge.txt"), stats_index)
    assert item.requirements == {"level": 54.0, "str": 20.0, "dex": 50.0}
    assert item.properties["Grants Skill"] == "Spear Throw"
    assert all(not mod.text.startswith("Grants Skill") for mod in item.modifiers)


def test_real_advanced_quiver_copy_from_game(clipboard_dir: Path, stats_index: StatsIndex) -> None:
    item = parse_clipboard(_read(clipboard_dir, "rare_quiver_real_advanced.txt"), stats_index)
    assert item.name == "Horror Dart"
    assert item.base_type == "Toxic Quiver"
    assert item.rarity == ItemRarity.RARE
    assert item.family == ItemFamily.RARE_GEAR
    assert item.item_level == 69
    assert item.requirements == {"level": 48.0}
    assert item.warnings == []
    assert len(item.modifiers) == 5
    implicit = item.modifiers[0]
    assert implicit.kind == ModifierKind.IMPLICIT
    assert implicit.stat_id == "implicit.stat_2487305362"
    assert implicit.values == [17.0] and implicit.ranges == [(15.0, 25.0)]
    assert implicit.tags == ["Damage", "Ailment"]
    explicit = item.modifiers[1:]
    assert [mod.tier for mod in explicit] == [4, 2, 1, 3]
    assert [mod.affix_kind for mod in explicit] == ["prefix", "suffix", "suffix", "suffix"]
    assert [mod.stat_id for mod in explicit] == [
        "explicit.stat_803737631",
        "explicit.stat_1368271171",
        "explicit.stat_681332047",
        "explicit.stat_3714003708",
    ]
    assert [mod.values for mod in explicit] == [[174.0], [18.0], [15.0], [28.0]]
    # A linha de ajuda "Can only be equipped..." não vira modificador.
    assert all("equipped" not in mod.text for mod in item.modifiers)


def test_parse_inline_requirements_real_formats() -> None:
    text = """Item Class: Boots
Rarity: Rare
Test Boots
Boots
--------
Requires: Level 61, 81 (unmet) Dex, 45 Int
--------
Item Level: 70
"""
    item = parse_clipboard(text)
    assert item.requirements == {"level": 61.0, "dex": 81.0, "int": 45.0}


def test_rare_tablet(clipboard_dir: Path, stats_index: StatsIndex) -> None:
    item = parse_clipboard(_read(clipboard_dir, "tablet_rare.txt"), stats_index)
    assert item.family == ItemFamily.TABLET
    assert item.rarity == ItemRarity.RARE
    assert item.base_type == "Precursor Tablet"
    assert item.item_level == 80
    assert [mod.values for mod in item.modifiers] == [[70.0], [35.0], [100.0]]
    assert item.modifiers[0].stat_id == "explicit.stat_3299347043"
    assert item.modifiers[1].stat_id == "explicit.stat_4220027924"
    assert item.modifiers[2].stat_id is not None
    assert item.modifiers[2].template == "#% increased Armour"
    assert item.warnings == []


def test_flags_and_unknown_mod_warnings(stats_index: StatsIndex) -> None:
    text = """Item Class: Body Armours
Rarity: Rare
Ghoul Hide
Full Plate
--------
Corrupted
Mirrored
--------
Item Level: 80
--------
+90 to maximum Life
+12 to completely custom stat that does not exist
"""
    item = parse_clipboard(text, stats_index)
    assert item.family == ItemFamily.RARE_GEAR
    assert item.slot == "body_armour"
    assert item.has_flag("corrupted") and item.has_flag("mirrored")
    assert item.modifiers[0].stat_id == "explicit.stat_3299347043"
    assert item.modifiers[1].stat_id is None
    assert len(item.warnings) == 1
    assert "sem stat_id" in item.warnings[0]


def test_crlf_line_endings_and_extended_values() -> None:
    text = (
        "Item Class: Weapons\r\nRarity: Rare\r\nStorm Bite\r\nLongsword\r\n--------\r\n"
        "Item Level: 74\r\n--------\r\nAdds 5 to 12 Physical Damage\r\n20% increased Attack Speed\r\n"
    )
    item = parse_clipboard(text)
    assert len(item.modifiers) == 2
    assert item.modifiers[0].values == [5.0, 12.0]
    assert item.modifiers[1].values == [20.0]
    assert item.raw_text.startswith("Item Class: Weapons\n")


def test_empty_clipboard_raises() -> None:
    with pytest.raises(ValueError):
        parse_clipboard("   \n\n  ")


def test_markup_and_template_compilation() -> None:
    assert strip_markup("[Allies|Allies] in your [Presence|Presence]") == "Allies in your Presence"
    assert compile_template("+# to maximum Life").match("+100 to maximum Life").groups() == ("+100",)
    assert compile_template("Adds # to # Physical Damage").match("Adds 5 to 12 Physical Damage").groups() == ("5", "12")
    assert compile_template("#% to Cold Resistance").match("+42% to Cold Resistance").groups() == ("+42",)
    assert compile_template("# to maximum Life").match("-5 to maximum Life").groups() == ("-5",)
    assert compile_template("Adds # to # Physical Damage").match("Adds 5 Physical Damage") is None


def test_stats_index_prefers_kind_group(stats_index: StatsIndex) -> None:
    explicit_match = stats_index.match("+5 to all Attributes", ["explicit"])
    implicit_match = stats_index.match("+5 to all Attributes", ["implicit"])
    assert explicit_match is not None and implicit_match is not None
    assert explicit_match.stat_id == "explicit.stat_1379411836"
    assert implicit_match.stat_id == "implicit.stat_1379411836"
    assert explicit_match.values == [5.0]
    assert stats_index.match("+12 to completely custom stat that does not exist", ["explicit"]) is None
