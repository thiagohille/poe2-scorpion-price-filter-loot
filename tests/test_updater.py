from __future__ import annotations

import hashlib
import http.client
import json
import time
import urllib.error
from datetime import UTC, datetime, timedelta
from pathlib import Path

import pytest

from poe2loot import __version__, updater
from poe2loot import app as appmod
from poe2loot.app import AppState, serve_http
from poe2loot.config import load_config

REPO = "owner/repo"
EXE_URL = f"https://github.com/{REPO}/releases/download/v9.9.9/ScorpioNPriceFilterLoot.exe"
SHA_URL = f"https://github.com/{REPO}/releases/download/v9.9.9/ScorpioNPriceFilterLoot.exe.sha256"


class _Response:
    def __init__(
        self,
        data: bytes,
        *,
        final_url: str = "",
        headers: dict[str, str] | None = None,
    ) -> None:
        self._data = data
        self._pos = 0
        self._final_url = final_url
        self.headers = headers or {}

    def geturl(self) -> str:
        return self._final_url

    def read(self, n: int = -1) -> bytes:
        if n is None or n < 0:
            out = self._data[self._pos :]
            self._pos = len(self._data)
            return out
        out = self._data[self._pos : self._pos + n]
        self._pos += len(out)
        return out

    def __enter__(self) -> _Response:
        return self

    def __exit__(self, *args: object) -> bool:
        return False


def _payload(**overrides: object) -> dict[str, object]:
    payload: dict[str, object] = {
        "tag_name": "v9.9.9",
        "name": "Release 9.9.9",
        "html_url": f"https://github.com/{REPO}/releases/tag/v9.9.9",
        "published_at": "2026-12-28T00:00:00Z",
        "draft": False,
        "prerelease": False,
        "assets": [
            {"name": updater.EXE_ASSET_NAME, "browser_download_url": EXE_URL, "size": 2049},
            {"name": updater.SHA_ASSET_NAME, "browser_download_url": SHA_URL, "size": 95},
        ],
    }
    payload.update(overrides)
    return payload


def _info(exe_bytes: bytes, digest: str | None = None) -> dict[str, object]:
    sha = digest or hashlib.sha256(exe_bytes).hexdigest()
    return {
        "repo": REPO,
        "latest_version": "9.9.9",
        "tag": "v9.9.9",
        "html_url": f"https://github.com/{REPO}/releases/tag/v9.9.9",
        "published_at": "2026-12-28T00:00:00Z",
        "exe_url": EXE_URL,
        "sha_url": SHA_URL,
        "asset_size": len(exe_bytes),
        "checked_at": "2026-12-28T00:00:00+00:00",
        "available": True,
        "_sha": sha,
    }


def _make_app(tmp_path: Path) -> AppState:
    cfg = load_config("config.yaml")
    cfg = cfg.model_copy(
        update={
            "database": cfg.database.model_copy(update={"path": str(tmp_path / "app-updater.db")}),
            "update": cfg.update.model_copy(update={"repo": REPO, "timeout_seconds": 1.0, "check_interval_hours": 6.0}),
        }
    )
    return AppState(cfg)


def test_version_parsing_and_comparison() -> None:
    assert updater.parse_version("v0.8.0") == (0, 8, 0)
    assert updater.parse_version("1.2.3-beta") == (1, 2, 3)
    assert updater.is_newer_version("0.8.0", "0.7.1") is True
    assert updater.is_newer_version("v0.8.0", "0.8") is False
    assert updater.is_newer_version("0.7.1", "0.8.0") is False
    assert updater.is_newer_version("1.0", "0.9.9") is True
    assert updater.is_newer_version("invalida", "0.8.0") is False
    with pytest.raises(ValueError):
        updater.parse_version("abc")

    now = datetime(2026, 12, 28, 12, 0, tzinfo=UTC)
    fresh = {"checked_at": (now - timedelta(hours=1)).isoformat()}
    old = {"checked_at": (now - timedelta(hours=7)).isoformat()}
    assert updater.cache_is_fresh(fresh, 6.0, now=now) is True
    assert updater.cache_is_fresh(old, 6.0, now=now) is False
    assert updater.cache_is_fresh(None, 6.0, now=now) is False
    assert updater.cache_is_fresh({"checked_at": "invalido"}, 6.0, now=now) is False


def test_check_for_update_uses_public_release_page_without_api(monkeypatch: pytest.MonkeyPatch) -> None:
    latest_url = f"https://github.com/{REPO}/releases/latest"
    tag_url = f"https://github.com/{REPO}/releases/tag/v9.9.9"
    calls: list[tuple[str, dict[str, str], str]] = []

    def fake_open(
        url: str, *, timeout: float = 15.0, headers: dict[str, str] | None = None, method: str = "GET"
    ) -> _Response:
        calls.append((url, dict(headers or {}), method))
        if url == latest_url:
            return _Response(
                b'<html><relative-time datetime="2026-12-28T00:00:00Z"></relative-time></html>',
                final_url=tag_url,
            )
        if url == EXE_URL and method == "HEAD":
            return _Response(b"", headers={"Content-Length": "2049"})
        if url == SHA_URL and method == "HEAD":
            return _Response(b"", headers={"Content-Length": "95"})
        raise AssertionError(f"chamada inesperada: {method} {url}")

    monkeypatch.setattr(updater, "_open_url", fake_open)
    info = updater.check_for_update("0.8.0", REPO)
    assert info["available"] is True
    assert info["latest_version"] == "9.9.9"
    assert info["tag"] == "v9.9.9"
    assert info["exe_url"] == EXE_URL and info["sha_url"] == SHA_URL
    assert info["asset_size"] == 2049
    assert info["published_at"] == "2026-12-28T00:00:00Z"
    assert info["html_url"] == tag_url
    assert calls[0] == (latest_url, {"Accept": "text/html,application/xhtml+xml"}, "GET")
    assert all("api.github.com" not in url for url, _, _ in calls)
    assert any(url == EXE_URL and method == "HEAD" for url, _, method in calls)
    assert updater.check_for_update("9.9.9", REPO)["available"] is False
    assert updater.check_for_update("10.0.0", REPO)["available"] is False


def test_fetch_release_web_falls_back_to_api_when_page_breaks(monkeypatch: pytest.MonkeyPatch) -> None:
    latest_url = f"https://github.com/{REPO}/releases/latest"
    api_url = f"https://api.github.com/repos/{REPO}/releases/latest"
    calls: list[tuple[str, str]] = []

    def fake_open(
        url: str, *, timeout: float = 15.0, headers: dict[str, str] | None = None, method: str = "GET"
    ) -> _Response:
        calls.append((url, method))
        if url == latest_url:
            # página redirecionou para /releases (sem /tag/...) -> falha na via pública
            return _Response(b"<html>layout changed</html>", final_url=f"https://github.com/{REPO}/releases")
        if url == api_url:
            return _Response(json.dumps(_payload()).encode())
        raise AssertionError((url, method))

    monkeypatch.setattr(updater, "_open_url", fake_open)
    info = updater.fetch_latest_release(REPO)
    assert info["latest_version"] == "9.9.9" and info["exe_url"] == EXE_URL
    assert [call[0] for call in calls] == [latest_url, api_url]  # API só como fallback


def test_fetch_release_rejects_bad_assets_and_surfaces_errors(monkeypatch: pytest.MonkeyPatch) -> None:
    latest_url = f"https://github.com/{REPO}/releases/latest"
    tag_url = f"https://github.com/{REPO}/releases/tag/v9.9.9"

    def web_success(
        url: str, *, timeout: float = 15.0, headers: dict[str, str] | None = None, method: str = "GET"
    ) -> _Response:
        if url == latest_url:
            return _Response(b"<html></html>", final_url=tag_url)
        if url in (EXE_URL, SHA_URL) and method == "HEAD":
            return _Response(b"", headers={"Content-Length": "10"})
        raise AssertionError((url, method))

    # API (fallback) com URL maliciosa -> rejeitada
    bad_assets = [
        {"name": updater.EXE_ASSET_NAME, "browser_download_url": "https://evil.example/x.exe", "size": 10},
        {"name": updater.SHA_ASSET_NAME, "browser_download_url": SHA_URL, "size": 10},
    ]

    def web_broken(
        url: str, *, timeout: float = 15.0, headers: dict[str, str] | None = None, method: str = "GET"
    ) -> _Response:
        if url == latest_url:
            raise urllib.error.URLError("offline")
        if url.startswith("https://api.github.com/"):
            return _Response(json.dumps(_payload(assets=bad_assets)).encode())
        raise AssertionError((url, method))

    monkeypatch.setattr(updater, "_open_url", web_broken)
    with pytest.raises(updater.UpdateError, match="fora do GitHub"):
        updater.fetch_latest_release(REPO)

    # fallback da API sem o .sha256 -> rejeitado
    missing_sha = [{"name": updater.EXE_ASSET_NAME, "browser_download_url": EXE_URL, "size": 10}]

    def web_broken_missing(
        url: str, *, timeout: float = 15.0, headers: dict[str, str] | None = None, method: str = "GET"
    ) -> _Response:
        if url == latest_url:
            raise urllib.error.URLError("offline")
        if url.startswith("https://api.github.com/"):
            return _Response(json.dumps(_payload(assets=missing_sha)).encode())
        raise AssertionError((url, method))

    monkeypatch.setattr(updater, "_open_url", web_broken_missing)
    with pytest.raises(updater.UpdateError, match="não contém"):
        updater.fetch_latest_release(REPO)

    # web ok, mas o HEAD do asset dá 404 (ex.: asset ausente) -> cai na API; API ok recupera
    def web_head_404(
        url: str, *, timeout: float = 15.0, headers: dict[str, str] | None = None, method: str = "GET"
    ) -> _Response:
        if url == latest_url:
            return _Response(b"<html></html>", final_url=tag_url)
        if url == EXE_URL and method == "HEAD":
            raise urllib.error.HTTPError(url, 404, "Not Found", None, None)
        if url.startswith("https://api.github.com/"):
            return _Response(json.dumps(_payload()).encode())
        raise AssertionError((url, method))

    monkeypatch.setattr(updater, "_open_url", web_head_404)
    assert updater.fetch_latest_release(REPO)["latest_version"] == "9.9.9"

    # página pública e API com 403 -> mensagem de limite do GitHub
    def fake_403(
        url: str, *, timeout: float = 15.0, headers: dict[str, str] | None = None, method: str = "GET"
    ) -> _Response:
        raise urllib.error.HTTPError(url, 403, "Forbidden", None, None)

    monkeypatch.setattr(updater, "_open_url", fake_403)
    with pytest.raises(updater.UpdateError, match="limite de consultas"):
        updater.fetch_latest_release(REPO)

    # tag inválida na página pública + API -> erro de tag
    def web_bad_tag(
        url: str, *, timeout: float = 15.0, headers: dict[str, str] | None = None, method: str = "GET"
    ) -> _Response:
        if url == latest_url:
            return _Response(b"", final_url=f"https://github.com/{REPO}/releases/tag/nao-e-versao")
        if url.startswith("https://api.github.com/"):
            return _Response(json.dumps(_payload(tag_name="nao-e-versao")).encode())
        raise AssertionError((url, method))

    monkeypatch.setattr(updater, "_open_url", web_bad_tag)
    with pytest.raises(updater.UpdateError, match="tag de release inválida"):
        updater.fetch_latest_release(REPO)

    monkeypatch.setattr(updater, "_open_url", web_success)
    with pytest.raises(updater.UpdateError, match="repositório inválido"):
        updater.fetch_latest_release("repo-sem-dono")


def test_download_update_verifies_sha256_and_cleans_partial_files(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    exe_bytes = b"MZ" + b"\x01\x02" * 1024
    sha_text = f"{hashlib.sha256(exe_bytes).hexdigest()}  {updater.EXE_ASSET_NAME}\n"

    def fake_open(url: str, *, timeout: float = 15.0, headers: dict[str, str] | None = None) -> _Response:
        if url == SHA_URL:
            return _Response(sha_text.encode())
        if url == EXE_URL:
            return _Response(exe_bytes)
        raise AssertionError(url)

    monkeypatch.setattr(updater, "_open_url", fake_open)
    info = _info(exe_bytes)
    progress: list[float] = []
    out = updater.download_update(info, tmp_path / "updates", progress=progress.append)
    assert out.exists() and out.name == "ScorpioNPriceFilterLoot-9.9.9.exe"
    assert out.read_bytes() == exe_bytes
    assert progress and progress[-1] == pytest.approx(1.0)
    assert list((tmp_path / "updates").glob("*.part")) == []

    # SHA-256 divergente -> aborta e remove o .part
    bad_dir = tmp_path / "bad"
    bad_sha = f"{'0' * 64}  {updater.EXE_ASSET_NAME}\n"

    def fake_open_bad_sha(url: str, *, timeout: float = 15.0, headers: dict[str, str] | None = None) -> _Response:
        return _Response(bad_sha.encode() if url == SHA_URL else exe_bytes)

    monkeypatch.setattr(updater, "_open_url", fake_open_bad_sha)
    with pytest.raises(updater.UpdateError, match="SHA-256"):
        updater.download_update(_info(exe_bytes), bad_dir)
    assert list(bad_dir.glob("*")) == []

    # arquivo sem assinatura MZ -> aborta
    bad_exe = b"NOT-MZ" + b"x" * 128
    sha_bad = f"{hashlib.sha256(bad_exe).hexdigest()}  {updater.EXE_ASSET_NAME}\n"
    monkeypatch.setattr(
        updater,
        "_open_url",
        lambda url, *, timeout=15.0, headers=None: _Response(sha_bad.encode() if url == SHA_URL else bad_exe),
    )
    with pytest.raises(updater.UpdateError, match="executável Windows"):
        updater.download_update(_info(bad_exe), tmp_path / "bad2")


def test_update_script_escapes_paths_and_launches_hidden(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    target = Path(r"C:\Users\O'Brien\ScorpioNPriceFilterLoot.exe")
    new = tmp_path / "ScorpioNPriceFilterLoot-9.9.9.exe"
    script_text = updater.build_update_script(target, new, 4242, args=["--headless", "it's"], parent_pid=4241)
    assert "$pidsToWait = @(4242, 4241)" in script_text
    assert "$env:PYINSTALLER_RESET_ENVIRONMENT = '1'" in script_text
    assert "Remove-Item -Path \"Env:$name\"" in script_text
    assert "'C:\\Users\\O''Brien\\ScorpioNPriceFilterLoot.exe'" in script_text
    assert '$old = "$target.old"' in script_text
    assert "Move-Item -LiteralPath $target -Destination $old -Force" in script_text
    assert "Move-Item -LiteralPath $new -Destination $target -Force" in script_text
    assert "$arguments = @('--headless', 'it''s')" in script_text
    assert "Start-Process -FilePath $target" in script_text
    # sem parent_pid, aguarda apenas o pid principal (e não duplica pid)
    assert "$pidsToWait = @(4242)" in updater.build_update_script(target, new, 4242)
    assert "$pidsToWait = @(4242)" in updater.build_update_script(target, new, 4242, parent_pid=4242)

    script = updater.write_update_script(tmp_path, target, new, 4242)
    assert script.exists() and script.name.startswith("apply_update_4242_")
    raw_script = script.read_bytes()
    assert raw_script.startswith(b"\xef\xbb\xbf")
    assert raw_script.decode("utf-8-sig") == updater.build_update_script(target, new, 4242)

    captured: dict[str, object] = {}

    def fake_popen(args: list[str], **kwargs: object) -> object:
        captured["args"] = args
        captured["kwargs"] = kwargs
        return object()

    monkeypatch.setattr(updater.subprocess, "Popen", fake_popen)
    updater.launch_updater(script)
    args = captured["args"]
    assert isinstance(args, list)
    assert args[0] == "powershell.exe" and "-File" in args and str(script) in args
    assert "-ExecutionPolicy" in args and "Bypass" in args
    kwargs = captured["kwargs"]
    assert isinstance(kwargs, dict) and kwargs.get("creationflags")
    assert kwargs.get("stdin") == updater.subprocess.DEVNULL
    env = kwargs.get("env")
    assert isinstance(env, dict)
    assert env.get("PYINSTALLER_RESET_ENVIRONMENT") == "1"
    assert not any(k.upper().startswith(("_PYI_", "_MEIPASS")) for k in env)
    with pytest.raises(updater.UpdateError, match="não encontrado"):
        updater.launch_updater(tmp_path / "missing.ps1")


def test_update_launch_env_strips_pyinstaller_vars_and_forces_reset() -> None:
    source = {
        "PATH": r"C:\Windows",
        "_PYI_ARCHIVE_FILE": r"C:\app\ScorpioNPriceFilterLoot.exe",
        "_PYI_APPLICATION_HOME_DIR": r"C:\Temp\_MEI123",
        "_PYI_PARENT_PROCESS_LEVEL": "1",
        "_PYI_SPLASH_IPC": "0",
        "_MEIPASS": r"C:\Temp\_MEI123",
        "_MEIPASS2": r"C:\Temp\_MEI123",
    }
    cleaned = updater.update_launch_env(source)
    assert cleaned["PATH"] == r"C:\Windows"
    assert cleaned["PYINSTALLER_RESET_ENVIRONMENT"] == "1"
    assert not any(k.upper().startswith(("_PYI_", "_MEIPASS")) for k in cleaned)
    assert source["_PYI_ARCHIVE_FILE"].endswith("ScorpioNPriceFilterLoot.exe")  # não muta o dict original


def test_whats_new_data_and_app_state(tmp_path: Path) -> None:
    for lang in ("pt-BR", "en", "es"):
        data = updater.load_whats_new(__version__, lang)
        assert data is not None
        assert data["version"] == __version__
        assert data["highlights"] and all(isinstance(item, str) and item for item in data["highlights"])
        assert data["url"].endswith(f"/releases/tag/v{__version__}")
    assert updater.load_whats_new("0.0.1", "pt-BR") is None
    assert updater.load_whats_new(__version__, "fr") is not None  # fallback EN

    app = _make_app(tmp_path)
    try:
        state = app.get_state()
        assert state["whats_new"] is not None
        assert state["whats_new"]["version"] == __version__
        assert state["update"]["current"] == __version__
        assert state["update"]["install_supported"] is False
        app.ack_whats_new()
        assert app.get_state()["whats_new"] is None
    finally:
        app.shutdown()

    reopened = _make_app(tmp_path)
    try:
        assert reopened.get_state()["whats_new"] is None
    finally:
        reopened.shutdown()


def test_app_update_refresh_cache_dismiss_notify_and_install_guard(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    app = _make_app(tmp_path)
    calls: list[int] = []

    def fake_check(current: str, repo: str, *, timeout: float = 15.0) -> dict[str, object]:
        calls.append(1)
        return {
            "repo": repo,
            "latest_version": "9.9.9",
            "tag": "v9.9.9",
            "html_url": f"https://github.com/{repo}/releases/tag/v9.9.9",
            "published_at": "2026-12-28T00:00:00Z",
            "exe_url": EXE_URL,
            "sha_url": SHA_URL,
            "asset_size": 100,
            "checked_at": datetime.now(UTC).isoformat(timespec="seconds"),
        }

    monkeypatch.setattr(updater, "check_for_update", fake_check)
    try:
        info = app.refresh_update_info(force=True)
        assert info["latest_version"] == "9.9.9"
        assert len(calls) == 1
        # cache dentro do intervalo (6h) nao consulta de novo
        app.refresh_update_info(force=False)
        assert len(calls) == 1
        state = app.get_state()
        assert state["update"]["available"] is True
        assert state["update"]["latest"] == "9.9.9"
        assert state["update"]["status"] == "available"
        assert state["update"]["dismissed"] is False

        notifications: list[tuple[str, str]] = []
        app._tray_notify = lambda title, message: notifications.append((title, message))
        app._notify_update_once(info)
        app._notify_update_once(info)
        assert len(notifications) == 1
        assert "9.9.9" in notifications[0][1]

        app.dismiss_update()
        state = app.get_state()
        assert state["update"]["dismissed"] is True
        # dismiss persiste entre aberturas (e nao notifica de novo)
        on_disk = app.get_state_value("update_dismissed_version")
        assert on_disk == "9.9.9"

        # no modo dev (nao congelado) instalar automatico nao e permitido
        with pytest.raises(updater.UpdateError):
            app.start_update_install()
        # desligar a configuracao desabilita verificacao manual
        app.cfg = app.cfg.model_copy(update={"update": app.cfg.update.model_copy(update={"enabled": False})})
        with pytest.raises(updater.UpdateError, match="desabilitadas"):
            app.refresh_update_info(force=True)
    finally:
        app.shutdown()


def test_http_whats_new_ack_and_update_routes(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    app = _make_app(tmp_path)
    server = serve_http(app, 0)
    port = int(server.server_address[1])

    def request(method: str, path: str, body: bytes | None = None) -> tuple[int, dict[str, object]]:
        conn = http.client.HTTPConnection("127.0.0.1", port, timeout=5)
        try:
            headers = {"Content-Type": "application/json"} if body is not None else {}
            conn.request(method, path, body=body, headers=headers)
            response = conn.getresponse()
            data = response.read()
            return response.status, json.loads(data)
        finally:
            conn.close()

    def fake_check(current: str, repo: str, *, timeout: float = 15.0) -> dict[str, object]:
        return {
            "repo": repo,
            "latest_version": "9.9.9",
            "tag": "v9.9.9",
            "html_url": "https://github.com/owner/repo/releases/tag/v9.9.9",
            "published_at": "2026-12-28T00:00:00Z",
            "exe_url": EXE_URL,
            "sha_url": SHA_URL,
            "asset_size": 100,
            "checked_at": datetime.now(UTC).isoformat(timespec="seconds"),
        }

    monkeypatch.setattr(updater, "check_for_update", fake_check)
    try:
        status, state = request("GET", "/api/state")
        assert status == 200 and state["whats_new"] is not None
        status, state = request("POST", "/api/whats-new/ack", b"{}")
        assert status == 200 and state["whats_new"] is None

        status, state = request("POST", "/api/update/check", b"{}")
        assert status == 200
        deadline = time.time() + 5
        while time.time() < deadline:
            _, state = request("GET", "/api/state")
            if state["update"]["status"] != "checking":
                break
            time.sleep(0.05)
        assert state["update"]["available"] is True
        assert state["update"]["latest"] == "9.9.9"

        status, state = request("POST", "/api/update/dismiss", b"{}")
        assert status == 200 and state["update"]["dismissed"] is True

        # instalar em modo dev retorna 400 com mensagem clara
        status, body = request("POST", "/api/update/install", b"{}")
        assert status == 400 and "executável" in str(body.get("error", "")).lower()
    finally:
        server.shutdown()
        server.server_close()
        app.shutdown()


def test_config_has_update_section() -> None:
    cfg = load_config("config.yaml")
    assert cfg.update.enabled is True
    assert cfg.update.auto_check is True
    assert cfg.update.repo == "thiagohille/poe2-scorpion-price-filter-loot"
    assert cfg.update.check_interval_hours == 6
    assert appmod.__version__ == __version__


def test_ui_has_update_controls_and_whats_new_modal() -> None:
    static = Path("src/poe2loot/web/static")
    html = (static / "index.html").read_text(encoding="utf-8")
    js = (static / "app.js").read_text(encoding="utf-8")
    i18n = (static / "i18n.js").read_text(encoding="utf-8")
    for element_id in (
        'id="btnUpdate"',
        'id="updateBanner"',
        'id="btnUpdateNow"',
        'id="updateModal"',
        'id="btnUpdateCheck"',
        'id="btnUpdateInstall"',
        'id="whatsNewModal"',
        'id="whatsNewList"',
        'id="btnWhatsNewOk"',
    ):
        assert element_id in html, element_id
    for symbol in (
        "function renderUpdate()",
        "function renderWhatsNew()",
        "function closeWhatsNewAndAck()",
        "async function checkForUpdate()",
        "async function installUpdate()",
    ):
        assert symbol in js, symbol
    for key in ("updateButton:", "updateBannerText:", "whatsNewTitle:", "whatsNewOk:"):
        assert i18n.count(key) == 3, key
