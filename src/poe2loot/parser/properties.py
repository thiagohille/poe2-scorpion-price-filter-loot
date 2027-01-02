"""Propriedades do item: qualidade, dano, defesas, requisitos, sockets, item level etc."""

from __future__ import annotations

import re

from poe2loot.models.item import ParsedItem

FLAG_MAP: dict[str, str] = {
    "corrupted": "corrupted",
    "mirrored": "mirrored",
    "unidentified": "unidentified",
    "split": "split",
    "fractured": "fractured",
    "sanctified": "sanctified",
    "twice corrupted": "twice_corrupted",
}

PROPERTY_PREFIXES: tuple[str, ...] = (
    "quality:",
    "physical damage:",
    "elemental damage:",
    "cold damage:",
    "fire damage:",
    "lightning damage:",
    "chaos damage:",
    "critical strike chance:",
    "critical hit chance:",
    "attacks per second:",
    "reload time:",
    "armour:",
    "evasion rating:",
    "energy shield:",
    "ward:",
    "runic ward:",
    "block chance:",
    "spirit:",
    "grants skill:",
    "revives available:",
    "monster effectiveness:",
    "waystone drop chance:",
    "requires:",
    "requirements:",
    "level:",
    "str:",
    "dex:",
    "int:",
    "sockets:",
    "rune sockets:",
    "augment sockets:",
    "item level:",
    "stack size:",
    "waystone tier:",
    "area level:",
    "gem level:",
    "experience:",
    "gold:",
    "item quantity:",
    "item rarity:",
    "monster pack size:",
    "monster level:",
    "revives:",
)

NUMBER_RE = re.compile(r"-?\d+(?:\.\d+)?")
PAIR_RE = re.compile(r"([\d.,]+)\s*[-–]\s*([\d.,]+)")
PROPERTY_LINE_RE = re.compile(r"^[A-Za-z][A-Za-z0-9 ()/'%+\-]{0,60}:\s*")


def is_flag_section(lines: list[str]) -> bool:
    return bool(lines) and all(line.strip().lower() in FLAG_MAP for line in lines)


def looks_like_properties(lines: list[str]) -> bool:
    """True se todas as linhas da seção são `Chave: valor` (propriedades/requisitos).

    Ser tolerante a chaves novas (ex.: `Runic Ward:`, `Grants Skill:`) evita que uma
    linha de propriedade desconhecida derrube a seção inteira e vire "mod" falso.
    """
    cleaned = [line.strip() for line in lines if line.strip()]
    if not cleaned:
        return False
    return all(PROPERTY_LINE_RE.match(line) for line in cleaned)


def _to_float(value: str) -> float | None:
    cleaned = value.replace(",", "")
    match = NUMBER_RE.search(cleaned)
    return float(match.group(0)) if match else None


def _to_int(value: str) -> int | None:
    number = _to_float(value)
    return int(number) if number is not None else None


def _count_socket_letters(value: str) -> int:
    tokens = [token for token in re.split(r"[^A-Za-z]+", value) if token]
    single = [token for token in tokens if len(token) == 1]
    return len(single) if single else len(tokens)


def add_flag(item: ParsedItem, line: str) -> None:
    flag = FLAG_MAP.get(line.strip().lower())
    if flag and not item.has_flag(flag):
        item.flags.append(flag)


def apply_properties(lines: list[str], item: ParsedItem) -> None:
    """Aplica uma seção de propriedades/requisitos ao ParsedItem (in-place)."""
    in_requirements = False
    for raw in lines:
        line = raw.strip()
        if ":" not in line:
            item.unknown_lines.append(line)
            continue
        key_raw, value = line.split(":", 1)
        key = key_raw.strip().lower()
        value = value.strip()
        item.properties[key_raw.strip()] = value

        if key in ("requires", "requirements"):
            in_requirements = True
            _parse_inline_requirements(value, item)
            continue
        if key == "level":
            level = _to_int(value)
            if level is not None:
                if in_requirements:
                    item.requirements["level"] = float(level)
                elif "gem" in item.item_class.lower():
                    item.gem_level = level
                else:
                    # Item de nível baixo sem "Requires:" explícito continua sendo requisito.
                    item.requirements["level"] = float(level)
            continue
        if key in ("str", "dex", "int"):
            number = _to_int(value)
            if number is not None and in_requirements:
                item.requirements[key] = float(number)
            continue
        if key != "level":
            # Outras chaves encerram o bloco de requisitos.
            in_requirements = False
        _apply_property(key, value, item)

    _compute_weapon_dps(item)


def _parse_inline_requirements(value: str, item: ParsedItem) -> None:
    # Formatos reais do PoE 2: "Requires: Level 61, 81 (unmet) Dex" / "Level 48" /
    # "Level 65, 100 Str, 45 Int" / "Level 54, 20 (augmented) Str, 50 (augmented) Dex".
    pattern = r"(level|str|dex|int)\s*:?\s*(\d+)|(\d+)\s*(?:\((?:unmet|augmented)\)\s*)?(level|str|dex|int)\b"
    for match in re.finditer(pattern, value, re.IGNORECASE):
        if match.group(1):
            name, number = match.group(1), match.group(2)
        else:
            name, number = match.group(4), match.group(3)
        item.requirements[name.lower()] = float(number)


def _apply_property(key: str, value: str, item: ParsedItem) -> None:
    if key == "quality":
        item.quality = _to_int(value)
    elif key == "item level":
        item.item_level = _to_int(value)
    elif key == "stack size":
        match = re.match(r"\s*(\d+)\s*(?:/\s*(\d+))?", value)
        if match:
            item.stack_size = int(match.group(1))
            item.max_stack_size = int(match.group(2)) if match.group(2) else None
    elif key == "waystone tier":
        item.waystone_tier = _to_int(value)
    elif key == "area level":
        item.area_level = _to_int(value)
    elif key == "gem level":
        item.gem_level = _to_int(value)
    elif key == "spirit":
        item.spirit = _to_int(value)
    elif key == "physical damage":
        pair = PAIR_RE.search(value)
        if pair:
            low = _to_float(pair.group(1))
            high = _to_float(pair.group(2))
            if low is not None and high is not None:
                item.weapon["physical_min"] = low
                item.weapon["physical_max"] = high
    elif key in ("elemental damage", "cold damage", "fire damage", "lightning damage"):
        pairs = [(float(a.replace(",", "")), float(b.replace(",", ""))) for a, b in PAIR_RE.findall(value)]
        if pairs:
            item.weapon["elemental_min"] = item.weapon.get("elemental_min", 0.0) + sum(a for a, _ in pairs)
            item.weapon["elemental_max"] = item.weapon.get("elemental_max", 0.0) + sum(b for _, b in pairs)
    elif key == "chaos damage":
        pair = PAIR_RE.search(value)
        if pair:
            item.weapon["chaos_min"] = float(pair.group(1).replace(",", ""))
            item.weapon["chaos_max"] = float(pair.group(2).replace(",", ""))
    elif key in ("critical strike chance", "critical hit chance"):
        number = _to_float(value)
        if number is not None:
            item.weapon["crit_chance"] = number
    elif key == "attacks per second":
        number = _to_float(value)
        if number is not None:
            item.weapon["attacks_per_second"] = number
    elif key == "reload time":
        number = _to_float(value)
        if number is not None:
            item.weapon["reload_time"] = number
    elif key == "armour":
        number = _to_int(value)
        if number is not None:
            item.defences["armour"] = float(number)
    elif key == "evasion rating":
        number = _to_int(value)
        if number is not None:
            item.defences["evasion"] = float(number)
    elif key == "energy shield":
        number = _to_int(value)
        if number is not None:
            item.defences["energy_shield"] = float(number)
    elif key in ("ward", "runic ward"):
        number = _to_int(value)
        if number is not None:
            item.defences["ward"] = float(number)
    elif key == "block chance":
        number = _to_float(value)
        if number is not None:
            item.defences["block_chance"] = number
    elif key == "sockets":
        item.sockets = _count_socket_letters(value)
    elif key == "rune sockets":
        item.rune_sockets = _count_socket_letters(value)
    elif key == "augment sockets":
        item.augment_sockets = _count_socket_letters(value)


def _compute_weapon_dps(item: ParsedItem) -> None:
    aps = item.weapon.get("attacks_per_second")
    if not aps:
        return
    if "physical_min" in item.weapon and "physical_max" in item.weapon:
        avg = (item.weapon["physical_min"] + item.weapon["physical_max"]) / 2.0
        item.weapon["physical_dps"] = round(avg * aps, 2)
    if "elemental_min" in item.weapon and "elemental_max" in item.weapon:
        avg = (item.weapon["elemental_min"] + item.weapon["elemental_max"]) / 2.0
        item.weapon["elemental_dps"] = round(avg * aps, 2)
    if "chaos_min" in item.weapon and "chaos_max" in item.weapon:
        avg = (item.weapon["chaos_min"] + item.weapon["chaos_max"]) / 2.0
        item.weapon["chaos_dps"] = round(avg * aps, 2)
    total = sum(item.weapon.get(k, 0.0) for k in ("physical_dps", "elemental_dps", "chaos_dps"))
    if total:
        item.weapon["total_dps"] = round(total, 2)
