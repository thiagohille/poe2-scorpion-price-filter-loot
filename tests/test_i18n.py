from __future__ import annotations

from pathlib import Path

from poe2loot.app import AppState
from poe2loot.config import load_config
from poe2loot.i18n import normalize_language, ui_text

NOW = "2026-01-01T00:00:00+00:00"


def _make_app(tmp_path: Path) -> AppState:
    cfg = load_config("config.yaml")
    cfg = cfg.model_copy(update={"database": cfg.database.model_copy(update={"path": str(tmp_path / "i18n.db")})})
    return AppState(cfg)


def test_server_language_helpers() -> None:
    assert normalize_language("pt-BR") == "pt-BR"
    assert normalize_language("pt") == "pt-BR"
    assert normalize_language("en-US") == "en"
    assert normalize_language("es") == "es"
    assert normalize_language("fr") == "pt-BR"
    assert normalize_language(None) == "pt-BR"
    assert ui_text("en", "tray_open") == "Open panel"
    assert ui_text("es", "tray_new_session") == "Nueva sesión"
    assert ui_text("pt-BR", "tray_tab", tab="3") == "Aba 3"
    assert ui_text("en", "tray_tab", tab="3") == "Tab 3"
    assert ui_text("pt-BR", "chave_inexistente") == "chave_inexistente"


def test_language_and_welcome_settings_persist(tmp_path: Path) -> None:
    app = _make_app(tmp_path)
    try:
        settings = app.settings()
        assert settings["language"] == "pt-BR"
        assert settings["welcome_hidden"] is False
        app.update_settings({"language": "en", "welcome_hidden": True})
        assert app.language() == "en"
        assert app.get_state()["settings"]["language"] == "en"
        assert app.get_state()["settings"]["welcome_hidden"] is True
        # idioma inválido cai para pt-BR
        app.update_settings({"language": "xx"})
        assert app.language() == "pt-BR"
        app.update_settings({"language": "es"})
        assert app.language() == "es"
    finally:
        app.shutdown()
    reopened = _make_app(tmp_path)
    try:
        assert reopened.language() == "es"
        assert reopened.settings()["welcome_hidden"] is True
    finally:
        reopened.shutdown()


def test_footer_uses_2026_and_dynamic_app_version() -> None:
    static = Path("src/poe2loot/web/static")
    i18n = (static / "i18n.js").read_text(encoding="utf-8")
    app_js = (static / "app.js").read_text(encoding="utf-8")
    html = (static / "index.html").read_text(encoding="utf-8")
    assert i18n.count("ScorpioN PoE 2 Price Filter Loot - 2026 · v{version}") == 3
    assert "2027" not in i18n
    assert 'id="footerText"' in html and "2026" in html and 'data-i18n="footerText"' not in html
    assert "function renderFooter()" in app_js and "state.version" in app_js


def test_report_markdown_follows_language(tmp_path: Path) -> None:
    app = _make_app(tmp_path)
    try:
        session_id = app.current_session_id()
        cursor = app.db.execute(
            "INSERT INTO session_items(session_id, tab, tab_index, col, row, width, height, fingerprint, raw_text, "
            "name, base_type, rarity, status, tier, estimated_ex, suggested_text, created_at, updated_at) "
            "VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
            (
                session_id,
                "1",
                1,
                0,
                0,
                2,
                2,
                "fp-report",
                "raw",
                "Rare Boots",
                "Boots",
                "Rare",
                "done",
                "medium",
                15.0,
                "15 Exalted Orbs",
                NOW,
                NOW,
            ),
        )
        item_id = int(cursor.lastrowid or 0)
        app.db.execute(
            "INSERT INTO session_items(session_id, tab, tab_index, col, row, width, height, fingerprint, raw_text, "
            "name, base_type, rarity, status, tier, estimated_ex, created_at, updated_at) "
            "VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
            (
                session_id,
                "1",
                1,
                2,
                0,
                1,
                1,
                "fp-unknown",
                "raw",
                "Mystery Jewel",
                "",
                "Magic",
                "done",
                "unknown",
                None,
                NOW,
                NOW,
            ),
        )
        app.update_settings({"language": "en"})
        report_en = app.report_markdown()
        assert "Session Report" in report_en and "Financial summary" in report_en
        assert "Medium value" in report_en and "No price" in report_en
        assert "Rare Boots" in report_en  # item names/bases continuam em inglês
        app.update_settings({"language": "es"})
        report_es = app.report_markdown()
        assert "Informe de la Sesión" in report_es and "Resumen financiero" in report_es
        assert "Valor medio" in report_es
        app.update_settings({"language": "pt-BR"})
        report_pt = app.report_markdown()
        assert "Relatório da Sessão" in report_pt and "Resumo financeiro" in report_pt
        assert item_id > 0
    finally:
        app.shutdown()
