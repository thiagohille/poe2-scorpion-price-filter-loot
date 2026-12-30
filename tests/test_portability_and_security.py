from __future__ import annotations

import http.client
import json
import sys
from pathlib import Path
from typing import Any

import pytest

from poe2loot.app import REFERENCE_CLIENT_SIZE, REFERENCE_GRID, AppState, looks_like_item_text, serve_http
from poe2loot.config import load_config


def _make_app(tmp_path: Path) -> AppState:
    cfg = load_config("config.yaml")
    cfg = cfg.model_copy(
        update={"database": cfg.database.model_copy(update={"path": str(tmp_path / "portability.db")})}
    )
    return AppState(cfg)


def test_calibration_resolution_profiles_and_scaling(tmp_path: Path) -> None:
    app = _make_app(tmp_path)
    try:
        # 2560x1440: grade de referência medida ao vivo
        ref = app.calibration_for(None, REFERENCE_CLIENT_SIZE)
        assert ref is not None
        assert (ref.grid_x, ref.grid_y, ref.cell_w, ref.cell_h) == REFERENCE_GRID
        assert app.calibration_state()["status"] == "exact"

        # 1920x1080: grade embutida medida ao vivo (confirma a escala proporcional 0,75 da referência)
        assert (
            app.calibration_state()["profiles"] == ["1920x1080", "2560x1440"]
            or "1920x1080" in app.calibration_state()["profiles"]
        )
        full_hd = app.calibration_for(None, (1920, 1080))
        assert full_hd is not None
        assert app.calibration_state()["status"] == "exact"
        assert app.calibration_state()["detected"] == "1920x1080"
        assert full_hd.grid_x == pytest.approx(16.5)
        assert full_hd.grid_y == pytest.approx(160.5)
        assert full_hd.cell_w == pytest.approx(52.5)
        assert full_hd.cell_h == pytest.approx(52.5)

        # 3840x2160 (4K, também 16:9): escala proporcional ×1,5 da referência 2560x1440
        uhd = app.calibration_for(None, (3840, 2160))
        assert uhd is not None
        assert app.calibration_state()["status"] == "scaled"
        assert (uhd.grid_x, uhd.grid_y, uhd.cell_w, uhd.cell_h) == pytest.approx((33.0, 321.0, 105.0, 105.0))

        # 3440x1440 (ultrawide 21:9): grade exata medida ao vivo em print fullscreen (fica ~47px mais alta)
        ultrawide = app.calibration_for(None, (3440, 1440))
        assert ultrawide is not None
        assert app.calibration_state()["status"] == "exact"
        assert app.calibration_state()["detected"] == "3440x1440"
        assert (ultrawide.grid_x, ultrawide.grid_y, ultrawide.cell_w, ultrawide.cell_h) == pytest.approx(
            (21.0, 167.0, 70.12, 70.12)
        )
        assert "3440x1440" in app.calibration_state()["profiles"]
        # 2560x1600 (16:10): escala = altura/1440 = 1,111...
        tall = app.calibration_for(None, (2560, 1600))
        assert tall is not None
        assert app.calibration_state()["status"] == "scaled"
        scale = 1600 / 1440
        assert (tall.grid_x, tall.grid_y, tall.cell_w, tall.cell_h) == pytest.approx(
            (22.0 * scale, 214.0 * scale, 70.0 * scale, 70.0 * scale)
        )
        # resolução retrato/estreita demais: grade não cabe -> sem posição no mapa
        assert app.calibration_for(None, (1080, 1920)) is None
        state = app.calibration_state()
        assert state["status"] == "missing" and state["detected"] == "1080x1920"

        # perfil manual para 1920x1080 tem prioridade sobre a escala proporcional
        saved = app.save_calibration_profile(
            {
                "client_width": 1920,
                "client_height": 1080,
                "grid_x": 12.0,
                "grid_y": 150.0,
                "cell_w": 55.0,
                "cell_h": 55.0,
            }
        )
        assert saved["source"] == "manual"
        exact = app.calibration_for(None, (1920, 1080))
        assert exact is not None
        assert (exact.grid_x, exact.grid_y, exact.cell_w, exact.cell_h) == (12.0, 150.0, 55.0, 55.0)
        assert app.calibration_state()["status"] == "exact"
        assert "1920x1080" in app.get_state()["calibration"]["profiles"]

        # validação de perfis inválidos
        with pytest.raises(ValueError):
            app.save_calibration_profile(
                {"client_width": 1920, "client_height": 1080, "grid_x": 0, "grid_y": 0, "cell_w": 0, "cell_h": 50}
            )
        with pytest.raises(ValueError):
            app.save_calibration_profile(
                {
                    "client_width": 1920,
                    "client_height": 1080,
                    "grid_x": 100,
                    "grid_y": 100,
                    "cell_w": 200,
                    "cell_h": 200,
                }
            )
        with pytest.raises(ValueError):
            app.save_calibration_profile(
                {
                    "client_width": 1920,
                    "client_height": 1080,
                    "grid_x": 10,
                    "grid_y": 10,
                    "cell_w": 50,
                    "cell_h": 50,
                    "columns": 24,
                    "rows": 24,
                }
            )
        with pytest.raises(ValueError):
            app.save_calibration_profile({})
    finally:
        app.shutdown()

    # perfil persiste no banco entre reinícios
    reopened = _make_app(tmp_path)
    try:
        calibration = reopened.calibration_for(None, (1920, 1080))
        assert calibration is not None and calibration.grid_x == 12.0
    finally:
        reopened.shutdown()


def test_cursor_cell_uses_scaled_grid_and_degrades_without_calibration(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    app = _make_app(tmp_path)
    try:
        rect = {"value": (100, 50, 1600, 900)}
        monkeypatch.setattr(app, "_game_window_rect", lambda: rect["value"])
        import win32api

        # centro da célula (col=3, row=4) na grade proporcional 1600x900 (escala 0,625)
        scale = 1600 / 2560
        cell_w = 70.0 * scale
        cell_h = 70.0 * scale
        cursor = {
            "x": int(round(100 + 22.0 * scale + 3.5 * cell_w)),
            "y": int(round(50 + 214.0 * scale + 4.5 * cell_h)),
        }
        monkeypatch.setattr(win32api, "GetCursorPos", lambda: (cursor["x"], cursor["y"]))
        assert app.cursor_cell() == (3, 4)
        assert app.calibration_state()["status"] == "scaled"
        assert app.calibration_state()["detected"] == "1600x900"
        # 1920x1080 usa a grade embutida exata medida ao vivo
        rect["value"] = (100, 50, 1920, 1080)
        cursor["x"] = int(round(100 + 16.5 + 3.5 * 52.5))
        cursor["y"] = int(round(50 + 160.5 + 4.5 * 52.5))
        assert app.cursor_cell() == (3, 4)
        assert app.calibration_state()["status"] == "exact"

        # ultrawide 3440x1440: grade exata medida ao vivo (origem 21,167 e célula 70,12; mais alta que a referência)
        rect["value"] = (0, 0, 3440, 1440)
        cursor["x"] = int(round(21.0 + 3.5 * 70.12))
        cursor["y"] = int(round(167.0 + 4.5 * 70.12))
        assert app.cursor_cell() == (3, 4)
        assert app.calibration_state()["status"] == "exact"
        assert app.calibration_state()["detected"] == "3440x1440"

        # resolução retrato/estreita demais (grade não cabe) -> sem posição, sem tentar ler a tela
        rect["value"] = (0, 0, 1080, 1920)
        assert app.cursor_cell() == (None, None)
        assert app.calibration_state()["status"] == "missing"
        assert app.screen_scan(3, 4, None) is None
    finally:
        app.shutdown()


def test_localized_item_text_sets_notice_instead_of_silent_drop(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    assert looks_like_item_text("Item Class: Rings\nRarity: Rare\n")
    assert looks_like_item_text("Raridade: Raro\nClasse do Item: Anéis\n")
    assert looks_like_item_text("Rareza: Raro\nClase del objeto: Anillos\n")
    assert not looks_like_item_text("texto qualquer copiado do navegador")

    app = _make_app(tmp_path)
    played: list[tuple[Any, ...]] = []
    monkeypatch.setattr(
        "poe2loot.app.play_sound", lambda kind, volume, directory: played.append((kind, volume)) or True
    )
    try:
        assert app.capture_text("Raridade: Raro\nClasse do Item: Botas\n") == 0
        notice = app.notice()
        assert notice is not None
        assert notice["key"] == "noticeClientEnglish" and notice["params"]["lang"] == "pt-BR"
        state = app.get_state()
        assert state["notice"]["key"] == "noticeClientEnglish"
        assert state["counts"]["items"] == 0
        # som de alerta padrão (Alarme) é disparado junto com o aviso
        assert played and played[-1][0] == "ns_highmaps"
        # respeita configuração: desligado não toca; som escolhido é usado
        app.update_settings({"sound_alert": False})
        played.clear()
        assert app.capture_text("Raridade: Raro\nClasse do Item: Botas\n") == 0
        assert played == []
        app.update_settings({"sound_alert": True, "sound_alert_kind": "ns_chancing"})
        assert app.capture_text("Raridade: Raro\nClasse do Item: Botas\n") == 0
        assert played and played[-1][0] == "ns_chancing"

        # aviso expira depois de 2 minutos
        stored = json.loads(app.get_state_value("notice_json"))
        stored["ts"] = 0
        app.set_state_value("notice_json", json.dumps(stored))
        assert app.notice() is None

        # texto em inglês continua sendo capturado normalmente (mesmo sem janela do jogo)
        raw_en = (
            "Item Class: Boots\nRarity: Magic\nBaronness' Havoc Slippers of the Antitoxin\n--------\n"
            "Energy Shield: 20\n"
        )
        item_id = app.capture_text(raw_en)
        assert item_id > 0
        row = app.db.fetchone("SELECT col, row, status FROM session_items WHERE id = ?", (item_id,))
        assert row is not None and row["status"] == "pending"
    finally:
        app.shutdown()


def test_support_links_are_sanitized_and_exposed_in_state(tmp_path: Path) -> None:
    from poe2loot.i18n import ui_text

    app = _make_app(tmp_path)
    try:
        support = app.cfg.support.model_copy(
            update={"buy_me_a_coffee": "", "patreon": "", "paypal": "", "bitcoin": "", "pix_key": ""}
        )
        app.cfg = app.cfg.model_copy(update={"support": support})
        assert app.get_state()["support"] == []
        app.cfg = app.cfg.model_copy(
            update={
                "support": support.model_copy(
                    update={
                        "buy_me_a_coffee": "https://www.buymeacoffee.com/example",
                        "patreon": "javascript:alert(1)",
                    }
                )
            }
        )
        assert app.get_state()["support"] == [{"id": "coffee", "url": "https://www.buymeacoffee.com/example"}]
        app.cfg = app.cfg.model_copy(
            update={
                "support": support.model_copy(
                    update={"buy_me_a_coffee": "  ", "patreon": "https://www.patreon.com/example"}
                )
            }
        )
        assert app.get_state()["support"] == [{"id": "patreon", "url": "https://www.patreon.com/example"}]
        app.cfg = app.cfg.model_copy(
            update={
                "support": support.model_copy(
                    update={"paypal": "https://paypal.me/example", "patreon": "javascript:alert(2)"}
                )
            }
        )
        assert app.get_state()["support"] == [{"id": "paypal", "url": "https://paypal.me/example"}]
        # Bitcoin: aceita endereço legacy/bech32/taproot, prefixo bitcoin: e Lightning address; rejeita lixo
        assert app.get_state()["support_bitcoin"] == ""
        btc = "bc1qxy2kgdygjrsqtzq2n0yrf2493p83kkfjhx0wlh"
        app.cfg = app.cfg.model_copy(update={"support": support.model_copy(update={"bitcoin": f" bitcoin:{btc} "})})
        assert app.get_state()["support_bitcoin"] == btc
        app.cfg = app.cfg.model_copy(update={"support": support.model_copy(update={"bitcoin": "usuario@example.com"})})
        assert app.get_state()["support_bitcoin"] == "usuario@example.com"
        app.cfg = app.cfg.model_copy(update={"support": support.model_copy(update={"bitcoin": "javascript:alert(1)"})})
        assert app.get_state()["support_bitcoin"] == ""
        app.cfg = app.cfg.model_copy(
            update={"support": support.model_copy(update={"bitcoin": "1A1zP1eP5QGefi2DMPTfTL5SLmv7DivfNa"})}
        )
        assert app.get_state()["support_bitcoin"] == "1A1zP1eP5QGefi2DMPTfTL5SLmv7DivfNa"
        # LNURL (Lightning off-chain) com ou sem prefixo lightning: (normalizado em minúsculas)
        lnurl = (
            "lnurl1dp68gurn8ghj7ampd3kx2ar0veekzar0wd5xjtnrdakj7tnhv4kxctttdehhwm30d3h82unvwqh"
            "kxetww3exzmrnv4h8xef38yuevf2u"
        )
        app.cfg = app.cfg.model_copy(update={"support": support.model_copy(update={"bitcoin": lnurl})})
        assert app.get_state()["support_bitcoin"] == lnurl
        app.cfg = app.cfg.model_copy(
            update={"support": support.model_copy(update={"bitcoin": f"lightning:{lnurl.upper()}"})}
        )
        assert app.get_state()["support_bitcoin"] == lnurl
        # Pix: chave aleatória (EVP), e-mail, CPF/CNPJ e telefone; rejeita lixo
        assert app.get_state()["support_pix"] == ""
        evp = "123e4567-e89b-12d3-a456-426614174000"
        for key in (evp, "pix@example.com", "123.456.789-01", "12.345.678/0001-99", "+5511912345678"):
            app.cfg = app.cfg.model_copy(update={"support": support.model_copy(update={"pix_key": key})})
            assert app.get_state()["support_pix"] == key, key
        for bad in ("chave invalida", "abc", "123"):
            app.cfg = app.cfg.model_copy(update={"support": support.model_copy(update={"pix_key": bad})})
            assert app.get_state()["support_pix"] == "", bad
        assert "Apoie" in ui_text("pt-BR", "tray_support")
        assert "Support" in ui_text("en", "tray_support")
    finally:
        app.shutdown()


def _request(
    port: int,
    method: str,
    path: str,
    *,
    headers: dict[str, str] | None = None,
    body: bytes | None = None,
) -> tuple[int, dict[str, str], bytes]:
    conn = http.client.HTTPConnection("127.0.0.1", port, timeout=5)
    try:
        conn.request(method, path, body=body, headers=headers or {})
        response = conn.getresponse()
        data = response.read()
        return response.status, {k.lower(): v for k, v in response.getheaders()}, data
    finally:
        conn.close()


def test_http_server_blocks_invalid_host_and_cross_site_posts(tmp_path: Path) -> None:
    app = _make_app(tmp_path)
    server = serve_http(app, 0)
    port = int(server.server_address[1])
    try:
        # GET normal (Host local) funciona
        status, headers, body = _request(port, "GET", "/api/state")
        assert status == 200
        assert headers.get("x-content-type-options") == "nosniff"
        assert json.loads(body)["version"]

        # Host diferente de localhost/127.0.0.1 (DNS rebinding) -> 403
        status, _headers, _body = _request(port, "GET", "/api/state", headers={"Host": "evil.example"})
        assert status == 403
        status, _headers, _body = _request(port, "GET", "/api/state", headers={"Host": f"localhost:{port}"})
        assert status == 200

        # POST cross-site (CSRF) -> 403 e nada muda
        status, _headers, _body = _request(
            port,
            "POST",
            "/api/stash/add",
            headers={"Origin": "https://evil.example", "Content-Type": "application/json"},
            body=b"{}",
        )
        assert status == 403
        assert app.stashes() == [1]
        status, _headers, _body = _request(
            port,
            "POST",
            "/api/stash/add",
            headers={"Origin": f"http://127.0.0.1:{port}", "Sec-Fetch-Site": "cross-site"},
            body=b"{}",
        )
        assert status == 403
        assert app.stashes() == [1]

        # POST same-origin (ou sem Origin, ex.: smoke/CLI) funciona
        status, _headers, body = _request(
            port,
            "POST",
            "/api/stash/add",
            headers={"Origin": f"http://127.0.0.1:{port}", "Content-Type": "application/json"},
            body=b"{}",
        )
        assert status == 200 and app.stashes() == [1, 2]
        assert json.loads(body)["active_stash"] == 2

        # JSON inválido -> 400 (sem derrubar o handler)
        status, _headers, _body = _request(port, "POST", "/api/settings", body=b"{invalido")
        assert status == 400

        # rota de calibração manual
        payload = json.dumps(
            {"client_width": 1920, "client_height": 1080, "grid_x": 10, "grid_y": 150, "cell_w": 54, "cell_h": 54}
        ).encode("utf-8")
        status, _headers, body = _request(
            port, "POST", "/api/calibration", headers={"Content-Type": "application/json"}, body=payload
        )
        assert status == 200
        data = json.loads(body)
        assert data["calibration_saved"]["client_width"] == 1920
        assert "1920x1080" in data["calibration"]["profiles"]
    finally:
        server.shutdown()
        server.server_close()
        app.shutdown()


def test_windows_event_loop_import_guard() -> None:
    # garante que os testes rodam no mesmo interpretador com pywin32 (cursor real disponível no Windows)
    assert sys.platform == "win32"
