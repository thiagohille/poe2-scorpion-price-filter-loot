"""Atualização automática via GitHub Releases e notas "What's new" por versão.

Fluxo principal (executável PyInstaller onefile no Windows):
1. consulta a última release pela página pública
   (`GET https://github.com/{repo}/releases/latest`, que redireciona para
   `/releases/tag/<tag>`) e confirma os assets com `HEAD` nas URLs de download —
   sem usar a API do GitHub, que sem token é limitada a 60 consultas/hora por IP
   (a API fica apenas como fallback se a página pública falhar de forma inesperada);
2. compara a versão;
3. baixa o asset `ScorpioNPriceFilterLoot.exe` + `.exe.sha256`, confere o SHA-256;
4. gera um script PowerShell que aguarda o processo atual encerrar, troca o `.exe`
   (com backup `.old` para rollback) e inicia a nova versão.

As notas de versão ficam em `data/whats_new.json` (embutido no executável).
"""

from __future__ import annotations

import hashlib
import json
import os
import re
import subprocess
import sys
import urllib.error
import urllib.request
from collections.abc import Callable, Mapping, Sequence
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Any
from urllib.parse import quote, unquote, urlparse

DEFAULT_REPO = "thiagohille/poe2-scorpion-price-filter-loot"
EXE_ASSET_NAME = "ScorpioNPriceFilterLoot.exe"
SHA_ASSET_NAME = "ScorpioNPriceFilterLoot.exe.sha256"
WHATS_NEW_FILENAME = "whats_new.json"
MAX_EXE_BYTES = 300 * 1024 * 1024
USER_AGENT_FALLBACK = "0.0"


class UpdateError(RuntimeError):
    """Falha de verificação, download ou aplicação de atualização."""


def _app_version() -> str:
    try:
        from poe2loot import __version__

        return str(__version__)
    except Exception:  # noqa: BLE001
        return USER_AGENT_FALLBACK


def _resource_data_dir() -> Path:
    frozen_dir = getattr(sys, "_MEIPASS", None)
    if frozen_dir:
        return Path(frozen_dir) / "poe2loot" / "data"
    return Path(__file__).resolve().parent / "data"


def _now_iso() -> str:
    return datetime.now(UTC).isoformat(timespec="seconds")


def parse_version(value: object) -> tuple[int, ...]:
    """Extrai a parte numérica de uma versão/tag (`v0.8.0` -> `(0, 8, 0)`)."""
    text = str(value or "").strip()
    if text.lower().startswith("v"):
        text = text[1:]
    match = re.match(r"(\d+(?:\.\d+)*)", text)
    if not match:
        raise ValueError(f"versão inválida: {value!r}")
    return tuple(int(part) for part in match.group(1).split("."))


def is_newer_version(candidate: object, current: object) -> bool:
    """True se `candidate` for semanticamente mais nova que `current`."""
    try:
        left = parse_version(candidate)
        right = parse_version(current)
    except ValueError:
        return False
    width = max(len(left), len(right))
    return left + (0,) * (width - len(left)) > right + (0,) * (width - len(right))


def cache_is_fresh(info: Mapping[str, Any] | None, interval_hours: float, *, now: datetime | None = None) -> bool:
    """True se a última consulta (`checked_at`) estiver dentro do intervalo configurado."""
    if not info or not info.get("checked_at"):
        return False
    try:
        checked = datetime.fromisoformat(str(info["checked_at"]).replace("Z", "+00:00"))
    except ValueError:
        return False
    if checked.tzinfo is None:
        checked = checked.replace(tzinfo=UTC)
    reference = now or datetime.now(UTC)
    if checked > reference + timedelta(minutes=5):
        return False
    return (reference - checked).total_seconds() < max(0.0, float(interval_hours)) * 3600.0


def _open_url(
    url: str,
    *,
    timeout: float = 15.0,
    headers: Mapping[str, str] | None = None,
    method: str = "GET",
) -> Any:
    """Abertura HTTP isolada para permitir mock em testes."""
    request_headers = {
        "User-Agent": f"PoE2-Scorpion-PriceFilterLoot/{_app_version()} (auto-updater)",
        "Accept": "application/vnd.github+json",
    }
    if headers:
        request_headers.update(headers)
    request = urllib.request.Request(url, headers=request_headers, method=method)
    return urllib.request.urlopen(request, timeout=timeout)  # noqa: S310 - URLs https validadas


def _validate_repo(repo: str) -> str:
    clean = str(repo or "").strip().strip("/")
    if not re.fullmatch(r"[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+", clean):
        raise UpdateError(f"repositório inválido na configuração: {repo!r}")
    return clean


def _validate_asset_url(url: str, repo: str) -> str:
    parsed = urlparse(str(url or "").strip())
    if parsed.scheme != "https" or parsed.netloc.lower() != "github.com":
        raise UpdateError("URL de download fora do GitHub (https): atualização abortada")
    expected_prefix = f"/{repo}/releases/download/"
    if not parsed.path.startswith(expected_prefix):
        raise UpdateError("URL de download não pertence às releases deste repositório")
    return parsed.geturl()


def _http_error_to_update_error(exc: urllib.error.HTTPError, *, missing_message: str) -> UpdateError:
    if exc.code == 404:
        return UpdateError(missing_message)
    if exc.code in (403, 429):
        return UpdateError("limite de consultas do GitHub atingido; tente novamente mais tarde")
    return UpdateError(f"GitHub respondeu HTTP {exc.code}")


def _fetch_latest_release_web(repo: str, *, timeout: float = 15.0) -> dict[str, Any]:
    """Consulta a última release pela página pública do GitHub (sem a API limitada).

    1. `GET https://github.com/{repo}/releases/latest` redireciona para a tag mais recente;
    2. confirma os assets com `HEAD` nas URLs de download e lê o tamanho exato do .exe
       pelo `Content-Length` — nenhuma chamada a `api.github.com` é feita.
    """
    html_headers = {"Accept": "text/html,application/xhtml+xml"}
    latest_url = f"https://github.com/{repo}/releases/latest"
    try:
        with _open_url(latest_url, timeout=timeout, headers=html_headers) as response:
            final_url = str(getattr(response, "geturl", lambda: "")() or "")
            page = response.read(2_000_000)
    except urllib.error.HTTPError as exc:
        raise _http_error_to_update_error(exc, missing_message="nenhuma release pública encontrada no GitHub") from exc
    except UpdateError:
        raise
    except Exception as exc:  # noqa: BLE001
        raise UpdateError(f"falha ao consultar o GitHub: {exc}") from exc

    parsed = urlparse(final_url)
    prefix = f"/{repo}/releases/tag/"
    if parsed.scheme != "https" or parsed.netloc.lower() != "github.com":
        raise UpdateError("resposta inesperada do GitHub ao consultar a última release")
    if not parsed.path.lower().startswith(prefix.lower()):
        raise UpdateError("nenhuma release pública encontrada no GitHub")
    tag = unquote(parsed.path[len(prefix) :]).strip("/")
    if not tag or "/" in tag:
        raise UpdateError("não foi possível identificar a última release no GitHub")
    latest = tag[1:] if tag.lower().startswith("v") else tag
    try:
        parse_version(latest)
    except ValueError as exc:
        raise UpdateError(f"tag de release inválida: {tag!r}") from exc

    quoted_tag = quote(tag, safe="")
    exe_url = _validate_asset_url(f"https://github.com/{repo}/releases/download/{quoted_tag}/{EXE_ASSET_NAME}", repo)
    sha_url = _validate_asset_url(
        f"https://github.com/{repo}/releases/download/{quoted_tag}/{SHA_ASSET_NAME}", repo
    )
    asset_size = 0
    try:
        with _open_url(
            exe_url, timeout=timeout, headers={"Accept": "application/octet-stream"}, method="HEAD"
        ) as response:
            headers = getattr(response, "headers", None)
            length = headers.get("Content-Length") if headers is not None else None
            if length is not None:
                try:
                    asset_size = int(length)
                except (TypeError, ValueError):
                    asset_size = 0
        with _open_url(
            sha_url, timeout=timeout, headers={"Accept": "application/octet-stream"}, method="HEAD"
        ):
            pass
    except urllib.error.HTTPError as exc:
        raise _http_error_to_update_error(
            exc, missing_message="a release não contém o executável e o arquivo .sha256"
        ) from exc
    except UpdateError:
        raise
    except Exception as exc:  # noqa: BLE001
        raise UpdateError(f"falha ao consultar o GitHub: {exc}") from exc
    if asset_size > MAX_EXE_BYTES:
        raise UpdateError("executável da release maior que o limite permitido")

    published_at = ""
    text = page.decode("utf-8", "replace") if isinstance(page, (bytes, bytearray)) else str(page)
    match = re.search(r'datetime="([^"]+)"', text)
    if match:
        published_at = match.group(1)
    return {
        "repo": repo,
        "latest_version": latest,
        "tag": tag,
        "name": tag,
        "html_url": f"https://github.com/{repo}/releases/tag/{quoted_tag}",
        "published_at": published_at,
        "exe_url": exe_url,
        "sha_url": sha_url,
        "asset_size": asset_size,
        "checked_at": _now_iso(),
    }


def _fetch_latest_release_api(repo: str, *, timeout: float = 15.0) -> dict[str, Any]:
    """Fallback via API do GitHub (`/releases/latest`); sujeito ao limite de 60 req/h sem token."""
    api_url = f"https://api.github.com/repos/{repo}/releases/latest"
    try:
        with _open_url(
            api_url,
            timeout=timeout,
            headers={"Accept": "application/vnd.github+json", "X-GitHub-Api-Version": "2022-11-28"},
        ) as response:
            raw = response.read(2_000_000)
    except urllib.error.HTTPError as exc:
        raise _http_error_to_update_error(exc, missing_message="nenhuma release pública encontrada no GitHub") from exc
    except UpdateError:
        raise
    except Exception as exc:  # noqa: BLE001
        raise UpdateError(f"falha ao consultar o GitHub: {exc}") from exc
    try:
        payload = json.loads(raw.decode("utf-8"))
    except Exception as exc:  # noqa: BLE001
        raise UpdateError("resposta inválida do GitHub") from exc
    if not isinstance(payload, dict):
        raise UpdateError("resposta inválida do GitHub")
    if payload.get("draft") or payload.get("prerelease"):
        raise UpdateError("a última release é rascunho/pré-release; atualização ignorada")
    tag = str(payload.get("tag_name") or "").strip()
    latest = tag[1:] if tag.lower().startswith("v") else tag
    try:
        parse_version(latest)
    except ValueError as exc:
        raise UpdateError(f"tag de release inválida: {tag!r}") from exc
    raw_assets = payload.get("assets")
    assets: list[Any] = raw_assets if isinstance(raw_assets, list) else []
    by_name = {str(asset.get("name")): asset for asset in assets if isinstance(asset, Mapping)}
    exe_asset = by_name.get(EXE_ASSET_NAME)
    sha_asset = by_name.get(SHA_ASSET_NAME)
    if not exe_asset or not sha_asset:
        raise UpdateError("a release não contém o executável e o arquivo .sha256")
    exe_url = _validate_asset_url(str(exe_asset.get("browser_download_url") or ""), repo)
    sha_url = _validate_asset_url(str(sha_asset.get("browser_download_url") or ""), repo)
    try:
        asset_size = int(exe_asset.get("size") or 0)
    except (TypeError, ValueError):
        asset_size = 0
    if asset_size > MAX_EXE_BYTES:
        raise UpdateError("executável da release maior que o limite permitido")
    html_url = str(payload.get("html_url") or f"https://github.com/{repo}/releases/tag/{tag}")
    return {
        "repo": repo,
        "latest_version": latest,
        "tag": tag,
        "name": str(payload.get("name") or tag),
        "html_url": html_url,
        "published_at": str(payload.get("published_at") or ""),
        "exe_url": exe_url,
        "sha_url": sha_url,
        "asset_size": asset_size,
        "checked_at": _now_iso(),
    }


def fetch_latest_release(repo: str = DEFAULT_REPO, *, timeout: float = 15.0) -> dict[str, Any]:
    """Consulta a última release pública do GitHub e devolve metadados do .exe + .sha256.

    Usa primeiro a página pública (`github.com/{repo}/releases/latest` + HEAD nos assets),
    que não consome o limite de 60 consultas/hora da API do GitHub. Só recorre à API
    como fallback se a página pública falhar por motivo inesperado.
    """
    repo = _validate_repo(repo)
    try:
        return _fetch_latest_release_web(repo, timeout=timeout)
    except UpdateError as exc:
        web_error = exc
    try:
        return _fetch_latest_release_api(repo, timeout=timeout)
    except UpdateError as exc:
        # Se a API falhou pelo limite mas a página pública falhou por outro motivo,
        # mostra o erro da página pública (mais informativo que "limite atingido").
        if "limite de consultas" in str(exc) and "limite de consultas" not in str(web_error):
            raise web_error from exc
        raise


def check_for_update(current_version: str, repo: str = DEFAULT_REPO, *, timeout: float = 15.0) -> dict[str, Any]:
    """Consulta o GitHub e devolve os metadados + `available` para a versão atual."""
    info = fetch_latest_release(repo, timeout=timeout)
    info["available"] = is_newer_version(info.get("latest_version"), current_version)
    return info


def parse_sha256_file(text: str) -> str:
    """Extrai o digest SHA-256 de um arquivo no formato `<hash>  <arquivo>`."""
    match = re.search(r"\b([0-9a-fA-F]{64})\b", str(text or ""))
    if not match:
        raise UpdateError("arquivo .sha256 inválido na release")
    return match.group(1).lower()


def _download_bytes(url: str, *, timeout: float, limit: int) -> bytes:
    with _open_url(url, timeout=timeout) as response:
        data = response.read(limit + 1)
    if len(data) > limit:
        raise UpdateError("resposta excedeu o tamanho máximo permitido")
    return bytes(data)


def download_update(
    info: Mapping[str, Any],
    dest_dir: Path,
    *,
    progress: Callable[[float], None] | None = None,
    timeout: float = 60.0,
) -> Path:
    """Baixa o .exe + .sha256 da release, valida SHA-256 e retorna o caminho do arquivo baixado."""
    repo = _validate_repo(str(info.get("repo") or DEFAULT_REPO))
    exe_url = _validate_asset_url(str(info.get("exe_url") or ""), repo)
    sha_url = _validate_asset_url(str(info.get("sha_url") or ""), repo)
    latest = str(info.get("latest_version") or "").strip()
    try:
        parse_version(latest)
    except ValueError as exc:
        raise UpdateError("versão da atualização inválida") from exc
    expected_size = int(info.get("asset_size") or 0)
    if expected_size > MAX_EXE_BYTES:
        raise UpdateError("executável da release maior que o limite permitido")
    try:
        sha_text = _download_bytes(sha_url, timeout=timeout, limit=4096).decode("utf-8", errors="replace")
    except UpdateError:
        raise
    except Exception as exc:  # noqa: BLE001
        raise UpdateError(f"falha ao baixar o .sha256: {exc}") from exc
    expected_hash = parse_sha256_file(sha_text)

    dest_dir.mkdir(parents=True, exist_ok=True)
    safe_version = re.sub(r"[^A-Za-z0-9._-]+", "_", latest) or "update"
    final_path = dest_dir / f"ScorpioNPriceFilterLoot-{safe_version}.exe"
    part_path = dest_dir / f"ScorpioNPriceFilterLoot-{safe_version}.exe.part"
    digest = hashlib.sha256()
    total = 0
    first_chunk = b""
    try:
        with _open_url(exe_url, timeout=timeout) as response, part_path.open("wb") as handle:
            while True:
                chunk = response.read(64 * 1024)
                if not chunk:
                    break
                if not first_chunk:
                    first_chunk = bytes(chunk[:2])
                total += len(chunk)
                if total > MAX_EXE_BYTES:
                    raise UpdateError("download excedeu o limite de tamanho")
                handle.write(chunk)
                digest.update(chunk)
                if progress is not None:
                    fraction = (total / expected_size) if expected_size > 0 else 0.0
                    progress(max(0.0, min(1.0, fraction)))
        if total <= 0:
            raise UpdateError("arquivo de atualização vazio")
        if first_chunk != b"MZ":
            raise UpdateError("o arquivo baixado não é um executável Windows válido")
        actual_hash = digest.hexdigest().lower()
        if actual_hash != expected_hash:
            raise UpdateError("SHA-256 do executável não confere com o da release; atualização abortada")
        if expected_size > 0 and total != expected_size:
            raise UpdateError("tamanho do executável baixado difere do informado pela release")
        if progress is not None:
            progress(1.0)
        part_path.replace(final_path)
        return final_path
    except UpdateError:
        raise
    except Exception as exc:  # noqa: BLE001
        raise UpdateError(f"falha ao baixar a atualização: {exc}") from exc
    finally:
        if part_path.exists():
            try:
                part_path.unlink()
            except OSError:
                pass


def _ps_quote(value: str) -> str:
    return "'" + str(value).replace("'", "''") + "'"


def update_launch_env(env: Mapping[str, str] | None = None) -> dict[str, str]:
    """Ambiente para o atualizador/novo executável sem variáveis internas do PyInstaller.

    Em onefile, o processo filho herda `_PYI_APPLICATION_HOME_DIR`, `_PYI_ARCHIVE_FILE` etc.
    Se o script de update iniciar o novo exe com essas variáveis, o bootloader acha que é o
    filho do processo ANTIGO (mesmo caminho do archive) e tenta usar o `_MEI...` antigo, que
    já foi apagado -> "Failed to load Python DLL ...python313.dll". Limpar o ambiente e
    definir PYINSTALLER_RESET_ENVIRONMENT=1 (opção oficial do bootloader) força extração nova.
    """
    source = dict(os.environ if env is None else env)
    cleaned = {
        key: value
        for key, value in source.items()
        if not key.upper().startswith(("_PYI_", "_MEIPASS"))
    }
    cleaned["PYINSTALLER_RESET_ENVIRONMENT"] = "1"
    return cleaned


def build_update_script(
    target_exe: Path,
    new_exe: Path,
    pid: int,
    args: Sequence[str] = (),
    *,
    parent_pid: int | None = None,
) -> str:
    """Gera o script PowerShell que troca o .exe depois que os processos antigos encerrarem."""
    target = _ps_quote(str(target_exe))
    new = _ps_quote(str(new_exe))
    wait_ms = 400
    pids = [int(pid)]
    if parent_pid is not None and int(parent_pid) > 0 and int(parent_pid) not in pids:
        pids.append(int(parent_pid))
    wait_ids = ", ".join(str(value) for value in pids)
    lines = [
        "$ErrorActionPreference = 'Stop'",
        "foreach ($name in @('_PYI_ARCHIVE_FILE','_PYI_ARCHIVE_FILX','_PYI_APPLICATION_HOME_DIR',"
        "'_PYI_PARENT_PROCESS_LEVEL','_PYI_SPLASH_IPC','_MEIPASS','_MEIPASS2')) {",
        "  Remove-Item -Path \"Env:$name\" -ErrorAction SilentlyContinue",
        "}",
        "$env:PYINSTALLER_RESET_ENVIRONMENT = '1'",
        f"$pidsToWait = @({wait_ids})",
        f"$target = {target}",
        f"$new = {new}",
        "$old = \"$target.old\"",
        "while (Get-Process -Id $pidsToWait -ErrorAction SilentlyContinue) {",
        f"  Start-Sleep -Milliseconds {wait_ms}",
        "}",
        "Start-Sleep -Milliseconds 700",
        "try {",
        "  if (Test-Path -LiteralPath $old) { Remove-Item -LiteralPath $old -Force -ErrorAction SilentlyContinue }",
        "  Move-Item -LiteralPath $target -Destination $old -Force",
        "  Move-Item -LiteralPath $new -Destination $target -Force",
        "} catch {",
        "  if (-not (Test-Path -LiteralPath $target) -and (Test-Path -LiteralPath $old)) {",
        "    Move-Item -LiteralPath $old -Destination $target -Force -ErrorAction SilentlyContinue",
        "  }",
        "  exit 1",
        "}",
        "try {",
        "  $dir = Split-Path -Parent $target",
    ]
    if args:
        arg_values = ", ".join(_ps_quote(arg) for arg in args)
        lines.extend(
            [
                f"  $arguments = @({arg_values})",
                "  Start-Process -FilePath $target -WorkingDirectory $dir -ArgumentList $arguments",
            ]
        )
    else:
        lines.append("  Start-Process -FilePath $target -WorkingDirectory $dir")
    lines.extend(
        [
            "} catch {",
            "  exit 1",
            "}",
            "Start-Sleep -Milliseconds 1000",
            "Remove-Item -LiteralPath $old -Force -ErrorAction SilentlyContinue",
            "Remove-Item -LiteralPath $PSCommandPath -Force -ErrorAction SilentlyContinue",
            "",
        ]
    )
    return "\r\n".join(lines)


def write_update_script(
    directory: Path,
    target_exe: Path,
    new_exe: Path,
    pid: int,
    args: Sequence[str] = (),
    *,
    parent_pid: int | None = None,
) -> Path:
    """Grava o script PowerShell de atualização (UTF-8 com BOM) e retorna seu caminho."""
    directory.mkdir(parents=True, exist_ok=True)
    script = directory / f"apply_update_{int(pid)}_{datetime.now(UTC).strftime('%Y%m%d%H%M%S')}.ps1"
    content = build_update_script(target_exe, new_exe, pid, args, parent_pid=parent_pid)
    script.write_text(content, encoding="utf-8-sig", newline="")
    return script


def launch_updater(script_path: Path) -> None:
    """Dispara o script PowerShell em background (sem janela) para aplicar a troca do .exe."""
    if sys.platform != "win32":
        raise UpdateError("atualização automática disponível apenas no Windows")
    if not script_path.exists():
        raise UpdateError("script de atualização não encontrado")
    flags = getattr(subprocess, "CREATE_NO_WINDOW", 0) | getattr(subprocess, "CREATE_NEW_PROCESS_GROUP", 0)
    try:
        subprocess.Popen(
            [
                "powershell.exe",
                "-NoProfile",
                "-ExecutionPolicy",
                "Bypass",
                "-WindowStyle",
                "Hidden",
                "-File",
                str(script_path),
            ],
            stdin=subprocess.DEVNULL,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            env=update_launch_env(),
            creationflags=flags,
            close_fds=True,
        )
    except Exception as exc:  # noqa: BLE001
        raise UpdateError(f"não foi possível iniciar o atualizador: {exc}") from exc


def release_url(version: str, repo: str = DEFAULT_REPO) -> str:
    repo = _validate_repo(repo)
    tag = version if str(version).lower().startswith("v") else f"v{version}"
    return f"https://github.com/{repo}/releases/tag/{tag}"


def load_whats_new(
    version: str,
    language: str,
    *,
    repo: str = DEFAULT_REPO,
    data_dir: Path | None = None,
) -> dict[str, Any] | None:
    """Carrega as notas 'What's new' da versão no idioma pedido (fallback EN/primeiro disponível)."""
    path = (data_dir or _resource_data_dir()) / WHATS_NEW_FILENAME
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except Exception:  # noqa: BLE001
        return None
    if not isinstance(data, dict):
        return None
    entry = data.get(str(version))
    if not isinstance(entry, dict):
        return None
    highlights = entry.get("highlights")
    if not isinstance(highlights, dict):
        return None
    lang = str(language or "en")
    items = highlights.get(lang)
    if not isinstance(items, list) or not items:
        items = highlights.get("en")
    if not isinstance(items, list) or not items:
        for value in highlights.values():
            if isinstance(value, list) and value:
                items = value
                break
    if not isinstance(items, list):
        return None
    texts = [str(item).strip() for item in items if str(item).strip()]
    if not texts:
        return None
    return {
        "version": str(version),
        "date": str(entry.get("date") or ""),
        "highlights": texts,
        "url": release_url(str(version), repo),
    }


def ensure_update_dir(base_dir: Path) -> Path:
    """Diretório de downloads de atualização (limpa arquivos temporários antigos)."""
    directory = base_dir / "data" / "updates"
    directory.mkdir(parents=True, exist_ok=True)
    try:
        for stale in list(directory.glob("*.part")) + list(directory.glob("*.ps1")):
            if stale.is_file() and (datetime.now().timestamp() - stale.stat().st_mtime) > 24 * 3600:
                stale.unlink(missing_ok=True)
    except OSError:
        pass
    return directory
