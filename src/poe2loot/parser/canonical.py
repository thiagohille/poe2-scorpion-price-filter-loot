"""Canonicalização de mods: texto do jogo → stat id do /data/stats do Trade2."""

from __future__ import annotations

import re
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from typing import Any

from poe2loot.models.item import STAT_GROUP_BY_KIND, Modifier

MARKUP_RE = re.compile(r"\[([^\]|]+)\|[^\]]+\]")
NUMBER_GROUP = r"([+-]?\d+(?:\.\d+)?)"
@dataclass(frozen=True)
class CompiledTemplate:
    stat_id: str
    template: str
    regex: re.Pattern[str]
    local_scope: str | None = None  # None=global; "defence"/"weapon"=variante (Local)


#: Escopo das variantes `(Local)` do /data/stats: defesa em peças de armadura/escudo, arma em armas.
def local_scope_for_template(template: str) -> str:
    low = template.lower()
    if "attack speed" in low or "accuracy rating" in low:
        return "weapon"
    if any(keyword in low for keyword in ("armour", "evasion", "energy shield", "block chance")):
        return "defence"
    return "local"


def local_scope_for_slot(slot: str | None) -> str | None:
    """Escopo local permitido para o slot do item (None = só variantes globais)."""
    if slot == "weapon":
        return "weapon"
    if slot in {"boots", "gloves", "helmet", "body_armour", "offhand"}:
        return "defence"
    return None


@dataclass(frozen=True)
class StatMatch:
    stat_id: str
    template: str
    group: str
    values: list[float]


def strip_markup(text: str) -> str:
    """'[Allies|Allies]' -> 'Allies'."""
    return MARKUP_RE.sub(r"\1", text)


def normalize_ws(text: str) -> str:
    return re.sub(r"\s+", " ", strip_markup(text).replace("\n", " ")).strip()


def compile_template(template: str) -> re.Pattern[str]:
    """Compila um template do /data/stats trocando '#' por grupo numérico."""
    norm = normalize_ws(template)
    tokens: list[str] = []
    index = 0
    while index < len(norm):
        char = norm[index]
        if char == "#":
            tokens.append(NUMBER_GROUP)
        elif char == " ":
            if not tokens or tokens[-1] != r"\s+":
                tokens.append(r"\s+")
        elif char in "+-" and index + 1 < len(norm) and norm[index + 1] == "#":
            # O sinal faz parte do número capturado pelo '#'.
            pass
        else:
            tokens.append(re.escape(char))
        index += 1
    while tokens and tokens[0] == r"\s+":
        tokens.pop(0)
    while tokens and tokens[-1] == r"\s+":
        tokens.pop()
    return re.compile("^" + "".join(tokens) + "$", re.IGNORECASE)


class StatsIndex:
    """Índice de templates de stats agrupados por tipo (explicit, implicit, rune...)."""

    def __init__(self, templates_by_group: Mapping[str, Sequence[CompiledTemplate]]) -> None:
        self._groups: dict[str, list[CompiledTemplate]] = {
            group: list(templates) for group, templates in templates_by_group.items()
        }

    @classmethod
    def from_trade_stats(cls, payload: Mapping[str, Any]) -> StatsIndex:
        """Constrói o índice a partir do JSON de GET /api/trade2/data/stats."""
        groups: dict[str, list[CompiledTemplate]] = {}
        for group in payload.get("result", []):
            group_id = str(group.get("id", ""))
            templates: list[CompiledTemplate] = []
            for entry in group.get("entries", []):
                stat_id = entry.get("id")
                text = entry.get("text")
                if not stat_id or not text:
                    continue
                raw_text = str(text)
                local_scope: str | None = None
                pattern_text = raw_text
                if raw_text.endswith(" (Local)"):
                    pattern_text = raw_text[: -len(" (Local)")]
                    local_scope = local_scope_for_template(pattern_text)
                try:
                    pattern = compile_template(pattern_text)
                except re.error:
                    continue
                templates.append(CompiledTemplate(str(stat_id), raw_text, pattern, local_scope))
            groups[group_id] = templates
        return cls(groups)

    @classmethod
    def from_stats_payload(cls, payload: Mapping[str, Any]) -> StatsIndex:
        return cls.from_trade_stats(payload)

    def group_names(self) -> list[str]:
        return list(self._groups)

    def group_size(self, group: str) -> int:
        return len(self._groups.get(group, []))

    def match(
        self,
        text: str,
        preferred_groups: Sequence[str] = (),
        *,
        local_scope: str | None = None,
    ) -> StatMatch | None:
        norm = normalize_ws(text)
        order: list[str] = []
        for group in preferred_groups:
            if group in self._groups and group not in order:
                order.append(group)
        for group in self._groups:
            if group not in order:
                order.append(group)
        for group in order:
            global_hit: StatMatch | None = None
            for template in self._groups.get(group, []):
                if template.local_scope is not None and template.local_scope != local_scope:
                    continue
                found = template.regex.match(norm)
                if not found:
                    continue
                values: list[float] = []
                for raw in found.groups():
                    if raw is None:
                        continue
                    try:
                        values.append(float(raw))
                    except ValueError:
                        continue
                hit = StatMatch(stat_id=template.stat_id, template=template.template, group=group, values=values)
                if template.local_scope is not None:
                    return hit  # variante (Local) tem prioridade quando o item permite
                if global_hit is None:
                    global_hit = hit
            if global_hit is not None:
                return global_hit
        return None


#: O texto do jogo às vezes usa termos que o /data/stats normaliza diferente.
#: Ex.: "50% reduced Presence Area of Effect" → stat "#% increased Presence Area of Effect" com valor -50.
SYNONYM_REWRITES: tuple[tuple[str, str], ...] = (
    (" reduced ", " increased "),
    (" less ", " more "),
)


def _match_with_synonyms(
    text: str,
    preferred_groups: Sequence[str],
    index: StatsIndex,
    *,
    local_scope: str | None = None,
) -> tuple[StatMatch, bool] | None:
    norm = normalize_ws(text)
    lower = f" {norm.lower()} "
    for source, target in SYNONYM_REWRITES:
        if source in lower:
            rewritten = re.sub(re.escape(source), target, f" {norm} ", flags=re.IGNORECASE).strip()
            found = index.match(rewritten, preferred_groups, local_scope=local_scope)
            if found is not None:
                return found, True
    return None


def canonicalize_modifiers(
    modifiers: Sequence[Modifier],
    index: StatsIndex,
    *,
    local_scope: str | None = None,
) -> int:
    """Preenche stat_id/template/values dos mods; retorna a quantidade sem correspondência."""
    unknown = 0
    for modifier in modifiers:
        preferred: list[str] = []
        group = STAT_GROUP_BY_KIND.get(modifier.kind)
        if group:
            preferred.append(group)
        match = index.match(modifier.text, preferred, local_scope=local_scope)
        negate = False
        if match is None:
            synonym = _match_with_synonyms(modifier.text, preferred, index, local_scope=local_scope)
            if synonym is not None:
                match, negate = synonym
        if match is None:
            if any(char.isdigit() for char in modifier.text):
                unknown += 1
            continue
        modifier.stat_id = match.stat_id
        modifier.template = match.template
        if match.values:
            modifier.values = [-abs(value) for value in match.values] if negate else match.values
        elif negate:
            modifier.values = [-abs(value) for value in modifier.values]
    return unknown
