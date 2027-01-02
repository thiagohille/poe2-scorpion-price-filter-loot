from __future__ import annotations

import json
from pathlib import Path

from poe2loot.app import AppState
from poe2loot.config import load_config
from poe2loot.pricing.statistics import PRICING_MODEL_VERSION

NOW = "2026-01-01T00:00:00+00:00"


def _make_app(tmp_path: Path) -> AppState:
    cfg = load_config("config.yaml")
    cfg = cfg.model_copy(update={"database": cfg.database.model_copy(update={"path": str(tmp_path / "podium.db")})})
    return AppState(cfg)


def _insert_item(
    app: AppState,
    fingerprint: str,
    name: str,
    base_type: str,
    estimated_ex: float | None,
    *,
    tier: str = "medium",
    session_id: int | None = None,
    status: str = "done",
    pricing_version: str | None = PRICING_MODEL_VERSION,
) -> int:
    sid = session_id or app.current_session_id()
    valuation_json = (
        json.dumps({"details": {"pricing_version": pricing_version}}) if pricing_version is not None else None
    )
    cursor = app.db.execute(
        "INSERT INTO session_items(session_id, tab, tab_index, col, row, width, height, fingerprint, raw_text, name, "
        "base_type, rarity, tier, status, estimated_ex, suggested_text, valuation_json, created_at, updated_at) "
        "VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
        (
            sid,
            "1",
            1,
            0,
            0,
            1,
            1,
            fingerprint,
            "raw",
            name,
            base_type,
            "Rare",
            tier,
            status,
            estimated_ex,
            f"{estimated_ex:g} Exalted Orbs" if estimated_ex is not None else None,
            valuation_json,
            NOW,
            NOW,
        ),
    )
    return int(cursor.lastrowid or 0)


def test_league_setting_updates_cfg_resets_rates_and_persists(tmp_path: Path) -> None:
    app = _make_app(tmp_path)
    try:
        assert app.current_league() == "Conquerors of Wraeclast"
        app.update_settings({"league": "Standard"})
        assert app.current_league() == "Standard"
        assert app.cfg.league == "Standard"
        assert app.get_state_value("rates_json") == ""
        state = app.get_state()
        assert state["league"] == "Standard"
        assert "Standard" in [entry["id"] for entry in state["leagues"]]
        session = app.db.fetchone("SELECT league FROM sessions WHERE id = ?", (app.current_session_id(),))
        assert session is not None and session["league"] == "Standard"
        # valores vazios não apagam a liga
        app.update_settings({"league": "   "})
        assert app.current_league() == "Standard"
    finally:
        app.shutdown()
    reopened = _make_app(tmp_path)
    try:
        assert reopened.current_league() == "Standard"
        assert reopened.cfg.league == "Standard"  # sincroniza config com a liga salva ao iniciar
    finally:
        reopened.shutdown()


def test_podium_history_keeps_top3_and_best_value_per_item(tmp_path: Path) -> None:
    app = _make_app(tmp_path)
    try:
        league = app.current_league()
        for idx, (name, base, value) in enumerate(
            [("Alpha", "Emerald", 5.0), ("Beta", "Sapphire", 50.0), ("Gamma", "Ruby", 20.0), ("Delta", "Emerald", 15.0)]
        ):
            item_id = _insert_item(app, f"fp-{idx}", name, base, value)
            app.record_podium_entry(item_id)
        history = app.get_state()["history"]
        assert [entry["name"] for entry in history] == ["Beta", "Gamma", "Delta"]
        assert history[0]["estimated_ex"] == 50.0
        assert history[0]["base_type"] == "Sapphire"
        assert history[0]["icon_url"] and "SapphireJewel" in history[0]["icon_url"]
        # uma nova avaliação menor do mesmo item não rebaixa o recorde histórico
        beta_id = int(app.db.fetchone("SELECT id FROM session_items WHERE fingerprint = 'fp-1'")["id"])
        app.db.execute("UPDATE session_items SET estimated_ex = 3 WHERE id = ?", (beta_id,))
        app.record_podium_entry(beta_id)
        top = app.podium_history_top(league)
        assert top[0]["estimated_ex"] == 50.0
        # itens sem preço/unknown e pendentes não entram no pódio
        unknown_id = _insert_item(app, "fp-unknown", "Sem Preco", "", None, tier="unknown")
        app.db.execute("UPDATE session_items SET tier = 'unknown' WHERE id = ?", (unknown_id,))
        app.record_podium_entry(unknown_id)
        # trocar a liga mostra o pódio histórico daquela liga (vazio em Standard)
        app.update_settings({"league": "Standard"})
        assert app.get_state()["history"] == []
        standard_id = _insert_item(app, "fp-std", "Std Item", "Emerald", 100.0)
        app.record_podium_entry(standard_id)
        assert app.get_state()["history"][0]["name"] == "Std Item"
    finally:
        app.shutdown()


def test_podium_record_reports_rank_sound_events(tmp_path: Path) -> None:
    app = _make_app(tmp_path)
    try:
        a = _insert_item(app, "fp-a", "A", "Emerald", 10.0)
        assert app.record_podium_entry(a) == "champion"  # primeiro Top 1
        b = _insert_item(app, "fp-b", "B", "Sapphire", 20.0)
        assert app.record_podium_entry(b) == "champion"  # novo Top 1
        c = _insert_item(app, "fp-c", "C", "Ruby", 15.0)
        assert app.record_podium_entry(c) == "rank"  # novo 2º
        d = _insert_item(app, "fp-d", "D", "Emerald", 17.0)
        assert app.record_podium_entry(d) == "rank"  # novo 2º (empurra C para 3º)
        e = _insert_item(app, "fp-e", "E", "Emerald", 25.0)
        assert app.record_podium_entry(e) == "champion"  # novo Top 1
        # melhorar o valor de quem já é Top 1 não dispara som de novo
        app.db.execute("UPDATE session_items SET estimated_ex = 30.0 WHERE id = ?", (e,))
        assert app.record_podium_entry(e) is None
        # quem era 2º vira Top 1 -> som de campeão
        app.db.execute("UPDATE session_items SET estimated_ex = 35.0 WHERE id = ?", (b,))
        assert app.record_podium_entry(b) == "champion"
        # quem estava fora do pódio entra em 2º/3º -> som de ranking
        app.db.execute("UPDATE session_items SET estimated_ex = 18.0 WHERE id = ?", (c,))
        assert app.record_podium_entry(c) == "rank"
        # item fora do Top 3 não dispara som
        f = _insert_item(app, "fp-f", "F", "Emerald", 5.0)
        assert app.record_podium_entry(f) is None
    finally:
        app.shutdown()


def test_seed_podium_history_from_existing_sessions(tmp_path: Path) -> None:
    app = _make_app(tmp_path)
    try:
        session_id = app.current_session_id()
        _insert_item(app, "seed-a", "A", "Emerald", 10.0, tier="junk", session_id=session_id)
        _insert_item(app, "seed-b", "B", "Sapphire", 80.0, tier="high", session_id=session_id)
        _insert_item(app, "seed-c", "C", "Ruby", 30.0, tier="medium", session_id=session_id)
        _insert_item(app, "seed-d", "D", "Emerald", 30.0, tier="medium", session_id=session_id)
        _insert_item(app, "seed-e", "Unknown", "", None, tier="unknown", session_id=session_id)
        _insert_item(app, "seed-f", "Pending", "Emerald", 999.0, tier="high", session_id=session_id, status="pending")
        app._seed_podium_history()
        history = app.podium_history_top()
        assert [entry["name"] for entry in history] == ["B", "C", "D"]
        assert history[0]["estimated_ex"] == 80.0
    finally:
        app.shutdown()


def test_seed_podium_history_ignores_old_pricing_models(tmp_path: Path) -> None:
    app = _make_app(tmp_path)
    try:
        session_id = app.current_session_id()
        _insert_item(
            app,
            "old-high",
            "Old High",
            "Stellar Amulet",
            4170.0,
            tier="high",
            session_id=session_id,
            pricing_version="2",
        )
        _insert_item(
            app,
            "new-mid",
            "New Mid",
            "Sapphire",
            120.0,
            tier="high",
            session_id=session_id,
            pricing_version=PRICING_MODEL_VERSION,
        )
        app._seed_podium_history()
        assert [entry["name"] for entry in app.podium_history_top()] == ["New Mid"]
    finally:
        app.shutdown()


def test_pricing_model_change_clears_podium_history_and_reseeds_current_only(tmp_path: Path) -> None:
    app = _make_app(tmp_path)
    try:
        session_id = app.current_session_id()
        _insert_item(
            app,
            "legacy-high",
            "Legacy High",
            "Stellar Amulet",
            4170.0,
            tier="high",
            session_id=session_id,
            pricing_version="4",
        )
        app.db.execute(
            "INSERT OR REPLACE INTO podium_history(league, fingerprint, name, base_type, rarity, tier, estimated_ex, "
            "suggested_text, recorded_at) VALUES (?,?,?,?,?,?,?,?,?)",
            (
                app.current_league(),
                "legacy-high",
                "Legacy High",
                "Stellar Amulet",
                "Rare",
                "high",
                4170.0,
                "10 Divine Orbs",
                NOW,
            ),
        )
        app.set_state_value("podium_model_version", "4")
        app.db.execute(
            "INSERT OR REPLACE INTO market_cache(cache_key, source, payload_json, fetched_at, expires_at) "
            "VALUES (?,?,?,?,?)",
            ("trade2:search:velho", "trade2", "{}", NOW, NOW),
        )
        app.db.execute(
            "INSERT OR REPLACE INTO market_cache(cache_key, source, payload_json, fetched_at, expires_at) "
            "VALUES (?,?,?,?,?)",
            ("trade2:fetch:v2:velho", "trade2", "{}", NOW, NOW),
        )
        app.db.execute(
            "INSERT OR REPLACE INTO market_cache(cache_key, source, payload_json, fetched_at, expires_at) "
            "VALUES (?,?,?,?,?)",
            ("trade2:/data/stats", "trade2", "{}", NOW, NOW),
        )
    finally:
        app.shutdown()

    reopened = _make_app(tmp_path)
    try:
        # modelo mudou (4 -> atual): pódio antigo é apagado e não é re-semeado com itens do modelo anterior;
        # buscas/listagens antigas do Trade2 também são limpas (dados estáticos ficam).
        assert reopened.podium_history_top() == []
        assert reopened.get_state_value("podium_model_version") == PRICING_MODEL_VERSION
        assert reopened.db.fetchone("SELECT 1 FROM market_cache WHERE cache_key = 'trade2:search:velho'") is None
        assert reopened.db.fetchone("SELECT 1 FROM market_cache WHERE cache_key = 'trade2:fetch:v2:velho'") is None
        assert reopened.db.fetchone("SELECT 1 FROM market_cache WHERE cache_key = 'trade2:/data/stats'") is not None
        reopened._seed_podium_history()
        assert reopened.podium_history_top() == []
        session_id = reopened.current_session_id()
        _insert_item(
            reopened,
            "fresh",
            "Fresh Relic",
            "Emerald",
            80.0,
            tier="medium",
            session_id=session_id,
            pricing_version=PRICING_MODEL_VERSION,
        )
        reopened._seed_podium_history()
        assert [entry["name"] for entry in reopened.podium_history_top()] == ["Fresh Relic"]
    finally:
        reopened.shutdown()
