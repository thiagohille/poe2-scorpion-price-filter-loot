"""Smoke test seguro do executável (isolado, silencioso e sem observar o clipboard).

Copia o .exe para uma pasta temporária, cria um banco novo (ou copia um banco via backup
SQLite consistente com `--db`), inicia com `--headless --no-browser` (modo de teste: sem
janela/bandeja, sem clipboard, sem sons e sem processamento automático de pendências),
consulta `/api/state` e encerra a árvore de processos.

Uso:
    .\\.venv\\Scripts\\python.exe scripts\\smoke_test.py
    .\\.venv\\Scripts\\python.exe scripts\\smoke_test.py --db dist\\data\\poe2loot.db --expect-version 0.8.8
"""

from __future__ import annotations

import argparse
import json
import shutil
import socket
import sqlite3
import subprocess
import tempfile
import time
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def _free_port() -> int:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as sock:
        sock.bind(("127.0.0.1", 0))
        return int(sock.getsockname()[1])


def _backup_sqlite(source: Path, destination: Path) -> None:
    """Copia o banco de forma consistente (inclui o que estiver no WAL) sem tocar no original."""
    destination.parent.mkdir(parents=True, exist_ok=True)
    src = sqlite3.connect(f"file:{source}?mode=ro", uri=True)
    dst = sqlite3.connect(destination)
    try:
        src.backup(dst)
    finally:
        dst.close()
        src.close()


def _kill_tree(pid: int) -> None:
    subprocess.run(
        ["taskkill", "/PID", str(pid), "/T", "/F"],
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
        check=False,
    )


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Smoke test isolado e silencioso do executável")
    parser.add_argument("--exe", default=str(ROOT / "dist" / "ScorpioNPriceFilterLoot.exe"))
    parser.add_argument("--db", default=None, help="banco SQLite de origem (copiado via backup API)")
    parser.add_argument("--expect-version", default=None)
    parser.add_argument("--keep", action="store_true", help="mantém a pasta temporária ao final")
    args = parser.parse_args(argv)

    exe_source = Path(args.exe).resolve()
    if not exe_source.exists():
        raise SystemExit(f"executável não encontrado: {exe_source}")
    if args.db:
        db_source = Path(args.db).resolve()
        if not db_source.exists():
            raise SystemExit(f"banco não encontrado: {db_source}")
    else:
        db_source = None

    workdir = Path(tempfile.mkdtemp(prefix="poe2_smoke_safe_"))
    exe = workdir / exe_source.name
    shutil.copy2(exe_source, exe)
    data_dir = workdir / "data"
    data_dir.mkdir(parents=True, exist_ok=True)
    if db_source is not None:
        _backup_sqlite(db_source, data_dir / "poe2loot.db")

    port = _free_port()
    url = f"http://127.0.0.1:{port}/api/state"
    flags = getattr(subprocess, "CREATE_NO_WINDOW", 0)
    proc = subprocess.Popen(
        [str(exe), "--headless", "--no-browser", "--port", str(port)],
        cwd=str(workdir),
        stdin=subprocess.DEVNULL,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
        creationflags=flags,
    )
    state: dict | None = None
    try:
        for _ in range(80):
            time.sleep(0.25)
            try:
                with urllib.request.urlopen(url, timeout=2) as response:
                    state = json.loads(response.read().decode("utf-8"))
                break
            except Exception:  # noqa: BLE001
                if proc.poll() is not None:
                    break
        if state is None:
            log = workdir / "logs" / "app.log"
            tail = log.read_text(encoding="utf-8", errors="replace")[-2000:] if log.exists() else "(sem log)"
            raise SystemExit(f"API não respondeu (exit={proc.poll()}); log:\n{tail}")
        version = str(state.get("version") or "")
        if args.expect_version and version != args.expect_version:
            raise SystemExit(f"versão inesperada: {version!r} != {args.expect_version!r}")
        counts = state.get("counts") or {}
        print(
            f"OK: version={version} pid={proc.pid} headless=1 port={port} "
            f"items={counts.get('items')} pending={counts.get('pending')} "
            f"history={len(state.get('history') or [])} whats_new={(state.get('whats_new') or {}).get('version')}"
        )
        print(f"    workdir={workdir} (headless: sem clipboard/sons/pendentes automáticos)")
    finally:
        _kill_tree(proc.pid)
        try:
            proc.wait(timeout=5)
        except Exception:  # noqa: BLE001
            pass
        if not args.keep and state is not None:
            shutil.rmtree(workdir, ignore_errors=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
