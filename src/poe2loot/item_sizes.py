"""Tamanhos padrão de itens na stash do PoE 2 (prior de validação da pegada/footprint).

Fonte: wiki oficial de PoE 2 / banco de bases (poe2db.wiki/db/items), consultada em 26/12/2026:
- Body Armour 2x3; Helm/Boots/Gloves 2x2; Quiver 2x3; Belt 2x1; Ring/Amulet 1x1; Flask 1x2;
- 2H weapons (bow, crossbow, quarterstaff, staff, 2h sword/axe/mace) 2x4;
- 1H weapons variam (1x3, 1x4 ou 2x3 conforme a base); Shields variam (2x2, 2x3, 2x4);
- Currency / Jewels / Waystones / Tablets / Charms: 1x1.

Usado para VALIDAR a pegada detectada pelo destaque verde (e sinalizar suspeitas), nunca para
adivinhar e pular células sem evidência (texto do clipboard + destaque/adjacência).
"""

from __future__ import annotations

import re
from dataclasses import dataclass

SIZE_1X1: tuple[int, int] = (1, 1)


@dataclass(frozen=True)
class ExpectedSizes:
    """Dimensões (largura, altura) plausíveis para a classe; `exact` indica tamanho único conhecido."""

    sizes: tuple[tuple[int, int], ...]
    exact: bool

    def accepts(self, width: int, height: int) -> bool:
        return (width, height) in self.sizes


#: Item Class (texto EN do clipboard) em minúsculas -> tamanhos plausíveis (largura, altura).
CLASS_SIZES: dict[str, ExpectedSizes] = {
    "body armours": ExpectedSizes(((2, 3),), True),
    "helmets": ExpectedSizes(((2, 2),), True),
    "gloves": ExpectedSizes(((2, 2),), True),
    "boots": ExpectedSizes(((2, 2),), True),
    "quivers": ExpectedSizes(((2, 3),), True),
    "belts": ExpectedSizes(((2, 1),), True),
    "rings": ExpectedSizes((SIZE_1X1,), True),
    "amulets": ExpectedSizes((SIZE_1X1,), True),
    "jewels": ExpectedSizes((SIZE_1X1,), True),
    "flasks": ExpectedSizes(((1, 2),), True),
    "shields": ExpectedSizes(((2, 2), (2, 3), (2, 4)), False),
    "foci": ExpectedSizes(((2, 2), (2, 3)), False),
    "bows": ExpectedSizes(((2, 4),), True),
    "crossbows": ExpectedSizes(((2, 4),), True),
    "quarterstaves": ExpectedSizes(((2, 4),), True),
    "staves": ExpectedSizes(((2, 4), (2, 3)), False),
    "two hand swords": ExpectedSizes(((2, 4),), True),
    "two hand axes": ExpectedSizes(((2, 4),), True),
    "two hand maces": ExpectedSizes(((2, 4),), True),
    "one hand swords": ExpectedSizes(((2, 3), (1, 3)), False),
    "one hand axes": ExpectedSizes(((2, 3), (1, 3)), False),
    "one hand maces": ExpectedSizes(((2, 3), (1, 3)), False),
    "spears": ExpectedSizes(((2, 3), (1, 3)), False),
    "flails": ExpectedSizes(((2, 3), (1, 3)), False),
    "wands": ExpectedSizes(((1, 3),), True),
    "sceptres": ExpectedSizes(((2, 3),), True),
    "daggers": ExpectedSizes(((1, 3),), True),
    "claws": ExpectedSizes(((1, 3),), False),
    "talismans": ExpectedSizes(((2, 2),), True),  # arma de duas mãos 2x2 (Spiny Talisman etc.)
    "stackable currency": ExpectedSizes((SIZE_1X1,), True),
    "waystones": ExpectedSizes((SIZE_1X1,), True),
    "precursor tablets": ExpectedSizes((SIZE_1X1,), True),
    "uncut gems": ExpectedSizes((SIZE_1X1,), True),
    "skill gems": ExpectedSizes((SIZE_1X1,), True),
    "support gems": ExpectedSizes((SIZE_1X1,), True),
}

#: Palavras-chave da BASE TYPE (nome do tipo do item) que indicam a categoria e o tamanho padrão.
#: Ex.: "Woven Cap", "Archon Crown", "Shaded Mask", "Bone Helm" → cabeça 2x2.
BASE_KEYWORD_SIZES: tuple[tuple[tuple[str, ...], tuple[int, int]], ...] = (
    (
        (
            "cap",
            "crown",
            "helm",
            "mask",
            "circlet",
            "hood",
            "visage",
            "bascinet",
            "coif",
            "sallet",
            "tiara",
            "diadem",
            "hat",
        ),
        (2, 2),
    ),
    (
        (
            "cuirass",
            "vest",
            "mail",
            "robe",
            "raiment",
            "carapace",
            "brigandine",
            "jerkin",
            "garb",
            "tunic",
            "coat",
            "plate",
        ),
        (2, 3),
    ),
    (("gloves", "gauntlets", "mitts", "bracers", "grips", "handwraps", "wraps"), (2, 2)),
    (("boots", "greaves", "slippers", "sandals", "shoes", "treads", "sabatons", "striders"), (2, 2)),
    (("quiver",), (2, 3)),
    (("belt", "sash", "girdle"), (2, 1)),
    (("bow", "crossbow", "quarterstaff", "staff", "maul", "longsword", "greatsword"), (2, 4)),
    (("wand",), (1, 3)),
    (("sceptre",), (2, 3)),
)


def expected_sizes_by_base(base_type: str) -> ExpectedSizes | None:
    """Infere o tamanho pela base type (ex.: Cap/Crown/Helm/Mask → 2x2). Retorna None se ambíguo."""
    text = base_type.strip().lower()
    if not text:
        return None
    for keywords, size in BASE_KEYWORD_SIZES:
        if any(re.search(rf"\b{re.escape(keyword)}\b", text) for keyword in keywords):
            return ExpectedSizes((size,), True)
    return None


def expected_sizes_for_item(
    item_class: str,
    base_type: str = "",
    name: str | None = None,
    rarity: str | None = None,
) -> ExpectedSizes | None:
    """Prior combinado: tamanho exato do catálogo do jogo (base/unique); senão classe; senão base."""
    from poe2loot.item_catalog import catalog_size

    exact = catalog_size(name=name, base_type=base_type, rarity=rarity)
    if exact is not None:
        return ExpectedSizes((exact,), True)
    by_class = expected_sizes(item_class)
    if by_class is not None:
        return by_class
    return expected_sizes_by_base(base_type)


def footprint_matches_item(item_class: str, base_type: str, width: int, height: int) -> bool | None:
    """True/False se a pegada (largura, altura) é compatível com classe/base; None se desconhecido."""
    expected = expected_sizes_for_item(item_class, base_type)
    if expected is None:
        return None
    return expected.accepts(width, height)


#: Classes cujo tamanho de stash não é fixo (ex.: charms e joias são 1x1; charms usam classe "Charms"?).
GENERIC_1X1_KEYWORDS: tuple[str, ...] = (
    "currency",
    "charm",
    "waystone",
    "tablet",
    "uncut",
    "soul core",
    "essence",
    "rune",
)


def expected_sizes(item_class: str) -> ExpectedSizes | None:
    """Retorna o esperado da wiki para a classe; None se desconhecida."""
    key = item_class.strip().lower()
    if key in CLASS_SIZES:
        return CLASS_SIZES[key]
    if any(keyword in key for keyword in GENERIC_1X1_KEYWORDS):
        return ExpectedSizes((SIZE_1X1,), False)
    return None


def footprint_matches_class(item_class: str, width: int, height: int) -> bool | None:
    """True/False se a pegada (largura, altura) é compatível com a classe; None se classe desconhecida."""
    expected = expected_sizes(item_class)
    if expected is None:
        return None
    return expected.accepts(width, height)
