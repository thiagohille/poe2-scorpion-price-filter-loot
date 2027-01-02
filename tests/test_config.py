from __future__ import annotations

from pathlib import Path

import pytest

from poe2loot.config import ConfigError, load_config

MINIMAL_YAML = """
league: "Test League"
stashes:
  - name: "1"
"""


def test_project_config_matches_default_stash_layout(project_config_path: Path) -> None:
    cfg = load_config(project_config_path)
    assert cfg.league == "Conquerors of Wraeclast"
    assert cfg.app.language == "en"
    # stash padrão única (12x12): o app cria Stash 1, 2... automaticamente por sessão
    assert len(cfg.stashes) == 1
    assert cfg.stashes[0].name == "1"
    assert cfg.stashes[0].tab_type == "normal"
    assert (cfg.stashes[0].columns, cfg.stashes[0].rows) == (12, 12)
    assert cfg.total_cells == 144
    # Ajustes do usuário (26/12/2026): lixo < 10 Ex, alto valor >= 1 Div, estratégia balanced.
    assert cfg.pricing.junk_below_exalted == 10.0
    assert cfg.pricing.high_from_divine == 1.0
    assert cfg.pricing.strategy == "balanced"
    assert cfg.market.budget.search_per_session == 500
    # Busca no mercado real usa status any (inclui anúncios de vendedores offline, como o Mercado do jogo)
    # e cache curto de buscas/listagens para não reaproveitar anúncios velhos entre capturas.
    assert cfg.market.query.status == "any"
    assert cfg.market.cache_ttl.search_minutes == 10
    assert cfg.market.cache_ttl.listing_fetch_minutes == 10
    # não há mais configuração de automação (Modo B / mouse sintético / kill switch)
    assert not hasattr(cfg, "safety")
    assert not hasattr(cfg.app, "mode")
    assert "@" not in cfg.market.user_agent


def test_minimal_config_uses_defaults(tmp_path: Path) -> None:
    path = tmp_path / "config.yaml"
    path.write_text(MINIMAL_YAML, encoding="utf-8")
    cfg = load_config(path)
    assert cfg.league == "Test League"
    stash = cfg.stash_by_name("1")
    assert stash.tab_type == "normal"
    assert (stash.columns, stash.rows) == (12, 12)
    assert cfg.game.process_name == "PathOfExileSteam.exe"
    assert cfg.pricing.junk_below_exalted == 10.0
    assert cfg.pricing.strategy == "balanced"
    assert cfg.market.query.status == "any"
    assert cfg.market.cache_ttl.search_minutes == 10


def test_local_override_is_deep_merged(tmp_path: Path) -> None:
    (tmp_path / "config.yaml").write_text(
        MINIMAL_YAML + "pricing:\n  junk_below_exalted: 10\n  strategy: balanced\n", encoding="utf-8"
    )
    (tmp_path / "config.local.yaml").write_text("pricing:\n  junk_below_exalted: 25\n", encoding="utf-8")
    cfg = load_config(tmp_path / "config.yaml")
    assert cfg.pricing.junk_below_exalted == 25.0
    assert cfg.pricing.strategy == "balanced"


def test_unknown_key_is_rejected(tmp_path: Path) -> None:
    path = tmp_path / "config.yaml"
    path.write_text(MINIMAL_YAML + "chave_desconhecida: 1\n", encoding="utf-8")
    with pytest.raises(ConfigError):
        load_config(path)


def test_custom_stash_requires_explicit_dimensions(tmp_path: Path) -> None:
    path = tmp_path / "config.yaml"
    path.write_text('league: "L"\nstashes:\n  - name: "x"\n    tab_type: custom\n', encoding="utf-8")
    with pytest.raises(ConfigError):
        load_config(path)


def test_missing_file_raises(tmp_path: Path) -> None:
    with pytest.raises(ConfigError):
        load_config(tmp_path / "nao_existe.yaml")
