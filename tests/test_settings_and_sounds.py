from __future__ import annotations

import asyncio
import io
import json
import wave
from pathlib import Path

import pytest

from poe2loot import app as appmod
from poe2loot.app import AppState
from poe2loot.config import load_config
from poe2loot.pricing.statistics import PRICING_MODEL_VERSION
from poe2loot.sounds import build_wav, ensure_wav


def _wav_info(data: bytes) -> tuple[int, int, int, float]:
    with wave.open(io.BytesIO(data), "rb") as handle:
        frames = handle.getnframes()
        rate = handle.getframerate()
        return handle.getnchannels(), handle.getsampwidth(), rate, frames / rate


def test_sounds_generate_valid_wav_with_distinct_durations() -> None:
    from poe2loot.sounds import SOUND_KINDS, normalize_sound_kind, sound_duration

    short = build_wav("ns_leveling", 0.8)
    classic = build_wav("sparkle", 0.8)
    long_sound = build_wav("ns_placeholder", 0.8)
    assert short[:4] == b"RIFF" and classic[:4] == b"RIFF" and long_sound[:4] == b"RIFF"
    ch_s, width_s, rate_s, dur_s = _wav_info(short)
    ch_c, width_c, rate_c, dur_c = _wav_info(classic)
    ch_l, width_l, rate_l, dur_l = _wav_info(long_sound)
    assert (ch_s, width_s, rate_s) == (2, 2, 44100)
    assert (ch_c, width_c, rate_c) == (1, 2, 44100)
    assert (ch_l, width_l, rate_l) == (2, 2, 44100)
    assert 0.8 <= dur_s <= 1.0
    assert 0.5 <= dur_c <= 0.7
    assert 3.0 <= dur_l <= 3.5
    assert short != classic != long_sound
    # catálogo misto: 9 sons NeverSink (WAVs reais, padrões) + 6 clássicos opcionais de síntese
    assert SOUND_KINDS == (
        "ns_veryvaluable",
        "ns_maybevaluable",
        "ns_uniques",
        "ns_currency",
        "ns_highmaps",
        "ns_maps",
        "ns_chancing",
        "ns_leveling",
        "ns_placeholder",
        "sparkle",
        "medium",
        "tritone",
        "bell",
        "podium",
        "champion",
    )
    # sons antigos/removidos (e os 5 candidatos descartados) saem do catálogo e caem no fallback
    removed_kinds = (
        "coin",
        "high",
        "divine",
        "harp",
        "coins",
        "alert",
        "kalimba",
        "droplet",
        "vibes",
        "cascade",
        "pulse",
    )
    for legacy in removed_kinds:
        assert legacy not in SOUND_KINDS
        assert normalize_sound_kind(legacy, "ns_currency") == "ns_currency"
    wavs = {kind: build_wav(kind, 0.8) for kind in SOUND_KINDS}
    for kind, data in wavs.items():
        assert data[:4] == b"RIFF"
        ch, width, rate, duration = _wav_info(data)
        assert ch in (1, 2) and (width, rate) == (2, 44100)
        assert duration == pytest.approx(sound_duration(kind), abs=0.02)
    assert len(set(wavs.values())) == len(SOUND_KINDS)
    assert len({round(sound_duration(k), 2) for k in SOUND_KINDS}) == len(SOUND_KINDS)
    # volume 0 gera silêncio; volume 1 devolve o original (NeverSink) e difere de 0.5 (clássico)
    silent = build_wav("ns_uniques", 0.0)
    assert set(silent[44:]) == {0}
    assert build_wav("ns_uniques", 1.0) != build_wav("ns_uniques", 0.5)
    assert build_wav("sparkle", 1.0) != build_wav("sparkle", 0.5)
    assert set(build_wav("sparkle", 0.0)[44:]) == {0}
    with pytest.raises(ValueError):
        build_wav("inexistente")


def test_ensure_wav_writes_file_once(tmp_path: Path) -> None:
    from poe2loot.sounds import SYNTH_VERSION

    path = ensure_wav("ns_currency", 0.5, tmp_path)
    assert path.exists() and path.name == f"ns_currency_v{SYNTH_VERSION}_50.wav"
    mtime = path.stat().st_mtime_ns
    again = ensure_wav("ns_currency", 0.5, tmp_path)
    assert again == path and again.stat().st_mtime_ns == mtime


def _make_app(tmp_path: Path) -> AppState:
    cfg = load_config("config.yaml")
    cfg = cfg.model_copy(
        update={"database": cfg.database.model_copy(update={"path": str(tmp_path / "app-settings.db")})}
    )
    return AppState(cfg)


def test_settings_roundtrip_persists_without_stash_names(tmp_path: Path) -> None:
    app = _make_app(tmp_path)
    try:
        assert "stash_folder" not in app.settings() and "tabs" not in app.settings()
        assert app.stashes() == [1] and app.get_active_stash() == 1
        saved = app.update_settings({"sound_high": False, "sound_medium": True, "sound_volume": 0.5})
        assert saved["sound_high"] is False and saved["sound_medium"] is True
        assert saved["sound_volume"] == 0.5
        # valores inválidos não quebram
        app.update_settings({"sound_volume": 99})
        assert app.settings()["sound_volume"] == 1.0
    finally:
        app.shutdown()

    reopened = _make_app(tmp_path)
    try:
        assert reopened.settings()["sound_high"] is False
        assert reopened.stashes() == [1] and reopened.get_active_stash() == 1
    finally:
        reopened.shutdown()


def test_default_sound_preset_and_legacy_migration(tmp_path: Path) -> None:
    from poe2loot.sounds import (
        DEFAULT_ALERT_KIND,
        DEFAULT_CHAMPION_KIND,
        DEFAULT_COMPLETE_KIND,
        DEFAULT_HIGH_KIND,
        DEFAULT_MEDIUM_KIND,
        DEFAULT_RANK_KIND,
    )

    # padrões NeverSink: alto=Tesouro, médio=Ouro, concluído=Varredura,
    # aviso=Alarme, 2º/3º=Elite, Top 1=Lendário
    assert (
        DEFAULT_MEDIUM_KIND,
        DEFAULT_HIGH_KIND,
        DEFAULT_COMPLETE_KIND,
        DEFAULT_ALERT_KIND,
        DEFAULT_RANK_KIND,
        DEFAULT_CHAMPION_KIND,
    ) == (
        "ns_currency",
        "ns_maybevaluable",
        "ns_leveling",
        "ns_highmaps",
        "ns_uniques",
        "ns_veryvaluable",
    )
    expected = {
        "sound_medium_kind": "ns_currency",
        "sound_high_kind": "ns_maybevaluable",
        "sound_complete_kind": "ns_leveling",
        "sound_alert_kind": "ns_highmaps",
        "sound_rank_kind": "ns_uniques",
        "sound_champion_kind": "ns_veryvaluable",
    }

    app = _make_app(tmp_path)
    try:
        s = app.settings()
        for key, value in expected.items():
            assert s[key] == value
        assert s["sound_defaults_version"] == 4
        # banco antigo (v0.8.1/0.8.2) com os 6 clássicos de síntese salvos: migra para os padrões NeverSink
        app.set_state_value(
            "settings_json",
            json.dumps(
                {
                    "sound_medium_kind": "sparkle",
                    "sound_high_kind": "tritone",
                    "sound_complete_kind": "medium",
                    "sound_alert_kind": "bell",
                    "sound_rank_kind": "podium",
                    "sound_champion_kind": "champion",
                    "sound_defaults_version": 2,
                }
            ),
        )
    finally:
        app.shutdown()

    migrated = _make_app(tmp_path)
    try:
        s = migrated.settings()
        for key, value in expected.items():
            assert s[key] == value
        # versão 3 (NeverSink puro): chaves ns_ são preservadas; clássicos antigos ainda migram
        migrated.set_state_value(
            "settings_json",
            json.dumps(
                {
                    "sound_medium_kind": "ns_uniques",
                    "sound_high_kind": "ns_veryvaluable",
                    "sound_complete_kind": "ns_maps",
                    "sound_alert_kind": "sparkle",
                    "sound_rank_kind": "ns_chancing",
                    "sound_champion_kind": "tritone",
                    "sound_defaults_version": 3,
                }
            ),
        )
    finally:
        migrated.shutdown()

    v3 = _make_app(tmp_path)
    try:
        s = v3.settings()
        assert s["sound_medium_kind"] == "ns_uniques"
        assert s["sound_high_kind"] == "ns_veryvaluable"
        assert s["sound_complete_kind"] == "ns_maps"
        assert s["sound_alert_kind"] == "ns_highmaps"  # clássico antigo -> padrão
        assert s["sound_rank_kind"] == "ns_chancing"
        assert s["sound_champion_kind"] == "ns_veryvaluable"  # clássico antigo -> padrão
        # na v4, escolhas explícitas (NeverSink ou clássicos opcionais) são preservadas
        saved = v3.update_settings(
            {
                "sound_medium_kind": "sparkle",
                "sound_high_kind": "ns_veryvaluable",
                "sound_complete_kind": "tritone",
                "sound_alert_kind": "bell",
                "sound_rank_kind": "podium",
                "sound_champion_kind": "champion",
            }
        )
        assert saved["sound_defaults_version"] == 4
        for key, value in {
            "sound_medium_kind": "sparkle",
            "sound_high_kind": "ns_veryvaluable",
            "sound_complete_kind": "tritone",
            "sound_alert_kind": "bell",
            "sound_rank_kind": "podium",
            "sound_champion_kind": "champion",
        }.items():
            assert saved[key] == value
    finally:
        v3.shutdown()

    custom = _make_app(tmp_path)
    try:
        s = custom.settings()
        assert s["sound_medium_kind"] == "sparkle"
        assert s["sound_high_kind"] == "ns_veryvaluable"
        assert s["sound_complete_kind"] == "tritone"
        assert s["sound_alert_kind"] == "bell"
        assert s["sound_rank_kind"] == "podium"
        assert s["sound_champion_kind"] == "champion"
        # chaves desconhecidas/removidas caem no padrão do respectivo evento
        custom.set_state_value(
            "settings_json",
            json.dumps(
                {
                    "sound_defaults_version": 4,
                    "sound_medium_kind": "harp",
                    "sound_high_kind": "coin",
                    "sound_complete_kind": "kalimba",
                    "sound_alert_kind": "alert",
                }
            ),
        )
    finally:
        custom.shutdown()

    fallback = _make_app(tmp_path)
    try:
        s = fallback.settings()
        for key, value in expected.items():
            assert s[key] == value
    finally:
        fallback.shutdown()


def test_session_stashes_add_select_clear_and_new_session(tmp_path: Path) -> None:
    app = _make_app(tmp_path)
    try:
        sid = app.current_session_id()
        assert app.stashes() == [1] and app.get_active_stash() == 1
        # adicionar Stash 2 já a deixa ativa
        assert app.add_stash() == 2
        assert app.stashes() == [1, 2] and app.get_active_stash() == 2
        # itens em páginas diferentes não se misturam
        now = "2026-01-01T00:00:00+00:00"
        for tab, fp in (("1", "fp-1"), ("2", "fp-2")):
            app.db.execute(
                "INSERT INTO session_items(session_id, tab, tab_index, col, row, width, height, fingerprint, "
                "raw_text, status, created_at, updated_at) VALUES (?,?,?,?,?,?,?,?,?,?,?,?)",
                (sid, tab, int(tab), 0, 0, 1, 1, fp, "raw", "done", now, now),
            )
        app.set_active_stash(1)
        assert app.get_active_stash() == 1
        with pytest.raises(ValueError):
            app.set_active_stash(9)
        # limpar a Stash 1 remove só os itens dela; a Stash 2 permanece e a página continua existindo
        assert app.clear_stash() == 1
        assert app.db.fetchone("SELECT id FROM session_items WHERE fingerprint = 'fp-1'") is None
        assert app.db.fetchone("SELECT id FROM session_items WHERE fingerprint = 'fp-2'") is not None
        assert app.stashes() == [1, 2]
        state = app.get_state()
        assert state["active_stash"] == 1 and state["stashes"] == [1, 2]
        assert "active_tab" not in state and "tabs" not in state
        # nova sessão volta a ter apenas a Stash 1 (itens antigos ficam no banco para histórico)
        new_sid = app.new_session()
        assert new_sid != sid
        assert app.stashes() == [1] and app.get_active_stash() == 1
        assert (
            app.db.fetchone("SELECT id FROM session_items WHERE session_id = ? AND fingerprint = 'fp-2'", (sid,))
            is not None
        )
    finally:
        app.shutdown()


def test_cached_valuation_requires_current_pricing_version(tmp_path: Path) -> None:
    app = _make_app(tmp_path)
    try:
        sid = app.current_session_id()
        now = "2026-01-01T00:00:00+00:00"

        def insert_raw(raw: str | None) -> int:
            cur = app.db.execute(
                "INSERT INTO session_items(session_id, tab, tab_index, col, row, width, height, fingerprint, raw_text, "
                "status, valuation_json, created_at, updated_at) VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?)",
                (sid, "1", 1, 0, 0, 1, 1, "fp-cache", "raw", "done", raw, now, now),
            )
            return int(cur.lastrowid or 0)

        insert_raw(json.dumps({"details": {"pricing_version": "5"}}))
        assert app.find_cached_valuation("fp-cache", 999) is None
        new_raw = json.dumps({"details": {"pricing_version": PRICING_MODEL_VERSION}})
        new_id = insert_raw(new_raw)
        assert app.find_cached_valuation("fp-cache", 999) == new_raw
        # o proprio item novo nao conta como cache; o antigo sem versao e ignorado
        assert app.find_cached_valuation("fp-cache", new_id) is None
        # cache de valuation vale so dentro da mesma sessao (nao reaproveita preco antigo em nova sessao)
        app.new_session()
        assert app.find_cached_valuation("fp-cache", 0) is None
    finally:
        app.shutdown()


def test_tier_sound_respects_toggles_and_volume(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    app = _make_app(tmp_path)
    calls: list[tuple[str, float]] = []
    monkeypatch.setattr(appmod, "play_sound", lambda kind, volume, directory: calls.append((kind, volume)) or True)
    try:
        app.update_settings({"sound_high": True, "sound_medium": False, "sound_volume": 0.4})
        assert app.play_tier_sound("high") is True
        assert app.play_tier_sound("medium") is False
        assert app.play_tier_sound("junk") is False
        assert calls == [("ns_maybevaluable", 0.4)]
        app.update_settings({"sound_high": False, "sound_medium": True})
        assert app.play_tier_sound("high") is False
        assert app.play_tier_sound("medium") is True
        assert calls[-1] == ("ns_currency", 0.4)
        # sons escolhidos nas configurações são respeitados
        app.update_settings(
            {"sound_high": True, "sound_high_kind": "sparkle", "sound_medium_kind": "classico_invalido"}
        )
        assert app.settings()["sound_medium_kind"] == "ns_currency"  # inválido mantém o padrão
        assert app.play_tier_sound("high") is True
        assert calls[-1] == ("sparkle", 0.4)
        assert len(calls) == 3
        # volume com precisão de 1%
        saved = app.update_settings({"sound_volume": 0.37})
        assert saved["sound_volume"] == 0.37
    finally:
        app.shutdown()


def test_complete_sound_on_last_pending_item(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    from poe2loot.models.item import ItemFamily
    from poe2loot.models.valuation import Tier, Valuation

    app = _make_app(tmp_path)
    calls: list[tuple[str, float]] = []
    monkeypatch.setattr(appmod, "play_sound", lambda kind, volume, directory: calls.append((kind, volume)) or True)
    try:
        app.update_settings({"sound_complete": True, "sound_volume": 0.8})
        # dois itens pendentes na mesma sessão
        ids = []
        for idx in range(2):
            cur = app.db.execute(
                "INSERT INTO session_items(session_id, tab, tab_index, col, row, width, height, fingerprint, raw_text, "
                "status, created_at, updated_at) VALUES (?,?,?,?,?,?,?,?,?,?,?,?)",
                (
                    app.current_session_id(),
                    "1",
                    1,
                    idx,
                    0,
                    1,
                    1,
                    f"fp-comp-{idx}",
                    "raw",
                    "pending",
                    "2026-01-01",
                    "2026-01-01",
                ),
            )
            ids.append(int(cur.lastrowid or 0))
        val = Valuation(strategy="test", family=ItemFamily.UNKNOWN, tier=Tier.JUNK, estimated_ex=None)
        # primeiro termina, ainda sobra 1 pendente -> não toca o som de conclusão
        app.save_valuation(ids[0], val, None)
        assert calls == []
        # último pendente termina -> toca o toque padrão (ns_leveling = Varredura)
        app.save_valuation(ids[1], val, None)
        assert calls == [("ns_leveling", 0.8)]
        # desligado ou som escolhido respeitado
        app.update_settings({"sound_complete": False})
        assert app.play_complete_sound() is False
        app.update_settings({"sound_complete": True, "sound_complete_kind": "ns_maps", "sound_volume": 0.42})
        assert app.play_complete_sound() is True
        assert calls[-1] == ("ns_maps", 0.42)
    finally:
        app.shutdown()


def test_ranking_sounds_respect_toggles_kinds_and_volume(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    app = _make_app(tmp_path)
    calls: list[tuple[str, float]] = []
    monkeypatch.setattr(appmod, "play_sound", lambda kind, volume, directory: calls.append((kind, volume)) or True)
    try:
        app.update_settings({"sound_volume": 0.35})
        assert app.play_ranking_sound("rank") is True
        assert app.play_ranking_sound("champion") is True
        assert app.play_ranking_sound("desconhecido") is False
        assert calls == [("ns_uniques", 0.35), ("ns_veryvaluable", 0.35)]
        app.update_settings(
            {
                "sound_rank": False,
                "sound_champion": True,
                "sound_champion_kind": "tritone",
                "sound_rank_kind": "ns_maps",
                "sound_volume": 0.61,
            }
        )
        assert app.play_ranking_sound("rank") is False
        assert app.play_ranking_sound("champion") is True
        assert calls[-1] == ("tritone", 0.61)
        app.update_settings({"sound_champion": False, "sound_rank": True})
        assert app.play_ranking_sound("champion") is False
        assert app.play_ranking_sound("rank") is True
        assert calls[-1] == ("ns_maps", 0.61)
    finally:
        app.shutdown()


def test_refresh_rates_force_bypasses_scout_cache(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    app = _make_app(tmp_path)
    calls: list[dict[str, object]] = []

    async def fake_scout(http: object = None, **kwargs: object) -> None:
        calls.append(dict(kwargs))
        return None

    monkeypatch.setattr(app, "scout_snapshot", fake_scout)
    try:
        asyncio.run(app.refresh_rates(force=True))
        asyncio.run(app.refresh_rates(force=False))
        assert calls == [
            {"fetch_catalog": False, "use_cache": False},
            {"fetch_catalog": False, "use_cache": True},
        ]
    finally:
        app.shutdown()


def test_rates_auto_interval_and_icon_cache_migration(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    app = _make_app(tmp_path)
    calls: list[int] = []
    try:
        # estado expõe o intervalo e o tempo restante do auto-update (15 min)
        auto = app.get_state()["rates_auto"]
        assert auto["minutes"] == 15
        assert 0 < auto["next_in"] <= 15 * 60
        # ainda não venceu -> não atualiza
        assert app._auto_refresh_rates_if_due() is False
        # venceu -> chama o refresh em background e reinicia o contador
        monkeypatch.setattr(app, "_refresh_rates_bg", lambda: calls.append(1))
        app._rates_auto_at = app._rates_auto_at.replace(year=2000)
        assert app._auto_refresh_rates_if_due() is True
        assert calls == [1]
        assert app.get_state()["rates_auto"]["next_in"] > 14 * 60
        # cache de ícones antigo (CDN poe2db) é limpo na troca para a fonte nova (pobredux)
        app.db.execute(
            "INSERT OR REPLACE INTO item_icons(token, key, image_b64, updated_at) VALUES (?,?,?,?)",
            (
                "old",
                "Art/2DItems/Weapons/TwoHandWeapons/Bows/Basetypes/Bow12",
                "data:image/webp;base64,AAAA",
                "2026-01-01T00:00:00+00:00",
            ),
        )
        app.set_state_value("icon_source_version", "old-source")
    finally:
        app.shutdown()
    reopened = _make_app(tmp_path)
    try:
        row = reopened.db.fetchone("SELECT COUNT(*) AS n FROM item_icons")
        assert row is not None and int(row["n"]) == 0
        assert reopened.get_state_value("icon_source_version") == "pobredux-1"
    finally:
        reopened.shutdown()


def test_native_window_allows_report_download(monkeypatch: pytest.MonkeyPatch) -> None:
    from types import SimpleNamespace

    import webview

    from poe2loot.app import run_native

    state: dict[str, object] = {}

    class Events:
        def __iadd__(self, other: object) -> Events:
            return self

    monkeypatch.setattr(webview, "create_window", lambda *a, **k: SimpleNamespace(events=Events()))
    monkeypatch.setattr(webview, "start", lambda **kwargs: state.update(kwargs))
    old = webview.settings.get("ALLOW_DOWNLOADS")
    try:
        run_native(SimpleNamespace(_webview_window=None), "http://127.0.0.1:8765/")  # type: ignore[arg-type]
        assert webview.settings["ALLOW_DOWNLOADS"] is True
        assert state.get("gui") == "edgechromium"
    finally:
        if old is None:
            webview.settings.pop("ALLOW_DOWNLOADS", None)
        else:
            webview.settings["ALLOW_DOWNLOADS"] = old


def test_theme_setting_persists_and_validates(tmp_path: Path) -> None:
    app = _make_app(tmp_path)
    try:
        # Scorpion e o tema oficial (roxo + azul neon, combina com a logo nova)
        assert app.settings()["theme"] == "scorpion"
        for theme in ("ember", "ivory", "obsidian", "scorpion"):
            assert app.update_settings({"theme": theme})["theme"] == theme
            assert app.get_state()["settings"]["theme"] == theme
        # nome antigo "twitch" e migrado para "scorpion"
        assert app.update_settings({"theme": "twitch"})["theme"] == "scorpion"
        # tema invalido cai para o tema oficial
        assert app.update_settings({"theme": "neon-invalido"})["theme"] == "scorpion"
        assert app.update_settings({"theme": "ivory"})["theme"] == "ivory"
    finally:
        app.shutdown()
    reopened = _make_app(tmp_path)
    try:
        assert reopened.settings()["theme"] == "ivory"
    finally:
        reopened.shutdown()
