from __future__ import annotations

from poe2loot.item_sizes import expected_sizes, footprint_matches_class, footprint_matches_item


def test_wiki_size_prior_for_common_classes() -> None:
    assert footprint_matches_class("Boots", 2, 2) is True
    assert footprint_matches_class("Boots", 2, 1) is False
    assert footprint_matches_class("Body Armours", 2, 3) is True
    assert footprint_matches_class("Quivers", 2, 3) is True
    assert footprint_matches_class("Belts", 2, 1) is True
    assert footprint_matches_class("Rings", 1, 1) is True
    assert footprint_matches_class("Flasks", 1, 2) is True
    assert footprint_matches_class("Quarterstaves", 2, 4) is True
    assert footprint_matches_class("Wands", 1, 3) is True
    assert footprint_matches_class("Shields", 2, 4) is True  # shields variam 2x2/2x3/2x4
    assert footprint_matches_class("Shields", 1, 1) is False
    assert footprint_matches_class("Stackable Currency", 1, 1) is True
    assert footprint_matches_class("Classe Desconhecida XYZ", 1, 1) is None


def test_headgear_aliases_cap_crown_helm_mask_are_2x2() -> None:
    for base in ("Woven Cap", "Archon Crown", "Shaded Mask", "Bone Helm", "Iron Circlet", "Silk Hood", "Golden Visage"):
        assert footprint_matches_item("", base, 2, 2) is True, base
        assert footprint_matches_item("", base, 2, 1) is False, base
    # Demais categorias por palavra-chave da base
    assert footprint_matches_item("", "Soldier Cuirass", 2, 3) is True
    assert footprint_matches_item("", "Utility Wraps", 2, 2) is True
    assert footprint_matches_item("", "Totemic Greaves", 2, 2) is True
    assert footprint_matches_item("", "Toxic Quiver", 2, 3) is True
    assert footprint_matches_item("", "Double Belt", 2, 1) is True
    assert footprint_matches_item("", "Giant Maul", 2, 4) is True
    assert footprint_matches_item("", "Omen Sceptre", 2, 3) is True
    assert footprint_matches_item("", "Omen Sceptre", 1, 3) is False
    assert footprint_matches_class("Sceptres", 2, 3) is True
    assert footprint_matches_class("Talismans", 2, 2) is True
    assert footprint_matches_class("Talismans", 1, 3) is False
    assert footprint_matches_item("Talismans", "Spiny Talisman", 2, 2) is True
    assert footprint_matches_item("Talismans", "Spiny Talisman", 1, 3) is False
    # Classe tem prioridade sobre a base; desconhecido retorna None
    assert footprint_matches_item("Boots", "Qualquer Base", 2, 2) is True
    assert footprint_matches_item("", "Pedra Misteriosa", 1, 1) is None


def test_expected_sizes_marks_flexible_classes() -> None:
    boots = expected_sizes("Boots")
    assert boots is not None and boots.exact and boots.sizes == ((2, 2),)
    shields = expected_sizes("Shields")
    assert shields is not None and not shields.exact and len(shields.sizes) == 3
    assert expected_sizes("Uncut Gems") is not None
