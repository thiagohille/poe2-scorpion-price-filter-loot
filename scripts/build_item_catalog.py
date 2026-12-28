"""Gera o catálogo local de ícones/tamanhos de itens do PoE 2 (base types + uniques).

Fonte: ExileData (https://data.exiledata.dev) — dump dos arquivos do cliente (GGPK):
- `normalized/base_items.json`: nome EN, classe, `inventory_width/height` e `visual_identity.dds_file`.
- `uniques.json`: nome EN, classe, tamanho e `visual_identity.dds_file`.

O resultado é gravado em `src/poe2loot/data/item_catalog.json.gz` e embutido no `.exe`.
A arte é servida pelo espelho art.pobredux.com a partir do mesmo caminho DDS:
`https://art.pobredux.com/poe2/<dds_sem_extensao>.webp` (ícones corretos extraídos do cliente;
fallback: CDN do poe2db).

Uso:
    python scripts/build_item_catalog.py
"""

from __future__ import annotations

import gzip
import json
import sys
import urllib.request
from datetime import UTC, datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "src" / "poe2loot" / "data" / "item_catalog.json.gz"
BASE_URL = "https://data.exiledata.dev/poe2/latest"


def _get_json(url: str) -> object:
    req = urllib.request.Request(url, headers={"User-Agent": "PoE2-Scorpion-PriceFilterLoot/0.6 (catalog builder)"})
    with urllib.request.urlopen(req, timeout=120) as response:
        return json.loads(response.read().decode("utf-8"))


def _dds_without_ext(entry: dict[str, object]) -> str | None:
    ext = entry.get("ext")
    if not isinstance(ext, dict):
        return None
    visual = ext.get("visual_identity")
    if not isinstance(visual, dict):
        return None
    dds = visual.get("dds_file")
    if not isinstance(dds, str) or not dds.lower().endswith(".dds"):
        return None
    return dds[:-4]


def _record(name: str, dds: str, width: object, height: object, item_class: object) -> list[object]:
    w = int(width) if isinstance(width, (int, float)) else 0
    h = int(height) if isinstance(height, (int, float)) else 0
    return [dds, w, h, str(item_class or ""), name]


def _implicit_texts(ext: dict[str, object]) -> list[str]:
    raw = ext.get("implicit_text")
    if not isinstance(raw, list):
        return []
    return [str(item).strip() for item in raw if isinstance(item, str) and str(item).strip()]


def main() -> int:
    bases_raw = _get_json(f"{BASE_URL}/normalized/base_items.json")
    uniques_raw = _get_json(f"{BASE_URL}/uniques.json")
    if not isinstance(bases_raw, list):
        raise SystemExit("base_items.json inesperado")
    unique_entries = list(uniques_raw.values()) if isinstance(uniques_raw, dict) else list(uniques_raw)

    bases: dict[str, list[object]] = {}
    variant_groups: dict[str, list[list[object]]] = {}
    skipped = 0
    # released primeiro para resolver nomes duplicados (ex.: ressonadores) com a variante ativa
    ordered = sorted(
        (b for b in bases_raw if isinstance(b, dict)),
        key=lambda b: 0 if (b.get("ext") or {}).get("release_state") == "released" else 1,
    )
    for base in ordered:
        name = str(base.get("name") or "").strip()
        if not name or name.startswith("["):
            skipped += 1
            continue
        dds = _dds_without_ext(base)
        ext = base.get("ext") if isinstance(base.get("ext"), dict) else {}
        if not dds:
            skipped += 1
            continue
        key = name.lower()
        record = _record(name, dds, ext.get("inventory_width"), ext.get("inventory_height"), base.get("itemClass"))
        if key in bases:
            skipped += 1
        else:
            bases[key] = record
        # variantes da mesma base com artes diferentes (ex.: Tournament Mail) guardam o texto do implícito
        hints = _implicit_texts(ext)
        if hints:
            group = variant_groups.setdefault(key, [])
            if not any(item[0] == dds for item in group):
                group.append([*record, hints])

    uniques: dict[str, list[object]] = {}
    for entry in unique_entries:
        if not isinstance(entry, dict):
            continue
        name = str(entry.get("name") or "").strip()
        if not name:
            continue
        visual = entry.get("visual_identity")
        dds = visual.get("dds_file") if isinstance(visual, dict) else None
        if not isinstance(dds, str) or not dds.lower().endswith(".dds"):
            continue
        key = name.lower()
        # variantes de arte alternativa não sobrescrevem a arte padrão
        if key in uniques and entry.get("is_alternate_art"):
            continue
        uniques[key] = _record(
            name, dds[:-4], entry.get("inventory_width"), entry.get("inventory_height"), entry.get("item_class")
        )

    # só vale a pena guardar variantes quando há mais de uma arte distinta para o mesmo nome
    variants = {key: group for key, group in variant_groups.items() if len(group) > 1}

    payload = {
        "source": "ExileData (data.exiledata.dev) - game files export",
        "built_at": datetime.now(UTC).isoformat(),
        "bases": bases,
        "uniques": uniques,
        "variants": variants,
    }
    OUT.parent.mkdir(parents=True, exist_ok=True)
    raw = json.dumps(payload, ensure_ascii=False, separators=(",", ":")).encode("utf-8")
    with gzip.open(OUT, "wb", compresslevel=9) as handle:
        handle.write(raw)
    print(
        f"bases={len(bases)} uniques={len(uniques)} variants={len(variants)} skipped={skipped} "
        f"json={len(raw)} bytes gz={OUT.stat().st_size} bytes -> {OUT}"
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
