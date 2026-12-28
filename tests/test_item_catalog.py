from __future__ import annotations

from poe2loot.item_catalog import (
    catalog_icon_url,
    catalog_icon_urls,
    catalog_lookup,
    catalog_size,
    icon_token,
    infer_base_type,
)
from poe2loot.item_sizes import expected_sizes_for_item, footprint_matches_item


def test_catalog_maps_bases_to_game_art_and_size() -> None:
    entry = catalog_lookup("Bramble Branch", "Spiny Talisman", "Rare")
    assert entry is not None
    assert entry[0] == "Art/2DItems/Offhand/Talismans/NettleTalisman"
    assert entry[1:3] == (2, 2)
    assert (
        catalog_icon_url(entry[0]) == "https://art.pobredux.com/poe2/Art/2DItems/Offhand/Talismans/NettleTalisman.webp"
    )
    urls = catalog_icon_urls(entry[0])
    assert urls[0].startswith("https://art.pobredux.com/poe2/")
    assert any(u.startswith("https://cdn.poe2db.tw/image/") for u in urls[1:])  # fallback
    # Bow12 (Greatbow) não pode ser confundido com Bow11 (Double Limb Bow) no CDN do poe2db
    greatbow = catalog_lookup("Mind Strike", "Greatbow", "Rare")
    double_limb = catalog_lookup("Kraken Strike", "Double Limb Bow", "Rare")
    assert greatbow is not None and greatbow[0].endswith("Bows/Basetypes/Bow12")
    assert double_limb is not None and double_limb[0].endswith("Bows/Basetypes/Bow11")
    assert (
        catalog_icon_url(greatbow[0])
        == "https://art.pobredux.com/poe2/Art/2DItems/Weapons/TwoHandWeapons/Bows/Basetypes/Bow12.webp"
    )
    plate = catalog_lookup("Maelström Mantle", "Glorious Plate", "Rare")
    assert plate is not None and plate[1:3] == (2, 3) and "BodyStr13" in plate[0]
    assert catalog_size(name="Maelström Mantle", base_type="Glorious Plate", rarity="Rare") == (2, 3)


def test_catalog_uniques_use_unique_name() -> None:
    entry = catalog_lookup("Fixation of Yix", "Stellar Amulet", "Unique")
    assert entry is not None and "FixationOfYix" in entry[0]
    rare = catalog_lookup("Qualquer Nome", "Velour Shoes", "Rare")
    assert rare is not None and rare[0].endswith("BootsDexInt05")
    assert catalog_lookup("Item Inexistente XYZ", "Base Inexistente XYZ", "Rare") is None


def test_size_prior_prefers_catalog_exact_size() -> None:
    talisman = expected_sizes_for_item("Talismans", "Spiny Talisman")
    assert talisman is not None and talisman.exact and talisman.sizes == ((2, 2),)
    plate = expected_sizes_for_item("Body Armours", "Glorious Plate", "Maelström Mantle", "Rare")
    assert plate is not None and plate.sizes == ((2, 3),)
    assert footprint_matches_item("", "Spiny Talisman", 2, 2) is True
    assert footprint_matches_item("", "Spiny Talisman", 1, 3) is False


def test_icon_token_is_stable_and_short() -> None:
    dds = "Art/2DItems/Offhand/Talismans/NettleTalisman"
    assert icon_token(dds) == icon_token(dds)
    assert len(icon_token(dds)) == 20


def test_infer_base_type_from_magic_names() -> None:
    assert infer_base_type("Baronness' Havoc Raiment of the Antitoxin") == "Havoc Raiment"
    assert infer_base_type("Shanking Emerald") == "Emerald"
    assert infer_base_type("Chilling Sapphire of Frost") == "Sapphire"
    assert infer_base_type("Sapphire of Rearming") == "Sapphire"
    assert infer_base_type("Beating Ruby") == "Ruby"
    assert infer_base_type("Glyph Cloak") is None  # nome aleatório de raro não é base
    assert infer_base_type("") is None
    # lookup sem base_type usa a inferência (cobre itens mágicos antigos já salvos)
    jewel = catalog_lookup("Shanking Emerald", "", "Magic")
    assert jewel is not None and jewel[0].endswith("EmeraldJewel") and jewel[1:3] == (1, 1)
    robe = catalog_lookup("Baronness' Havoc Raiment of the Antitoxin", "", "Magic")
    assert robe is not None and robe[0].endswith("BodyInt13") and robe[1:3] == (2, 3)


def test_catalog_resolves_implicit_art_variants() -> None:
    # Tournament Mail tem 3 artes (fogo=a, frio=b, raio=c) na mesma base
    base_a = catalog_lookup("Blood Pelt", "Tournament Mail", "Rare")
    base_b = catalog_lookup(
        "Blood Pelt",
        "Tournament Mail",
        "Rare",
        raw_text="{ Implicit Modifier — Elemental, Cold, Resistance }\n+24(20-25)% to Cold Resistance\n",
    )
    base_c = catalog_lookup(
        "Blood Pelt",
        "Tournament Mail",
        "Rare",
        raw_text=(
            "Rarity: Rare\nBlood Pelt\nTournament Mail\n--------\n"
            "{ Implicit Modifier — Elemental, Lightning, Resistance }\n"
            "+24(20-25)% to Lightning Resistance\n--------\n"
            "Suffix Modifier — Fire\n+15(11-15)% to Fire Resistance\n"
        ),
    )
    assert base_a is not None and base_a[0].endswith("BodyStrDex12a")
    assert base_b is not None and base_b[0].endswith("BodyStrDex12b")
    assert base_c is not None and base_c[0].endswith("BodyStrDex12c")
    assert base_b[1:3] == (2, 3) and base_c[1:3] == (2, 3)
    runeforged = catalog_lookup(
        "X",
        "Runeforged Tournament Mail",
        "Rare",
        raw_text="{ Implicit Modifier }\n+24(20-25)% to Lightning Resistance\n",
    )
    assert runeforged is not None and runeforged[0].endswith("BodyStrDex12c")
