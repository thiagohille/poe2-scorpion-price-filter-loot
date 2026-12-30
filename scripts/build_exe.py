"""Gera dist/ScorpioNPriceFilterLoot.exe (PyInstaller onefile) com metadados de versão e SHA-256.

Uso:
    .\\.venv\\Scripts\\python.exe scripts\\build_exe.py
"""

from __future__ import annotations

import hashlib
import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
EXE_NAME = "ScorpioNPriceFilterLoot"


def read_version() -> str:
    text = (ROOT / "src" / "poe2loot" / "__init__.py").read_text(encoding="utf-8")
    match = re.search(r'__version__\s*=\s*"([^"]+)"', text)
    if not match:
        raise SystemExit("não foi possível ler __version__ em src/poe2loot/__init__.py")
    return match.group(1)


def version_tuple(version: str) -> tuple[int, int, int, int]:
    parts = [int(p) for p in re.findall(r"\d+", version)[:4]]
    while len(parts) < 4:
        parts.append(0)
    return parts[0], parts[1], parts[2], parts[3]


def write_version_file(version: str, target: Path) -> Path:
    v1, v2, v3, v4 = version_tuple(version)
    numeric = f"{v1}.{v2}.{v3}.{v4}"
    content = f"""# UTF-8
VSVersionInfo(
  ffi=FixedFileInfo(
    filevers=({v1}, {v2}, {v3}, {v4}),
    prodvers=({v1}, {v2}, {v3}, {v4}),
    mask=0x3f,
    flags=0x0,
    OS=0x40004,
    fileType=0x1,
    subtype=0x0,
    date=(0, 0)
  ),
  kids=[
    StringFileInfo([
      StringTable(
        '040904B0',
        [
          StringStruct('CompanyName', 'ScorpioN'),
          StringStruct('FileDescription', 'ScorpioN Price Filter Loot - PoE 2 manual, passive price checker'),
          StringStruct('FileVersion', '{numeric}'),
          StringStruct('InternalName', '{EXE_NAME}'),
          StringStruct('LegalCopyright', 'MIT License - not affiliated with Grinding Gear Games'),
          StringStruct('OriginalFilename', '{EXE_NAME}.exe'),
          StringStruct('ProductName', 'ScorpioN Price Filter Loot'),
          StringStruct('ProductVersion', '{version}')
        ]
      )
    ]),
    VarFileInfo([VarStruct('Translation', [1033, 1200])])
  ]
)
"""
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(content, encoding="utf-8")
    return target


def patch_bootloader_env_key(exe: Path) -> None:
    """Troca a chave interna `_PYI_ARCHIVE_FILE` do bootloader por `_PYI_ARCHIVE_FILX`.

    Compatibilidade na transição de atualização: versões antigas (<= v0.8.9) iniciam o novo
    exe a partir do processo filho onefile, herdando `_PYI_APPLICATION_HOME_DIR`/`_PYI_ARCHIVE_FILE`
    do processo antigo (mesmo caminho de arquivo). O bootloader novo, vendo a chave antiga, acharia
    que deveria reutilizar o `_MEI...` antigo (já apagado) e falharia com "Failed to load Python DLL".
    Com a chave renomeada, o exe novo ignora as variáveis herdadas antigas e extrai um `_MEI` novo;
    os processos pai/filho do próprio exe novo usam a chave nova normalmente. O updater novo também
    limpa o ambiente e define PYINSTALLER_RESET_ENVIRONMENT=1 (dupla proteção).
    """
    old = b"_PYI_ARCHIVE_FILE"
    new = b"_PYI_ARCHIVE_FILX"
    data = exe.read_bytes()
    occurrences = data.count(old)
    if occurrences != 1 or len(old) != len(new):
        print(f"AVISO: chave do bootloader não encontrada exatamente 1x ({occurrences}); patch não aplicado")
        return
    exe.write_bytes(data.replace(old, new))
    print("Bootloader: chave de ambiente do PyInstaller ajustada para compatibilidade de update")


def main() -> int:
    version = read_version()
    build_dir = ROOT / "build"
    dist_dir = ROOT / "dist"
    version_file = write_version_file(version, build_dir / "version_info.txt")

    args = [
        sys.executable,
        "-m",
        "PyInstaller",
        "--noconfirm",
        "--clean",
        "--onefile",
        "--windowed",
        "--name",
        EXE_NAME,
        "--icon",
        str(ROOT / "src" / "poe2loot" / "web" / "static" / "assets" / "icon.ico"),
        "--version-file",
        str(version_file),
        "--paths",
        str(ROOT / "src"),
        "--specpath",
        str(build_dir),
        "--workpath",
        str(build_dir / "pyinstaller"),
        "--distpath",
        str(dist_dir),
        "--add-data",
        f"{ROOT / 'src' / 'poe2loot' / 'web' / 'static'};poe2loot/web/static",
        "--add-data",
        f"{ROOT / 'src' / 'poe2loot' / 'storage' / 'schema.sql'};poe2loot/storage",
        "--add-data",
        f"{ROOT / 'src' / 'poe2loot' / 'data'};poe2loot/data",
        "--add-data",
        f"{ROOT / 'config.yaml'};.",
        "--collect-all",
        "webview",
        "--collect-all",
        "pythonnet",
        "--collect-all",
        "clr_loader",
        "--collect-submodules",
        "pystray",
        "--hidden-import",
        "webview.platforms.edgechromium",
        "--hidden-import",
        "webview.platforms.winforms",
        "--hidden-import",
        "win32api",
        "--hidden-import",
        "win32gui",
        "--hidden-import",
        "win32process",
        "--hidden-import",
        "win32clipboard",
        "--hidden-import",
        "win32con",
        "--hidden-import",
        "numpy",
        str(ROOT / "src" / "poe2loot" / "app.py"),
    ]
    print(f"Building {EXE_NAME} v{version} ...", flush=True)
    subprocess.run(args, cwd=str(ROOT), check=True)

    exe = dist_dir / f"{EXE_NAME}.exe"
    if not exe.exists():
        raise SystemExit(f"executável não encontrado: {exe}")
    patch_bootloader_env_key(exe)
    digest = hashlib.sha256(exe.read_bytes()).hexdigest()
    sha_file = dist_dir / f"{EXE_NAME}.exe.sha256"
    sha_file.write_text(f"{digest}  {exe.name}\n", encoding="utf-8")
    size_mb = exe.stat().st_size / (1024 * 1024)
    print(f"OK: {exe} ({size_mb:.1f} MB)")
    print(f"SHA-256: {digest}")
    print(f"Checksum file: {sha_file}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
