"""Parser de modificadores: cabeçalhos de afixo/tier, faixas de rolagem e valores numéricos."""

from __future__ import annotations

import re
from typing import Any

from poe2loot.models.item import Modifier, ModifierKind

MOD_RANGE_RE = re.compile(r"\(\s*([+-]?\d+(?:\.\d+)?)\s*[-–]\s*([+-]?\d+(?:\.\d+)?)\s*\)")
RANGE_ONLY_RE = re.compile(r"^\(\s*[+-]?\d+(?:\.\d+)?\s*[-–]\s*[+-]?\d+(?:\.\d+)?\s*\)$")
NUMBER_RE = re.compile(r"[+-]?\d+(?:\.\d+)?")
SUFFIX_KIND_RE = re.compile(r"\s*\((implicit|enchant|rune|crafted|fractured|desecrated|sanctum)\)\s*$", re.IGNORECASE)
TIER_RE = re.compile(r"\(\s*tier\s*:?\s*(\d+)\s*\)", re.IGNORECASE)
NAME_RE = re.compile(r'"([^"]+)"')

WORD_TO_KIND: dict[str, ModifierKind] = {
    "implicit": ModifierKind.IMPLICIT,
    "enchant": ModifierKind.ENCHANT,
    "rune": ModifierKind.RUNE,
    "crafted": ModifierKind.CRAFTED,
    "fractured": ModifierKind.FRACTURED,
    "desecrated": ModifierKind.DESECRATED,
    "sanctum": ModifierKind.SANCTUM,
}


def _kind_from_keywords(lower: str) -> ModifierKind:
    if "implicit" in lower:
        return ModifierKind.IMPLICIT
    if "enchant" in lower:
        return ModifierKind.ENCHANT
    if "rune" in lower or "augment" in lower:
        return ModifierKind.RUNE
    if "fractured" in lower:
        return ModifierKind.FRACTURED
    if "crafted" in lower:
        return ModifierKind.CRAFTED
    if "desecrated" in lower:
        return ModifierKind.DESECRATED
    if "sanctum" in lower:
        return ModifierKind.SANCTUM
    if "skill" in lower:
        return ModifierKind.SKILL
    return ModifierKind.EXPLICIT


def parse_mod_header(line: str) -> dict[str, Any]:
    """Interpreta uma linha '{ Prefix Modifier "Nome" (Tier 2) — Vida }' de forma tolerante."""
    inner = line.strip()
    if inner.startswith("{"):
        inner = inner[1:]
    if inner.endswith("}"):
        inner = inner[:-1]
    inner = inner.strip()
    lower = inner.lower()

    affix_kind: str | None = None
    if "prefix" in lower:
        affix_kind = "prefix"
    elif "suffix" in lower:
        affix_kind = "suffix"

    tier_match = TIER_RE.search(inner)
    name_match = NAME_RE.search(inner)
    tags: list[str] = []
    if "—" in inner:
        tag_part = inner.rsplit("—", 1)[1]
        tags = [part.strip() for part in tag_part.split(",") if part.strip()]
    elif "–" in inner:
        tag_part = inner.rsplit("–", 1)[1]
        tags = [part.strip() for part in tag_part.split(",") if part.strip()]

    return {
        "kind": _kind_from_keywords(lower),
        "affix_kind": affix_kind,
        "tier": int(tier_match.group(1)) if tier_match else None,
        "mod_name": name_match.group(1) if name_match else None,
        "tags": tags,
    }


def parse_mod_section(lines: list[str], default_kind: ModifierKind = ModifierKind.EXPLICIT) -> list[Modifier]:
    """Converte uma seção de mods em uma lista de Modifier (um por linha de stat)."""
    modifiers: list[Modifier] = []
    header: dict[str, Any] | None = None

    for raw in lines:
        line = raw.strip()
        if not line:
            continue
        if line.startswith("{") and line.endswith("}"):
            header = parse_mod_header(line)
            continue

        explicit_kind: ModifierKind | None = None
        suffix_match = SUFFIX_KIND_RE.search(line)
        if suffix_match:
            explicit_kind = WORD_TO_KIND.get(suffix_match.group(1).lower())
            line = line[: suffix_match.start()].rstrip()
            if not line:
                continue

        ranges = [(float(a), float(b)) for a, b in MOD_RANGE_RE.findall(line)]
        text = re.sub(r"\s+", " ", MOD_RANGE_RE.sub("", line)).strip()
        if not text or RANGE_ONLY_RE.match(line):
            if modifiers and ranges:
                modifiers[-1].ranges.extend(ranges)
            continue

        values = [float(token) for token in NUMBER_RE.findall(text)]
        kind = explicit_kind or (header["kind"] if header else None) or default_kind
        modifiers.append(
            Modifier(
                kind=kind,
                text=text,
                values=values,
                ranges=ranges,
                tier=header["tier"] if header else None,
                affix_kind=header["affix_kind"] if header else None,
                mod_name=header["mod_name"] if header else None,
                tags=list(header["tags"]) if header else [],
                raw_lines=[raw.strip()],
            )
        )
    return modifiers
