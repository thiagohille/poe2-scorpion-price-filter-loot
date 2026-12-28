from __future__ import annotations

from pathlib import Path

from poe2loot.app import AppState
from poe2loot.config import load_config
from poe2loot.parser import parse_clipboard


def _make_app(tmp_path: Path) -> AppState:
    cfg = load_config("config.yaml")
    cfg = cfg.model_copy(
        update={"database": cfg.database.model_copy(update={"path": str(tmp_path / "capture-test.db")})}
    )
    return AppState(cfg)


def test_parser_infers_base_type_for_magic_items() -> None:
    jewel = parse_clipboard(
        "Item Class: Jewels\nRarity: Magic\nShanking Emerald\n--------\nItem Level: 66\n--------\n"
        '{ Prefix Modifier "Shanking" (Tier: 1) — Physical }\n8(8-12)% increased Impale Magnitude\n'
    )
    assert jewel.base_type == "Emerald"
    assert jewel.display_name == "Shanking Emerald"
    robe = parse_clipboard(
        "Item Class: Body Armours\nRarity: Magic\n"
        "Baronness' Havoc Raiment of the Antitoxin\n--------\nEnergy Shield: 131\n"
    )
    assert robe.base_type == "Havoc Raiment"
    # raro com linha de base continua usando a linha do clipboard
    rare = parse_clipboard(
        "Item Class: Body Armours\nRarity: Rare\nGlyph Cloak\nHavoc Raiment\n--------\nEnergy Shield: 405\n"
    )
    assert rare.base_type == "Havoc Raiment"


def test_capture_removes_overlapping_stale_rows_and_sets_icon(tmp_path: Path) -> None:
    app = _make_app(tmp_path)
    try:
        app.cursor_cell = lambda tab: (2, 9)  # type: ignore[method-assign]
        app.screen_scan = lambda col, row, expected: (7, 2, 3, 2, None, 0.5)  # type: ignore[method-assign]
        session_id = app.current_session_id()
        now = "2026-01-01T00:00:00+00:00"
        cursor = app.db.execute(
            "INSERT INTO session_items(session_id, tab, tab_index, col, row, width, height, fingerprint, raw_text, "
            "name, base_type, rarity, status, created_at, updated_at) VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
            (session_id, "1", 1, 2, 9, 1, 1, "old-fp", "old", "Old Jewel", "Emerald", "Rare", "done", now, now),
        )
        old_id = int(cursor.lastrowid or 0)
        raw = (
            "Item Class: Body Armours\nRarity: Magic\nBaronness' Havoc Raiment of the Antitoxin\n--------\n"
            "Energy Shield: 131\n--------\nRequires: Level 61, 105 (unmet) Int\n"
        )
        item_id = app.capture_text(raw)
        row = app.db.fetchone(
            "SELECT base_type, col, row, width, height, icon_url FROM session_items WHERE id = ?", (item_id,)
        )
        assert row is not None
        assert row["base_type"] == "Havoc Raiment"
        assert (row["col"], row["row"], row["width"], row["height"]) == (2, 7, 2, 3)
        assert str(row["icon_url"]).endswith("BodyInt13.webp")
        assert app.db.fetchone("SELECT id FROM session_items WHERE id = ?", (old_id,)) is None
        # item concluído como unknown (sem anúncios) deve contar em "sem preço"
        app.update_item(item_id, status="done", tier="unknown", estimated_ex=None)
        state = app.get_state()
        assert state["counts"]["unknown"] == 1
        item_state = next(i for i in state["items"] if i["id"] == item_id)
        assert str(item_state["icon_url"]).endswith("BodyInt13.webp")
    finally:
        app.shutdown()


def test_state_icon_infers_clean_art_for_legacy_magic_rows(tmp_path: Path) -> None:
    app = _make_app(tmp_path)
    try:
        session_id = app.current_session_id()
        now = "2026-01-01T00:00:00+00:00"
        cursor = app.db.execute(
            "INSERT INTO session_items(session_id, tab, tab_index, col, row, width, height, fingerprint, raw_text, "
            "name, base_type, rarity, status, created_at, updated_at) VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
            (session_id, "1", 1, 2, 9, 1, 1, "legacy-fp", "raw", "Shanking Emerald", "", "Magic", "done", now, now),
        )
        item_id = int(cursor.lastrowid or 0)
        state = app.get_state()
        item = next(i for i in state["items"] if i["id"] == item_id)
        assert str(item["icon_url"]).endswith("EmeraldJewel.webp")
        assert item["base_type"] == ""
        report = app.report_markdown()
        assert "Sem preço" in report and "Shanking Emerald" in report
    finally:
        app.shutdown()
