from __future__ import annotations

from datetime import UTC, datetime, timedelta
from pathlib import Path

import pytest

from poe2loot.config import AppConfig, PricingSection, load_config
from poe2loot.models.item import ItemFamily, ParsedItem
from poe2loot.models.market import CurrencySnapshot, Listing, SearchResult
from poe2loot.models.valuation import Confidence, Tier
from poe2loot.parser import StatsIndex, parse_clipboard
from poe2loot.pricing.engine import PricingEngine
from poe2loot.pricing.queue import BudgetExhausted, RequestBudget

NOW = datetime(2026, 12, 26, 15, 0, tzinfo=UTC)
SNAPSHOT = CurrencySnapshot(
    league="Conquerors of Wraeclast",
    rates={"exalted": 1.0, "chaos": 10.0, "divine": 100.0},
    divine_rate=100.0,
    fetched_at=NOW,
    source="test",
)


class FakeTrade2:
    """Substitui o Trade2Client: cada busca consome o próximo script de anúncios."""

    def __init__(self, scripts: list[list[Listing]]) -> None:
        self.scripts = scripts
        self.search_calls: list[dict] = []
        self.fetch_calls: list[tuple[str, list[str]]] = []
        self._by_search: dict[str, dict[str, Listing]] = {}

    async def search(self, league: str, query: dict, *, use_cache: bool = True) -> SearchResult:
        index = len(self.search_calls)
        self.search_calls.append(query)
        script = self.scripts[index] if index < len(self.scripts) else []
        search_id = f"s{index}"
        mapping: dict[str, Listing] = {}
        for position, entry in enumerate(script):
            listing_id = f"l{index}_{position}"
            mapping[listing_id] = entry.model_copy(update={"listing_id": listing_id})
        self._by_search[search_id] = mapping
        return SearchResult(search_id=search_id, ids=list(mapping), total=len(mapping), complexity=1)

    async def fetch(self, ids: list[str], search_id: str, *, use_cache: bool = True) -> list[Listing]:
        self.fetch_calls.append((search_id, list(ids)))
        mapping = self._by_search.get(search_id, {})
        return [mapping[listing_id] for listing_id in ids if listing_id in mapping]

    def trade_url(self, league: str, search_id: str) -> str:
        return f"https://trade.test/{search_id}"


def _listing(
    price: float,
    currency: str = "exalted",
    seller: str | None = None,
    age_days: float = 0.0,
    mods: list[str] | None = None,
) -> Listing:
    return Listing(
        price_amount=price,
        currency=currency,
        seller=seller or f"seller-{price}-{currency}-{age_days}",
        indexed_at=NOW - timedelta(days=age_days),
        explicit_mods=list(mods or []),
    )


def _prices(values: list[float], currency: str = "exalted") -> list[Listing]:
    return [_listing(value, currency=currency) for value in values]


def _read(clipboard_dir: Path, name: str) -> str:
    return (clipboard_dir / name).read_text(encoding="utf-8")


def _engine(
    scripts: list[list[Listing]],
    config: AppConfig,
    *,
    budget: RequestBudget | None = None,
    scout_prices: dict[str, float] | None = None,
) -> tuple[PricingEngine, FakeTrade2]:
    fake = FakeTrade2(scripts)
    engine = PricingEngine(
        trade2=fake,  # type: ignore[arg-type]
        snapshot=SNAPSHOT,
        config=config,
        budget=budget,
        scout_prices=scout_prices,
        now_fn=lambda: NOW,
    )
    return engine, fake


async def test_unique_valuation_cleans_samples_and_suggests_price(
    clipboard_dir: Path, project_config_path: Path
) -> None:
    config = load_config(project_config_path)
    item = parse_clipboard(_read(clipboard_dir, "unique_fixation_of_yix.txt"))
    assert item.family == ItemFamily.UNIQUE
    prices = [8, 9, 10, 11, 12, 200, 1]
    engine, fake = _engine([_prices([float(p) for p in prices])], config)
    valuation = await engine.price(item)

    assert valuation.strategy == "unique:unique exato (nome + base)"
    assert valuation.tier == Tier.JUNK  # 9.25 Ex < 10 Ex (preco para vender abaixo da mediana)
    assert valuation.confidence == Confidence.MEDIUM
    assert valuation.estimated_ex == 9.25  # p25=9 + 25% de (mediana 10 - 9)
    assert valuation.estimated_div == 0.0925
    assert valuation.suggested_amount == 9.0
    assert valuation.suggested_currency == "exalted"
    assert valuation.suggested_text == "9 Exalted Orbs"
    assert valuation.details["pricing_version"] == "7"
    assert valuation.low_ex == 9.0 and valuation.high_ex == 11.0
    assert valuation.samples_used == 5
    assert valuation.samples_total == 7
    assert valuation.outliers_removed == 2
    assert valuation.trade_url == "https://trade.test/s0"
    assert len(fake.search_calls) == 1
    query = fake.search_calls[0]
    assert query["query"]["name"] == "Fixation of Yix"
    assert query["query"]["type"] == "Stellar Amulet"
    assert query["query"]["filters"]["type_filters"]["filters"]["rarity"] == {"option": "unique"}
    assert query == valuation.query
    reasons = {quote.price_ex: quote.reason for quote in valuation.quotes if not quote.included}
    assert reasons == {1.0: "outlier_low", 200.0: "outlier_high"}
    assert engine.budget.searches_used == 1
    assert engine.budget.fetch_batches_used == 1


async def test_unique_falls_back_when_first_query_returns_nothing(
    clipboard_dir: Path, project_config_path: Path
) -> None:
    config = load_config(project_config_path)
    item = parse_clipboard(_read(clipboard_dir, "unique_fixation_of_yix.txt"))
    engine, fake = _engine([[], _prices([120.0, 121.0, 122.0, 123.0, 124.0])], config)
    valuation = await engine.price(item)

    assert valuation.strategy == "unique:base + raridade unique"
    assert valuation.relaxation_level == 1
    assert valuation.estimated_ex == 121.25
    assert valuation.tier == Tier.HIGH  # >= 1 Divine (100 Ex no snapshot de teste)
    assert valuation.suggested_currency == "divine"
    assert valuation.suggested_amount == 1.2
    assert valuation.suggested_text == "1.2 Divine Orbs"
    assert len(fake.search_calls) == 2
    assert fake.search_calls[1]["query"]["type"] == "Stellar Amulet"
    assert fake.search_calls[1]["query"]["filters"]["type_filters"]["filters"]["rarity"] == {"option": "unique"}
    assert engine.budget.searches_used == 2


async def test_junk_below_ten_exalted(clipboard_dir: Path, project_config_path: Path) -> None:
    config = load_config(project_config_path)
    item = parse_clipboard(_read(clipboard_dir, "unique_fixation_of_yix.txt"))
    engine, _ = _engine([_prices([1.0, 2.0, 3.0, 4.0, 5.0])], config)
    valuation = await engine.price(item)
    assert valuation.estimated_ex == 2.25
    assert valuation.tier == Tier.JUNK
    assert valuation.suggested_text == "2 Exalted Orbs"


async def test_quick_sale_strategy_uses_p25(clipboard_dir: Path, project_config_path: Path) -> None:
    base_config = load_config(project_config_path)
    config = base_config.model_copy(
        update={"pricing": base_config.pricing.model_copy(update={"strategy": "quick_sale"})}
    )
    item = parse_clipboard(_read(clipboard_dir, "unique_fixation_of_yix.txt"))
    engine, _ = _engine([_prices([100.0, 110.0, 120.0, 130.0, 140.0])], config)
    valuation = await engine.price(item)
    assert valuation.estimated_ex == 110.0
    assert valuation.suggested_text == "1.1 Divine Orbs"
    assert "percentil 25" in valuation.reason
    assert valuation.tier == Tier.HIGH


async def test_commodity_reference_rate_multiplies_stack(clipboard_dir: Path, project_config_path: Path) -> None:
    config = load_config(project_config_path)
    divine = parse_clipboard(_read(clipboard_dir, "currency_divine.txt"))
    assert divine.family == ItemFamily.COMMODITY
    engine, fake = _engine([], config)
    valuation = await engine.price(divine)
    assert valuation.strategy == "commodity_reference"
    assert valuation.tier == Tier.HIGH
    assert valuation.confidence == Confidence.HIGH
    assert valuation.estimated_ex == 200.0
    assert valuation.estimated_div == 2.0
    assert valuation.suggested_text == "2 Divine Orbs"
    assert valuation.samples_used == 0
    assert valuation.quotes == []
    assert valuation.details["unit_ex"] == 100.0
    assert valuation.details["stack_quantity"] == 2
    assert engine.budget.searches_used == 0
    assert fake.search_calls == []

    exalted = parse_clipboard(
        "Item Class: Stackable Currency\nRarity: Currency\nExalted Orb\n--------\nStack Size: 4/20\n"
    )
    valuation_ex = await engine.price(exalted)
    assert valuation_ex.estimated_ex == 4.0
    assert valuation_ex.tier == Tier.JUNK
    assert valuation_ex.suggested_text == "4 Exalted Orbs"


async def test_commodity_falls_back_to_market_query(clipboard_dir: Path, project_config_path: Path) -> None:
    config = load_config(project_config_path)
    uncut = parse_clipboard(_read(clipboard_dir, "uncut_support_gem.txt"))
    engine, fake = _engine([_prices([20.0, 21.0, 22.0, 23.0, 24.0])], config)
    valuation = await engine.price(uncut)
    assert valuation.strategy == "commodity_market"
    assert valuation.estimated_ex == 21.25
    assert valuation.tier == Tier.MEDIUM
    assert fake.search_calls[0]["query"]["type"] == "Uncut Support Gem (Level 5)"
    assert engine.budget.searches_used == 1


async def test_commodity_scout_price_map_is_used(clipboard_dir: Path, project_config_path: Path) -> None:
    config = load_config(project_config_path)
    uncut = parse_clipboard(_read(clipboard_dir, "uncut_support_gem.txt"))
    engine, fake = _engine([], config, scout_prices={"Uncut Support Gem (Level 5)": 350.0})
    valuation = await engine.price(uncut)
    assert valuation.strategy == "commodity_reference"
    assert valuation.estimated_ex == 350.0
    assert valuation.suggested_text == "3.5 Divine Orbs"
    assert valuation.tier == Tier.HIGH
    assert fake.search_calls == []


async def test_rare_ladder_relaxes_until_min_samples(
    clipboard_dir: Path, stats_index: StatsIndex, project_config_path: Path
) -> None:
    config = load_config(project_config_path)
    item = parse_clipboard(_read(clipboard_dir, "rare_boots_advanced.txt"), stats_index)
    scripts = [_prices([50.0, 55.0]), _prices([60.0, 62.0, 64.0, 66.0, 68.0])]
    engine, fake = _engine(scripts, config)
    valuation = await engine.price(item)

    assert valuation.strategy == "rare:3 mods @ 70%"
    assert valuation.relaxation_level == 1
    assert valuation.estimated_ex == 62.5  # [60..68] -> p25=62 + 25% de (64-62)
    assert valuation.tier == Tier.MEDIUM
    assert valuation.confidence == Confidence.MEDIUM
    assert valuation.details["slot"] == "boots"
    assert valuation.details["score"] == 35.7
    assert valuation.details["mods_matched"] == 3
    assert len(valuation.details["top_mods"]) == 4
    assert len(fake.search_calls) == 2
    first_stats = fake.search_calls[0]["query"]["stats"][0]["filters"]
    second_stats = fake.search_calls[1]["query"]["stats"][0]["filters"]
    assert len(first_stats) == 4
    assert [entry["value"]["min"] for entry in first_stats] == [24, 67, 30, 33]
    assert len(second_stats) == 3
    assert [entry["value"]["min"] for entry in second_stats] == [21, 58, 26]
    assert fake.search_calls[1]["query"]["type"] == "Stealth Slippers"
    assert fake.search_calls[1]["query"]["filters"]["type_filters"]["filters"] == {"rarity": {"option": "rare"}}
    assert "category" not in fake.search_calls[1]["query"]["filters"]["type_filters"]["filters"]
    # Santa com 412 de Evasion Rating -> faixa de defesa 309..550 (75%..133%; evita bases muito superiores)
    expected_band = {"ev": {"min": 309, "max": 550}}
    assert fake.search_calls[0]["query"]["filters"]["equipment_filters"]["filters"] == expected_band
    assert fake.search_calls[1]["query"]["filters"]["equipment_filters"]["filters"] == expected_band
    assert valuation.details["defence_filters"] == expected_band
    assert valuation.details["query_scope"] == "base_type"
    assert engine.budget.searches_used == 2
    assert engine.budget.fetch_batches_used == 2


async def test_rare_without_canonical_mods_uses_base_query_only(clipboard_dir: Path, project_config_path: Path) -> None:
    config = load_config(project_config_path)
    item = parse_clipboard(_read(clipboard_dir, "rare_boots_basic.txt"))
    engine, fake = _engine([_prices([25.0, 27.0, 29.0, 31.0, 33.0])], config)
    valuation = await engine.price(item)
    assert valuation.strategy == "rare:base + raridade (sem mods)"
    assert valuation.relaxation_level == 0
    assert valuation.estimated_ex == 27.5
    assert len(fake.search_calls) == 1
    query = fake.search_calls[0]
    assert query["query"]["type"] == "Silk Slippers"
    assert query["query"]["filters"]["type_filters"]["filters"] == {"rarity": {"option": "rare"}}
    assert query["query"]["filters"]["equipment_filters"]["filters"] == {"ev": {"min": 165, "max": 294}}
    assert "stats" not in query["query"]
    assert valuation.details["query_scope"] == "base_type"


async def test_rare_low_base_body_armour_uses_es_band(
    clipboard_dir: Path, stats_index: StatsIndex, project_config_path: Path
) -> None:
    config = load_config(project_config_path)
    item = parse_clipboard(_read(clipboard_dir, "rare_body_armour_low_base.txt"), stats_index)
    assert item.base_type == "Bone Raiment"
    assert item.defences["energy_shield"] == 106.0
    engine, fake = _engine([_prices([50.0, 55.0, 60.0, 65.0, 70.0])], config)
    valuation = await engine.price(item)
    assert valuation.strategy == "rare:4 mods @ 80%"
    assert valuation.estimated_ex == 56.25  # [50..70] -> p25=55 + 25% de (60-55)
    query = fake.search_calls[0]
    assert query["query"]["type"] == "Bone Raiment"
    assert query["query"]["filters"]["type_filters"]["filters"] == {"rarity": {"option": "rare"}}
    expected_band = {"es": {"min": 79, "max": 142}}
    assert query["query"]["filters"]["equipment_filters"]["filters"] == expected_band
    assert valuation.details["defence_filters"] == expected_band
    assert valuation.details["query_scope"] == "base_type"
    assert valuation.details["mods_matched"] == 4


async def test_rare_wrath_sceptre_queries_same_base_not_category(
    clipboard_dir: Path, stats_index: StatsIndex, project_config_path: Path
) -> None:
    config = load_config(project_config_path)
    item = parse_clipboard(_read(clipboard_dir, "rare_sceptre_wrath_knell.txt"), stats_index)
    assert item.base_type == "Wrath Sceptre"
    engine, fake = _engine([_prices([15.0, 16.0, 17.0, 18.0, 19.0])], config)
    valuation = await engine.price(item)
    assert valuation.strategy == "rare:4 mods @ 80%"
    assert valuation.estimated_ex == 16.25  # [15..19] -> p25=16 + 25% de (17-16)
    query = fake.search_calls[0]
    assert query["query"]["type"] == "Wrath Sceptre"
    assert query["query"]["filters"]["type_filters"]["filters"] == {"rarity": {"option": "rare"}}
    assert "category" not in query["query"]["filters"]["type_filters"]["filters"]
    assert "equipment_filters" not in query["query"]["filters"]
    assert valuation.details["query_scope"] == "base_type"
    assert valuation.details["base_type"] == "Wrath Sceptre"
    assert valuation.details["defence_filters"] == {}
    assert len(query["query"]["stats"][0]["filters"]) == 4


async def test_rare_category_fallback_only_when_base_has_no_listings(
    clipboard_dir: Path, stats_index: StatsIndex, project_config_path: Path
) -> None:
    config = load_config(project_config_path)
    item = parse_clipboard(_read(clipboard_dir, "rare_boots_advanced.txt"), stats_index)
    # 4 tentativas pela base (Stealth Slippers) sem anúncios; fallback para categoria encontra preços.
    scripts: list[list[Listing]] = [[], [], [], [], _prices([10.0, 11.0, 12.0, 13.0, 14.0])]
    engine, fake = _engine(scripts, config)
    valuation = await engine.price(item)
    assert valuation.strategy == "rare:4 mods @ 80%"
    assert valuation.estimated_ex == 11.25
    assert len(fake.search_calls) == 5
    assert all(call["query"]["type"] == "Stealth Slippers" for call in fake.search_calls[:4])
    fallback = fake.search_calls[4]
    assert "type" not in fallback["query"]
    assert fallback["query"]["filters"]["type_filters"]["filters"] == {
        "category": {"option": "armour.boots"},
        "rarity": {"option": "rare"},
    }
    assert fallback["query"]["filters"]["equipment_filters"]["filters"] == {"ev": {"min": 309, "max": 550}}
    assert valuation.details["query_scope"] == "category"


async def test_rare_base_result_blocks_category_fallback_even_with_few_samples(
    clipboard_dir: Path, stats_index: StatsIndex, project_config_path: Path
) -> None:
    config = load_config(project_config_path)
    item = parse_clipboard(_read(clipboard_dir, "rare_boots_advanced.txt"), stats_index)
    # A base tem 1 anúncio válido (amostra pequena, mas real): não deve cair para a categoria ampla.
    scripts: list[list[Listing]] = [[], [], [], _prices([20.0])]
    engine, fake = _engine(scripts, config)
    valuation = await engine.price(item)
    assert len(fake.search_calls) == 4
    assert all(call["query"]["type"] == "Stealth Slippers" for call in fake.search_calls)
    assert valuation.estimated_ex == 20.0
    assert valuation.samples_used == 1
    assert valuation.confidence == Confidence.LOW
    assert valuation.details["query_scope"] == "base_type"


async def test_rare_dusk_ram_uses_canonical_weapon_mods_and_life_leech(
    clipboard_dir: Path, stats_index: StatsIndex, project_config_path: Path
) -> None:
    config = load_config(project_config_path)
    item = parse_clipboard(_read(clipboard_dir, "rare_mace_dusk_ram.txt"), stats_index)
    assert item.warnings == []
    assert item.weapon["elemental_min"] == 17.0 and item.weapon["elemental_max"] == 32.0
    # 3 mods @80% e @70% sem anúncios válidos; o ladder relaxa para 2 mods @60% (cold + life leech).
    scripts: list[list[Listing]] = [[], [], _prices([10.0, 11.0, 12.0, 13.0, 14.0])]
    engine, fake = _engine(scripts, config)
    valuation = await engine.price(item)

    assert valuation.strategy == "rare:2 mods @ 60%"
    assert valuation.relaxation_level == 2
    assert valuation.estimated_ex == 11.25
    assert valuation.details["score"] == 17.0
    assert [entry["text"] for entry in valuation.details["top_mods"]] == [
        "Adds 17 to 32 Cold Damage",
        "Leeches 9.4% of Physical Damage as Life",
        "Leeches 6.71% of Physical Damage as Mana",
    ]
    assert all(entry["stat_id"] for entry in valuation.details["top_mods"])
    query = fake.search_calls[-1]
    assert query["query"]["type"] == "Torment Club"
    stats = query["query"]["stats"][0]["filters"]
    assert [(entry["id"], entry["value"]["min"]) for entry in stats] == [
        ("explicit.stat_1037193709", 10),
        ("explicit.stat_55876295", 5),
    ]
    # Arma (Torment Club, 115,27 DPS) ganha faixa de DPS total 75%..133% (86..154).
    assert query["query"]["filters"]["equipment_filters"]["filters"] == {"dps": {"min": 86, "max": 154}}
    assert valuation.details["offence_filters"] == {"dps": {"min": 86, "max": 154}}
    assert valuation.details["query_scope"] == "base_type"


async def test_rare_gale_road_boots_use_widened_defence_band(
    clipboard_dir: Path, stats_index: StatsIndex, project_config_path: Path
) -> None:
    config = load_config(project_config_path)
    item = parse_clipboard(_read(clipboard_dir, "rare_boots_gale_road.txt"), stats_index)
    assert item.warnings == []
    assert item.defences == {"armour": 192.0, "evasion": 174.0}
    engine, fake = _engine([_prices([2.0, 3.0, 5.0, 10.0, 19.0])], config)
    valuation = await engine.price(item)

    assert valuation.strategy == "rare:4 mods @ 80%"
    assert valuation.estimated_ex == 3.5  # p25=3 + 25% de (mediana 5 - 3)
    query = fake.search_calls[0]
    assert query["query"]["type"] == "Veteran Sabatons"
    band = query["query"]["filters"]["equipment_filters"]["filters"]
    assert band == {"ar": {"min": 144, "max": 256}, "ev": {"min": 130, "max": 232}}
    # Um anúncio melhor (Rune Spark 248 Armour / 225 Evasion) fica dentro da faixa.
    assert band["ar"]["max"] >= 248 and band["ev"]["max"] >= 225
    stats = query["query"]["stats"][0]["filters"]
    assert [(entry["id"], entry["value"]["min"]) for entry in stats] == [
        ("explicit.stat_3299347043", 95),
        ("explicit.stat_1671376347", 10),
        ("explicit.stat_4220027924", 6),
        ("explicit.stat_2451402625", 34),
    ]
    assert valuation.details["query_scope"] == "base_type"


async def test_rare_ghoul_edge_bladed_spear_uses_dps_band_and_strength_rank(
    clipboard_dir: Path, stats_index: StatsIndex, project_config_path: Path
) -> None:
    config = load_config(project_config_path)
    item = parse_clipboard(_read(clipboard_dir, "rare_bladed_spear_ghoul_edge.txt"), stats_index)
    assert item.weapon["total_dps"] == 105.75
    # Anúncios com mods mais fortes que a lança do usuário (força 12): o item fica no piso.
    strong_mods = [
        "103% increased [Physical|Physical] Damage",
        "Adds 36 to 52 [Cold|Cold] Damage",
        "[ManaLeech|Leeches] 5.24% of [Physical|Physical] Damage as Mana",
    ]
    listings = [
        _listing(float(price), mods=strong_mods)
        for price in (1.0, 2.0, 3.0, 10.0, 20.0, 50.0)
    ]
    engine, fake = _engine([listings], config)
    valuation = await engine.price(item)

    assert valuation.strategy.startswith("rare:")
    assert valuation.estimated_ex == 2.0208  # item fraco → quase no p25 (2 Ex), nunca o mínimo isolado
    assert valuation.tier == Tier.JUNK
    assert valuation.low_ex == 2.0 and valuation.high_ex == 10.0
    assert valuation.low_ex <= valuation.estimated_ex <= valuation.high_ex
    assert valuation.details["item_mod_score"] == 12.0
    assert valuation.details["strength_rank"] == 0.0833
    assert valuation.details["pricing_version"] == "7"
    query = fake.search_calls[0]
    assert query["query"]["type"] == "Bladed Spear"
    assert query["query"]["filters"]["equipment_filters"]["filters"] == {"dps": {"min": 79, "max": 141}}
    assert valuation.details["offence_filters"] == {"dps": {"min": 79, "max": 141}}
    stats = query["query"]["stats"][0]["filters"]
    assert {entry["id"] for entry in stats} == {
        "explicit.stat_1037193709",
        "explicit.stat_669069897",
        "explicit.stat_3261801346",
    }


async def test_rare_stale_sample_forces_low_confidence(
    clipboard_dir: Path, stats_index: StatsIndex, project_config_path: Path
) -> None:
    config = load_config(project_config_path)
    item = parse_clipboard(_read(clipboard_dir, "rare_bladed_spear_ghoul_edge.txt"), stats_index)
    # 3 recentes + 2 antigos (>5 dias): a nota "amostra recente insuficiente" aparece e a confiança cai para baixa.
    listings = [_listing(float(price), seller=f"r{price}", age_days=1.0) for price in (10.0, 11.0, 12.0)]
    listings += [_listing(float(price), seller=f"o{price}", age_days=10.0) for price in (13.0, 14.0)]
    engine, _ = _engine([listings], config)
    valuation = await engine.price(item)
    assert any("recente insuficiente" in note for note in valuation.details["notes"])
    assert valuation.confidence == Confidence.LOW
    assert valuation.details.get("stale_sample") is True


async def test_rare_strength_rank_does_not_apply_price_fixer_floor(
    clipboard_dir: Path, stats_index: StatsIndex, project_config_path: Path
) -> None:
    config = load_config(project_config_path)
    item = parse_clipboard((clipboard_dir / "rare_boots_agony_stride.txt").read_text(encoding="utf-8"), stats_index)
    strong = [
        "+137 to maximum Life",
        "45% increased [Evasion] and [EnergyShield|Energy Shield]",
        "+40% to [Resistances|Lightning Resistance]",
        "+35% to [Resistances|Cold Resistance]",
    ]
    listings = [
        _listing(float(price), seller=f"cheap{idx}", mods=strong)
        for idx, price in enumerate((1.0, 1.0, 1.0, 1.0, 100.0))
    ]
    engine, _ = _engine([listings], config)
    valuation = await engine.price(item)
    # Os anúncios de 1 Ex não são descartados como below_floor; item mais fraco → p25 da amostra (1 Ex).
    assert valuation.estimated_ex == 1.0
    assert valuation.low_ex == 1.0
    assert valuation.samples_used == 5
    assert valuation.details["strength_rank"] == 0.0833
    assert all(quote.reason != "below_floor" for quote in valuation.quotes)


async def test_rare_strength_rank_prices_strongest_item_near_upper_quartile(
    clipboard_dir: Path, stats_index: StatsIndex, project_config_path: Path
) -> None:
    config = load_config(project_config_path)
    item = parse_clipboard(_read(clipboard_dir, "rare_bladed_spear_ghoul_edge.txt"), stats_index)
    # Anúncios bem mais fracos (só +6 de Dex = força 1) que a lança (força 12): item é o mais forte.
    weak_mods = ["+6 to [Dexterity|Dexterity]"]
    listings = [_listing(float(price), mods=weak_mods) for price in (10.0, 20.0, 30.0, 40.0, 50.0)]
    engine, _ = _engine([listings], config)
    valuation = await engine.price(item)

    # Rank suavizado 0,9167 → sobe 22,9% do caminho p25(20)→mediana(30) = 22,29 (dentro de p25..p75).
    assert valuation.estimated_ex == 22.2917
    assert valuation.details["strength_rank"] == 0.9167
    assert valuation.low_ex == 20.0 and valuation.high_ex == 40.0
    assert valuation.low_ex <= valuation.estimated_ex <= valuation.high_ex
    assert "percentil 92%" in valuation.reason


async def test_waystone_uses_tier_query(clipboard_dir: Path, project_config_path: Path) -> None:
    config = load_config(project_config_path)
    item = parse_clipboard(_read(clipboard_dir, "waystone_tier15.txt"))
    engine, fake = _engine([_prices([200.0, 201.0, 202.0, 203.0, 204.0])], config)
    valuation = await engine.price(item)
    assert valuation.strategy == "waystone:waystone por tier"
    assert valuation.estimated_ex == 201.25
    assert valuation.tier == Tier.HIGH
    assert valuation.suggested_text == "2 Divine Orbs"
    assert fake.search_calls[0]["query"]["type"] == "Waystone (Tier 15)"


async def test_tablet_uses_rare_like_strategy(
    clipboard_dir: Path, stats_index: StatsIndex, project_config_path: Path
) -> None:
    config = load_config(project_config_path)
    item = parse_clipboard(_read(clipboard_dir, "tablet_rare.txt"), stats_index)
    engine, fake = _engine([_prices([30.0, 31.0, 32.0, 33.0, 34.0])], config)
    valuation = await engine.price(item)
    assert valuation.strategy == "tablet:3 mods @ 80%"
    assert valuation.estimated_ex == 31.25
    assert valuation.tier == Tier.MEDIUM
    query = fake.search_calls[0]
    assert "type" not in query["query"]
    assert query["query"]["filters"]["type_filters"]["filters"] == {
        "category": {"option": "map.tablet"},
        "rarity": {"option": "rare"},
    }
    assert "equipment_filters" not in query["query"]["filters"]
    assert valuation.details["defence_filters"] == {}
    assert valuation.details["query_scope"] == "category"
    assert len(query["query"]["stats"][0]["filters"]) == 3
    assert valuation.details["slot"] == "generic"


async def test_gem_uses_level_filter(project_config_path: Path) -> None:
    config = load_config(project_config_path)
    gem_text = """Item Class: Skill Gems
Rarity: Gem
Fireball
--------
Level: 20
Quality: +20% (augmented)
--------
Requires:
Level: 90
Int: 150
"""
    gem = parse_clipboard(gem_text)
    assert gem.family == ItemFamily.GEM
    engine, fake = _engine([_prices([20.0, 21.0, 22.0, 23.0, 24.0])], config)
    valuation = await engine.price(gem)
    assert valuation.strategy == "gem:gema (tipo + nível)"
    query = fake.search_calls[0]
    assert query["query"]["type"] == "Fireball"
    assert query["query"]["filters"]["misc_filters"]["filters"]["gem_level"] == {"min": 20}


async def test_budget_exhaustion_is_graceful_when_best_exists(clipboard_dir: Path, project_config_path: Path) -> None:
    config = load_config(project_config_path)
    item = parse_clipboard(_read(clipboard_dir, "unique_fixation_of_yix.txt"))
    engine, fake = _engine(
        [[], _prices([120.0, 121.0, 122.0, 123.0, 124.0])],
        config,
        budget=RequestBudget(max_searches=1),
    )
    valuation = await engine.price(item)
    assert valuation.tier == Tier.UNKNOWN
    assert valuation.estimated_ex is None
    assert valuation.strategy == "unique:unique exato (nome + base)"
    assert len(fake.search_calls) == 1
    assert engine.budget.searches_used == 1


async def test_budget_zero_raises_before_any_search(clipboard_dir: Path, project_config_path: Path) -> None:
    config = load_config(project_config_path)
    item = parse_clipboard(_read(clipboard_dir, "unique_fixation_of_yix.txt"))
    engine, fake = _engine([], config, budget=RequestBudget(max_searches=0))
    with pytest.raises(BudgetExhausted):
        await engine.price(item)
    assert fake.search_calls == []


async def test_no_listings_returns_unknown(clipboard_dir: Path, project_config_path: Path) -> None:
    config = load_config(project_config_path)
    item = parse_clipboard(_read(clipboard_dir, "waystone_tier15.txt"))
    engine, _ = _engine([[], []], config)
    valuation = await engine.price(item)
    assert valuation.tier == Tier.UNKNOWN
    assert valuation.confidence == Confidence.LOW
    assert valuation.estimated_ex is None
    assert valuation.suggested_amount is None
    assert "nenhum anúncio válido" in valuation.reason
    assert valuation.samples_used == 0


async def test_unconvertible_currency_is_excluded(clipboard_dir: Path, project_config_path: Path) -> None:
    config = load_config(project_config_path)
    item = parse_clipboard(_read(clipboard_dir, "unique_fixation_of_yix.txt"))
    listings = [_listing(1.0, currency="mirror") for _ in range(5)]
    engine, _ = _engine([listings], config)
    valuation = await engine.price(item)
    assert valuation.tier == Tier.UNKNOWN
    assert len(valuation.quotes) == 5
    assert all(not quote.included and quote.reason == "unconvertible_currency" for quote in valuation.quotes)
    assert valuation.samples_total == 0


async def test_unknown_family_uses_fallback(clipboard_dir: Path, project_config_path: Path) -> None:
    config = load_config(project_config_path)
    item = ParsedItem(item_class="Misc", name="Mystery Box", base_type="Mystery Box", family=ItemFamily.UNKNOWN)
    engine, fake = _engine([_prices([12.0, 13.0, 14.0, 15.0, 16.0])], config)
    valuation = await engine.price(item)
    assert valuation.strategy == "fallback"
    assert valuation.estimated_ex == 13.25
    assert valuation.tier == Tier.MEDIUM
    assert fake.search_calls[0]["query"]["type"] == "Mystery Box"


def test_sample_fetch_ids_spreads_across_price_sorted_results() -> None:
    from poe2loot.pricing.engine import sample_fetch_ids

    ids = [f"id-{i}" for i in range(50)]
    picked = sample_fetch_ids(ids, 20)
    assert len(picked) == 20
    assert picked[0] == "id-0" and picked[-1] == "id-49"
    assert picked == sorted(picked, key=lambda value: int(value.split("-")[1]))
    assert sample_fetch_ids(ids[:15], 20) == ids[:15]
    assert sample_fetch_ids([], 20) == []
    assert sample_fetch_ids(ids, 0) == []


def test_pricing_section_defaults_match_rfc() -> None:
    section = PricingSection()
    assert section.junk_below_exalted == 10.0
    assert section.high_from_divine == 1.0
    assert section.strategy == "balanced"
    assert section.similarity_ratio == 0.8
    assert section.defence_band_ratio == 0.75
    assert section.min_samples == 5
    assert section.max_listing_age_days == 5
    assert section.price_fixer_floor_ratio == 0.02
