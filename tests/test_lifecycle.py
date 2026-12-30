from __future__ import annotations

import os
import time
from pathlib import Path

import pytest

from poe2loot import app as appmod
from poe2loot.app import AppState
from poe2loot.config import load_config


def _cfg(tmp_path: Path):
    cfg = load_config("config.yaml")
    return cfg.model_copy(
        update={"database": cfg.database.model_copy(update={"path": str(tmp_path / "lifecycle.db")})}
    )


def test_muted_app_never_plays_sounds(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    played: list[tuple[str, float]] = []
    monkeypatch.setattr(appmod, "play_sound", lambda kind, volume, directory: played.append((kind, volume)) or True)
    app = AppState(_cfg(tmp_path), muted=True)
    try:
        assert app.play_tier_sound("medium") is False
        assert app.play_tier_sound("high") is False
        assert app.play_ranking_sound("champion") is False
        assert app.play_ranking_sound("rank") is False
        assert app.play_complete_sound() is False
        assert app.play_alert_sound() is False
        assert app.test_sound("ns_currency") is False
        assert played == []
    finally:
        app.shutdown()


def test_shutdown_prevents_late_timer_sounds(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    played: list[tuple[str, float]] = []
    monkeypatch.setattr(appmod, "play_sound", lambda kind, volume, directory: played.append((kind, volume)) or True)
    app = AppState(_cfg(tmp_path))
    app.shutdown()
    assert app.play_tier_sound("medium") is False
    assert app.play_complete_sound() is False
    assert played == []


def test_shutdown_is_idempotent(tmp_path: Path) -> None:
    app = AppState(_cfg(tmp_path))
    app.shutdown()
    app.shutdown()  # segunda chamada nao recria sessao nem falha
    assert app._shutdown_done is True


def test_headless_start_does_not_spawn_background_workers(tmp_path: Path) -> None:
    app = AppState(_cfg(tmp_path), muted=True)
    try:
        app.start(background=False)
        assert app._pricer.is_alive() is False
        assert app.muted is True
        assert app._stop.is_set() is False
    finally:
        app.shutdown()


def test_headless_start_does_not_price_pending_items(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    played: list[tuple[str, float]] = []
    monkeypatch.setattr(appmod, "play_sound", lambda kind, volume, directory: played.append((kind, volume)) or True)
    app = AppState(_cfg(tmp_path), muted=True)
    try:
        sid = app.current_session_id()
        raw = "Item Class: One Hand Maces\nRarity: Rare\nTest\nTorment Club\n"
        cursor = app.db.execute(
            "INSERT INTO session_items(session_id, tab, tab_index, col, row, width, height, fingerprint, raw_text, "
            "status, created_at, updated_at) VALUES (?,?,?,?,?,?,?,?,?,?,?,?)",
            (sid, "1", 1, 0, 0, 2, 3, "fp-pending-test", raw, "pending", "2026-01-01", "2026-01-01"),
        )
        item_id = int(cursor.lastrowid or 0)
        app.start(background=False)
        time.sleep(0.3)
        row = app.db.fetchone("SELECT status FROM session_items WHERE id = ?", (item_id,))
        assert row is not None and row["status"] == "pending"
        assert played == []
    finally:
        app.shutdown()


def test_single_instance_lock_blocks_second_copy(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    monkeypatch.setattr(appmod, "APP_DIR", tmp_path)
    monkeypatch.setattr(appmod, "_INSTANCE_MUTEX_NAME", f"Local\\ScorpioNPriceFilterLoot_test_{os.getpid()}")
    first = appmod._acquire_single_instance_lock()
    assert first is not None
    try:
        assert appmod._acquire_single_instance_lock() is None
    finally:
        first.close()
    third = appmod._acquire_single_instance_lock()
    assert third is not None
    third.close()


def test_second_instance_opens_browser_only_in_gui_mode(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(appmod, "_acquire_single_instance_lock", lambda: None)
    opened: list[str] = []
    monkeypatch.setattr(appmod.webbrowser, "open", lambda url: opened.append(url))
    assert appmod.main(["--headless"]) == 0
    assert opened == []
    assert appmod.main([]) == 0
    assert len(opened) == 1 and opened[0].startswith("http://127.0.0.1:")
