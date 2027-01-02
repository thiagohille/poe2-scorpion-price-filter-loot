from __future__ import annotations

from pathlib import Path

import pytest

from poe2loot.config import PricingSection
from poe2loot.models.item import Modifier, ModifierKind
from poe2loot.parser import StatsIndex, parse_clipboard
from poe2loot.pricing.scoring import (
    POWER_MOD_KINDS,
    classify_mod_categories,
    score_item,
    score_mod_descriptions,
    select_query_mods,
    value_factor,
)
from poe2loot.pricing.strategies import plan_rare_attempts


def _boots(clipboard_dir: Path, stats_index: StatsIndex | None) -> object:
    text = (clipboard_dir / "rare_boots_advanced.txt").read_text(encoding="utf-8")
    return parse_clipboard(text, stats_index)


def test_boots_score_ranking_and_query_mods(clipboard_dir: Path, stats_index: StatsIndex) -> None:
    item = _boots(clipboard_dir, stats_index)
    score = score_item(item)
    assert score.slot == "boots"
    assert score.score == 35.7
    assert [round(entry.contribution, 2) for entry in score.ranked] == [15.0, 7.5, 4.6, 4.6, 4.0]
    assert score.ranked[0].modifier.stat_id == "explicit.stat_2250533757"  # movement speed
    assert score.ranked[0].factor == 1.5
    assert score.ranked[1].modifier.stat_id == "explicit.stat_3299347043"  # maximum life
    assert score.ranked[1].factor == 1.25

    selected = select_query_mods(score, top_k=4, similarity_ratio=0.8)
    assert [(stat_filter.stat_id, stat_filter.min_value) for _, stat_filter in selected] == [
        ("explicit.stat_2250533757", 24.0),
        ("explicit.stat_3299347043", 67.0),
        ("explicit.stat_4220027924", 30.0),  # cold (sorted before fire on tie)
        ("explicit.stat_3372524247", 33.0),
    ]


def test_weight_override_can_zero_a_category(clipboard_dir: Path, stats_index: StatsIndex) -> None:
    item = _boots(clipboard_dir, stats_index)
    score = score_item(item, {"boots": {"movement_speed": 0.0}})
    assert score.score == 20.7
    assert all(entry.modifier.stat_id != "explicit.stat_2250533757" for entry in score.ranked)


def test_select_query_mods_without_canonical_index_returns_empty(clipboard_dir: Path) -> None:
    item = _boots(clipboard_dir, None)
    score = score_item(item)
    assert score.score == 35.7
    assert select_query_mods(score, top_k=4, similarity_ratio=0.8) == []


def test_select_query_mods_small_values_get_minimum_one() -> None:
    modifier = Modifier(
        kind=ModifierKind.EXPLICIT,
        text="+1 to Level of all Skill Gems",
        stat_id="explicit.stat_test",
        values=[1.0],
    )
    item = _boots(Path("tests/fixtures/clipboard"), None).model_copy(update={"modifiers": [modifier], "slot": "amulet"})
    score = score_item(item, slot="gloves")
    selected = select_query_mods(score, top_k=4, similarity_ratio=0.8)
    assert len(selected) == 1
    assert selected[0][1].min_value == 1.0


def test_score_mod_descriptions_matches_item_scoring_and_cleans_markup() -> None:
    descriptions = [
        "+91 to maximum Life",
        "41% increased [Evasion] and [EnergyShield|Energy Shield]",
        "13.9 Life Regeneration per second",
        "+16% to [Resistances|Lightning Resistance]",
        "+6 to [Dexterity|Dexterity]",
    ]
    assert score_mod_descriptions(descriptions, slot="boots") == 16.0
    assert score_mod_descriptions([], slot="boots") == 0.0
    assert score_mod_descriptions(["+137 to maximum Life"], slot="boots") == 7.5


def test_power_score_includes_crafted_and_desecrated_mods() -> None:
    crafted = Modifier(
        kind=ModifierKind.CRAFTED,
        text="+31% to Cold Resistance",
        values=[31.0],
    )
    explicit = Modifier(
        kind=ModifierKind.EXPLICIT,
        text="+91 to maximum Life",
        values=[91.0],
    )
    item = _boots(Path("tests/fixtures/clipboard"), None).model_copy(
        update={"modifiers": [explicit, crafted], "slot": "boots"}
    )
    assert score_item(item).score == 7.5  # apenas explícitos (como antes)
    assert score_item(item, kinds=POWER_MOD_KINDS).score == pytest.approx(12.1)


def test_plan_rare_attempts_full_ladder(clipboard_dir: Path, stats_index: StatsIndex) -> None:
    item = _boots(clipboard_dir, stats_index)
    attempts = plan_rare_attempts(score_item(item), PricingSection())
    assert [(attempt.level, attempt.label) for attempt in attempts] == [
        (0, "4 mods @ 80%"),
        (1, "3 mods @ 70%"),
        (2, "2 mods @ 60%"),
        (3, "base + raridade (sem mods)"),
    ]
    assert [(f.stat_id, f.min_value) for f in attempts[0].stat_filters] == [
        ("explicit.stat_2250533757", 24.0),
        ("explicit.stat_3299347043", 67.0),
        ("explicit.stat_4220027924", 30.0),
        ("explicit.stat_3372524247", 33.0),
    ]
    assert [(f.stat_id, f.min_value) for f in attempts[1].stat_filters] == [
        ("explicit.stat_2250533757", 21.0),
        ("explicit.stat_3299347043", 58.0),
        ("explicit.stat_4220027924", 26.0),
    ]
    assert [(f.stat_id, f.min_value) for f in attempts[2].stat_filters] == [
        ("explicit.stat_2250533757", 18.0),
        ("explicit.stat_3299347043", 50.0),
    ]
    assert attempts[3].stat_filters == []


def test_plan_rare_attempts_only_base_when_no_usable_mods(clipboard_dir: Path) -> None:
    item = _boots(clipboard_dir, None)
    attempts = plan_rare_attempts(score_item(item), PricingSection())
    assert len(attempts) == 1
    assert attempts[0].label == "base + raridade (sem mods)"
    assert attempts[0].stat_filters == []


def test_weapon_leech_prioritizes_life_over_mana_and_ignores_property_lines(
    clipboard_dir: Path, stats_index: StatsIndex
) -> None:
    item = parse_clipboard((clipboard_dir / "rare_mace_dusk_ram.txt").read_text(encoding="utf-8"), stats_index)
    assert len(item.explicit_mods) == 4
    score = score_item(item, slot="weapon")
    assert [(entry.modifier.stat_id, entry.contribution) for entry in score.ranked] == [
        ("explicit.stat_1037193709", 8.0),
        ("explicit.stat_55876295", 6.0),
        ("explicit.stat_669069897", 3.0),
    ]
    assert all(entry.modifier.stat_id for entry in score.ranked)
    assert all("Damage:" not in entry.modifier.text for entry in score.ranked)
    selected = select_query_mods(score, top_k=2, similarity_ratio=0.6)
    assert [(stat_filter.stat_id, stat_filter.min_value) for _, stat_filter in selected] == [
        ("explicit.stat_1037193709", 10.0),
        ("explicit.stat_55876295", 5.0),
    ]
    life_leech = Modifier(kind=ModifierKind.EXPLICIT, text="Leeches 9.4% of Physical Damage as Life", values=[9.4])
    mana_leech = Modifier(kind=ModifierKind.EXPLICIT, text="Leeches 6.71% of Physical Damage as Mana", values=[6.71])
    assert classify_mod_categories(life_leech) == {"life_leech"}
    assert classify_mod_categories(mana_leech) == {"mana_leech"}


def test_value_factor_and_categories() -> None:
    assert value_factor({"movement_speed"}, [30.0]) == 1.5
    assert value_factor({"movement_speed"}, [25.0]) == 1.25
    assert value_factor({"movement_speed"}, [24.0]) == 1.0
    assert value_factor({"maximum_life"}, [80.0]) == 1.25
    assert value_factor({"maximum_life"}, [50.0]) == 1.1
    assert value_factor({"elemental_resistance"}, [30.0]) == 1.15
    assert value_factor({"gem_levels"}, [2.0]) == 1.5
    assert value_factor({"gem_levels"}, [1.0]) == 1.25
    assert value_factor({"defences"}, [99.0]) == 1.0
    assert value_factor({"defences"}, [100.0]) == 1.1

    mod = Modifier(kind=ModifierKind.EXPLICIT, text="30% increased Movement Speed", values=[30.0])
    assert classify_mod_categories(mod) == {"movement_speed"}
    hybrid = Modifier(kind=ModifierKind.EXPLICIT, text="Adds 5 to 12 Physical Damage", values=[5.0, 12.0])
    assert classify_mod_categories(hybrid) == {"damage", "added_damage"}
    res = Modifier(kind=ModifierKind.EXPLICIT, text="+42% to Fire Resistance", values=[42.0])
    assert "elemental_resistance" in classify_mod_categories(res)
