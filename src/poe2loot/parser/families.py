"""Classificação do item em família de precificação e slot (perfil de pesos)."""

from __future__ import annotations

from poe2loot.models.item import ItemFamily, ItemRarity, ParsedItem

GEAR_CLASS_KEYWORDS: tuple[str, ...] = (
    "armour",
    "armours",
    "helmet",
    "helmets",
    "gloves",
    "boots",
    "body",
    "shield",
    "shields",
    "focus",
    "foci",
    "ring",
    "rings",
    "amulet",
    "amulets",
    "belt",
    "belts",
    "jewel",
    "jewels",
    "quiver",
    "quivers",
    "sword",
    "swords",
    "axe",
    "axes",
    "mace",
    "maces",
    "bow",
    "bows",
    "crossbow",
    "crossbows",
    "wand",
    "wands",
    "staff",
    "staves",
    "quarterstaff",
    "quarterstaves",
    "sceptre",
    "sceptres",
    "dagger",
    "daggers",
    "claw",
    "claws",
    "spear",
    "spears",
    "flail",
    "flails",
    "talisman",
    "talismans",
)

GEM_CLASS_KEYWORDS: tuple[str, ...] = (
    "skill gem",
    "support gem",
    "meta gem",
    "lineage support gem",
    "gems",
)

COMMODITY_CLASS_KEYWORDS: tuple[str, ...] = (
    "currency",
    "stackable",
    "essence",
    "runes",
    "soul core",
    "soul cores",
    "fragment",
    "fragments",
    "expedition",
    "ritual",
    "delirium",
    "breach",
    "abyss",
    "sanctum",
    "relic",
    "relics",
    "idol",
    "idols",
    "omen",
    "omens",
    "distilled",
    "splinter",
    "shard",
    "catalyst",
    "forgemark",
    "verisium",
    "wombgift",
    "logbook",
    "invitation",
    "coin",
)


def classify_family(item: ParsedItem) -> ItemFamily:
    cls = item.item_class.lower()
    name_base = f"{item.name} {item.base_type}".lower()

    if item.rarity == ItemRarity.UNIQUE:
        return ItemFamily.UNIQUE
    if "waystone" in cls or "waystone" in name_base:
        return ItemFamily.WAYSTONE
    if "tablet" in cls or "tablet" in name_base:
        return ItemFamily.TABLET
    if item.rarity == ItemRarity.RARE and any(keyword in cls for keyword in GEAR_CLASS_KEYWORDS):
        return ItemFamily.RARE_GEAR
    if "uncut" in cls or "uncut" in name_base:
        return ItemFamily.COMMODITY
    if any(keyword in cls for keyword in GEM_CLASS_KEYWORDS):
        return ItemFamily.GEM
    if any(keyword in cls for keyword in COMMODITY_CLASS_KEYWORDS) or item.rarity == ItemRarity.CURRENCY:
        return ItemFamily.COMMODITY
    if item.stack_size is not None and not any(keyword in cls for keyword in GEAR_CLASS_KEYWORDS):
        return ItemFamily.COMMODITY
    return ItemFamily.UNKNOWN


def detect_slot(item: ParsedItem) -> str:
    """Retorna o perfil de pesos do item (boots, gloves, ..., weapon, generic)."""
    cls = item.item_class.lower()
    if "boots" in cls or "shoes" in cls:
        return "boots"
    if "gloves" in cls or "gauntlets" in cls or "mitts" in cls:
        return "gloves"
    if "helmet" in cls or "helm" in cls or "circlet" in cls or "mask" in cls or "hood" in cls or "crown" in cls:
        return "helmet"
    if any(keyword in cls for keyword in ("body armour", "body armours", "chest", "robe", "vest", "tunic", "coat")):
        return "body_armour"
    if "belt" in cls:
        return "belt"
    if "ring" in cls:
        return "ring"
    if "amulet" in cls:
        return "amulet"
    if "jewel" in cls:
        return "jewel"
    if "shield" in cls or "focus" in cls or "foci" in cls:
        return "offhand"
    if "flask" in cls or "charm" in cls:
        return "flask"
    if any(
        keyword in cls
        for keyword in (
            "sword",
            "axe",
            "mace",
            "bow",
            "crossbow",
            "wand",
            "staff",
            "quarterstaff",
            "sceptre",
            "dagger",
            "claw",
            "spear",
            "flail",
            "talisman",
            "weapon",
        )
    ):
        return "weapon"
    return "generic"
