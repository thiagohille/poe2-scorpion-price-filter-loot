"""Modelos de item: texto do clipboard do PoE 2 → estrutura tipada."""

from __future__ import annotations

import hashlib
from enum import StrEnum

from pydantic import BaseModel, Field


class ItemRarity(StrEnum):
    NORMAL = "Normal"
    MAGIC = "Magic"
    RARE = "Rare"
    UNIQUE = "Unique"
    CURRENCY = "Currency"
    GEM = "Gem"
    DIVINATION_CARD = "Divination Card"
    UNKNOWN = "Unknown"

    @classmethod
    def from_text(cls, value: str) -> ItemRarity:
        cleaned = value.strip()
        for member in cls:
            if member.value.lower() == cleaned.lower():
                return member
        return cls.UNKNOWN


class ItemFamily(StrEnum):
    """Família de precificação (roteia a estratégia do Pricing Engine)."""

    UNIQUE = "unique"
    RARE_GEAR = "rare_gear"
    COMMODITY = "commodity"
    WAYSTONE = "waystone"
    TABLET = "tablet"
    GEM = "gem"
    UNKNOWN = "unknown"


class ModifierKind(StrEnum):
    IMPLICIT = "implicit"
    EXPLICIT = "explicit"
    ENCHANT = "enchant"
    RUNE = "rune"
    FRACTURED = "fractured"
    CRAFTED = "crafted"
    DESECRATED = "desecrated"
    SANCTUM = "sanctum"
    SKILL = "skill"
    UNKNOWN = "unknown"


#: Mapeia o tipo do modificador (texto do jogo) para o grupo de stats do /data/stats do Trade2.
STAT_GROUP_BY_KIND: dict[ModifierKind, str] = {
    ModifierKind.IMPLICIT: "implicit",
    ModifierKind.EXPLICIT: "explicit",
    ModifierKind.ENCHANT: "enchant",
    ModifierKind.RUNE: "rune",
    ModifierKind.FRACTURED: "fractured",
    ModifierKind.CRAFTED: "crafted",
    ModifierKind.DESECRATED: "desecrated",
    ModifierKind.SANCTUM: "sanctum",
    ModifierKind.SKILL: "skill",
}


class Modifier(BaseModel):
    """Uma linha de stat modificadora (prefixo/sufixo/implícito/etc.)."""

    kind: ModifierKind = ModifierKind.EXPLICIT
    text: str
    stat_id: str | None = None
    template: str | None = None
    values: list[float] = Field(default_factory=list)
    ranges: list[tuple[float, float]] = Field(default_factory=list)
    tier: int | None = None
    affix_kind: str | None = None
    mod_name: str | None = None
    tags: list[str] = Field(default_factory=list)
    raw_lines: list[str] = Field(default_factory=list)

    @property
    def primary_value(self) -> float | None:
        return self.values[0] if self.values else None


class ParsedItem(BaseModel):
    """Item do PoE 2 estruturado a partir do texto copiado no jogo."""

    item_class: str = ""
    rarity: ItemRarity = ItemRarity.UNKNOWN
    name: str = ""
    base_type: str = ""
    family: ItemFamily = ItemFamily.UNKNOWN
    slot: str | None = None

    item_level: int | None = None
    quality: int | None = None
    stack_size: int | None = None
    max_stack_size: int | None = None
    waystone_tier: int | None = None
    area_level: int | None = None
    gem_level: int | None = None
    sockets: int | None = None
    rune_sockets: int | None = None
    augment_sockets: int | None = None
    spirit: int | None = None
    soul_cores: list[str] = Field(default_factory=list)

    requirements: dict[str, float] = Field(default_factory=dict)
    weapon: dict[str, float] = Field(default_factory=dict)
    defences: dict[str, float] = Field(default_factory=dict)
    properties: dict[str, str] = Field(default_factory=dict)

    flags: list[str] = Field(default_factory=list)
    modifiers: list[Modifier] = Field(default_factory=list)
    flavour_text: list[str] = Field(default_factory=list)
    note: str | None = None
    unknown_lines: list[str] = Field(default_factory=list)
    warnings: list[str] = Field(default_factory=list)
    raw_text: str = ""

    @property
    def display_name(self) -> str:
        if self.rarity in (ItemRarity.UNIQUE, ItemRarity.RARE, ItemRarity.MAGIC) and self.name:
            return self.name
        return self.base_type or self.name

    @property
    def explicit_mods(self) -> list[Modifier]:
        return [m for m in self.modifiers if m.kind == ModifierKind.EXPLICIT]

    @property
    def stack_quantity(self) -> int:
        return self.stack_size or 1

    def has_flag(self, flag: str) -> bool:
        wanted = flag.lower()
        return any(f.lower() == wanted for f in self.flags)

    def fingerprint(self) -> str:
        """Hash do texto normalizado (usado para cache/deduplicação entre sessões)."""
        normalized = "\n".join(line.strip() for line in self.raw_text.splitlines() if line.strip())
        return hashlib.sha256(normalized.encode("utf-8")).hexdigest()
