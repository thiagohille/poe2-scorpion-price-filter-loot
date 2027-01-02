"""Fachada do parser de itens do PoE 2 (texto EN do clipboard → ParsedItem)."""

from __future__ import annotations

import re

from poe2loot.item_catalog import infer_base_type
from poe2loot.models.item import ItemRarity, Modifier, ParsedItem
from poe2loot.parser.canonical import StatsIndex, canonicalize_modifiers, local_scope_for_slot
from poe2loot.parser.families import classify_family, detect_slot
from poe2loot.parser.modifiers import parse_mod_section
from poe2loot.parser.properties import (
    add_flag,
    apply_properties,
    is_flag_section,
    looks_like_properties,
)
from poe2loot.parser.sections import normalize_text, parse_header, split_sections

TIER_IN_NAME_RE = re.compile(r"\(Tier\s+(\d+)\)", re.IGNORECASE)
LEVEL_IN_NAME_RE = re.compile(r"\(Level\s+(\d+)\)", re.IGNORECASE)
HELP_PREFIXES = (
    "right click",
    "shift click",
    "ctrl click",
    "alt click",
    "can be exchanged",
    "can only ",
    "sell this item",
    "open ",
    "place ",
    "this item",
)


def _looks_like_help_text(first_line: str) -> bool:
    lower = first_line.strip().lower()
    return any(lower.startswith(prefix) for prefix in HELP_PREFIXES)


def parse_clipboard(text: str, stats_index: StatsIndex | None = None) -> ParsedItem:
    """Converte o texto bruto copiado no jogo em ParsedItem; levanta ValueError se vazio."""
    normalized = normalize_text(text)
    if not normalized.strip():
        raise ValueError("texto do clipboard vazio")
    sections = split_sections(normalized)
    if not sections:
        raise ValueError("texto do clipboard sem seções")

    header = parse_header(sections[0])
    base_type = header.base_type
    if not base_type and header.rarity in (ItemRarity.NORMAL, ItemRarity.MAGIC, ItemRarity.RARE):
        # Itens mágicos/normais vêm só com o nome no clipboard; a base é inferida pelo catálogo
        # (ex.: "Shanking Emerald" → "Emerald"; "Baronness' Havoc Raiment of the Antitoxin" → "Havoc Raiment").
        base_type = infer_base_type(header.name) or ""
    item = ParsedItem(
        item_class=header.item_class,
        rarity=header.rarity,
        name=header.name,
        base_type=base_type,
        raw_text=normalized,
    )
    for flag in header.extra_flags:
        add_flag(item, flag)
    item.unknown_lines.extend(header.extra_lines)

    for section in sections[1:]:
        first = section[0].strip()
        if is_flag_section(section):
            for line in section:
                add_flag(item, line)
            continue
        if first.startswith('"'):
            item.flavour_text.extend(section)
            continue
        if first.lower().startswith("note:"):
            item.note = first.split(":", 1)[1].strip()
            continue
        if _looks_like_help_text(first):
            continue
        if looks_like_properties(section):
            apply_properties(section, item)
            continue
        item.modifiers.extend(parse_mod_section(section))

    if item.waystone_tier is None:
        found = TIER_IN_NAME_RE.search(f"{item.name} {item.base_type}")
        if found:
            item.waystone_tier = int(found.group(1))
    if item.gem_level is None:
        found = LEVEL_IN_NAME_RE.search(f"{item.name} {item.base_type}")
        if found and "gem" in f"{item.item_class} {item.name} {item.base_type}".lower():
            item.gem_level = int(found.group(1))

    item.family = classify_family(item)
    item.slot = detect_slot(item)

    if stats_index is not None:
        unknown = canonicalize_modifiers(
            item.modifiers, stats_index, local_scope=local_scope_for_slot(item.slot)
        )
        if unknown:
            item.warnings.append(f"{unknown} modificador(es) sem stat_id canônico")
        item.warnings.extend(_value_count_mismatches(item.modifiers))
    return item


def _value_count_mismatches(modifiers: list[Modifier]) -> list[str]:
    warnings: list[str] = []
    for modifier in modifiers:
        if modifier.template and modifier.template.count("#") not in (0, len(modifier.values)):
            warnings.append(f"valores incompatíveis com o template em: {modifier.text}")
    return warnings
