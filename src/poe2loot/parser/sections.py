"""Quebra do texto do clipboard em seções e leitura do cabeçalho do item."""

from __future__ import annotations

from dataclasses import dataclass, field

from poe2loot.models.item import ItemRarity

SECTION_SEPARATOR = "--------"


@dataclass
class HeaderInfo:
    item_class: str = ""
    rarity: ItemRarity = ItemRarity.UNKNOWN
    name: str = ""
    base_type: str = ""
    extra_flags: list[str] = field(default_factory=list)
    extra_lines: list[str] = field(default_factory=list)


def normalize_text(text: str) -> str:
    """Normaliza quebras de linha/whitespace do clipboard sem alterar o conteúdo semântico."""
    cleaned = text.replace("\ufeff", "").replace("\r\n", "\n").replace("\r", "\n")
    lines = [line.rstrip() for line in cleaned.split("\n")]
    while lines and not lines[-1]:
        lines.pop()
    while lines and not lines[0]:
        lines.pop(0)
    return "\n".join(lines)


def split_sections(text: str) -> list[list[str]]:
    """Divide o texto por linhas '--------', removendo linhas vazias."""
    sections: list[list[str]] = [[]]
    for raw in text.split("\n"):
        line = raw.strip()
        if line == SECTION_SEPARATOR:
            sections.append([])
        elif line:
            sections[-1].append(line)
    return [section for section in sections if section]


def parse_header(section: list[str]) -> HeaderInfo:
    """Interpreta a primeira seção: Item Class, Rarity, nome e base type."""
    info = HeaderInfo()
    remaining: list[str] = []
    for line in section:
        lower = line.lower()
        if lower.startswith("item class:"):
            info.item_class = line.split(":", 1)[1].strip()
        elif lower.startswith("rarity:"):
            info.rarity = ItemRarity.from_text(line.split(":", 1)[1])
        else:
            remaining.append(line)

    flag_words = {"unidentified", "corrupted", "mirrored", "split", "fractured", "sanctified", "twice corrupted"}
    for line in remaining:
        if line.lower() in flag_words:
            info.extra_flags.append(line)
        elif not info.name:
            info.name = line
        elif not info.base_type:
            info.base_type = line
        else:
            info.extra_lines.append(line)
    return info
