"""Catálogo local de itens do PoE 2 (base types + uniques): arte oficial e tamanho no inventário.

Fonte: ExileData (dump dos arquivos do cliente — `normalized/base_items.json` e `uniques.json`),
compactado em `data/item_catalog.json.gz` por `scripts/build_item_catalog.py`.
Cada entrada guarda `[dds_sem_extensao, largura, altura, classe, nome]`; bases com mais de uma arte
(variantes por implícito, ex.: Tournament Mail fogo/frio/raio) ficam em `variants` com o texto do
implícito para escolher a arte certa pelo `raw_text`. A arte é servida pelo espelho
art.pobredux.com no mesmo caminho DDS (`https://art.pobredux.com/poe2/<dds>.webp`), que traz os
ícones corretos extraídos do cliente (o CDN do poe2db chegou a duplicar/errar alguns, ex.: Bow12
do Greatbow vinha igual ao Bow11 do Double Limb Bow). Fallback: CDN do poe2db (webp/png).
"""

from __future__ import annotations

import gzip
import hashlib
import json
import re
import sys
from functools import lru_cache
from pathlib import Path
from typing import Any

ICON_CDN_WEBP = "https://art.pobredux.com/poe2/{dds}.webp"
ICON_CDN_POE2DB_WEBP = "https://cdn.poe2db.tw/image/{dds}.webp"
ICON_CDN_POE2DB_PNG = "https://cdn.poe2db.tw/image/{dds}.png"
ICON_SOURCE_VERSION = "pobredux-1"


def _data_path() -> Path:
    if getattr(sys, "frozen", False):
        return Path(getattr(sys, "_MEIPASS", "")) / "poe2loot" / "data" / "item_catalog.json.gz"  # noqa: B009
    return Path(__file__).resolve().parent / "data" / "item_catalog.json.gz"


@lru_cache(maxsize=1)
def _load() -> tuple[dict[str, list[Any]], dict[str, list[Any]], dict[str, list[list[Any]]]]:
    path = _data_path()
    try:
        with gzip.open(path, "rt", encoding="utf-8") as handle:
            payload = json.load(handle)
    except Exception:  # noqa: BLE001 - catálogo é opcional (fallback para prior de classe/crop)
        return {}, {}, {}
    bases = payload.get("bases") if isinstance(payload, dict) else None
    uniques = payload.get("uniques") if isinstance(payload, dict) else None
    variants = payload.get("variants") if isinstance(payload, dict) else None
    return (
        dict(bases) if isinstance(bases, dict) else {},
        dict(uniques) if isinstance(uniques, dict) else {},
        dict(variants) if isinstance(variants, dict) else {},
    )


def _entry_name(key: str, entry: list[Any]) -> str:
    if len(entry) >= 5 and entry[4]:
        return str(entry[4])
    return key


@lru_cache(maxsize=1)
def _base_names_by_length() -> tuple[tuple[str, str], ...]:
    bases, _, _ = _load()
    pairs = [(key, _entry_name(key, entry)) for key, entry in bases.items() if isinstance(entry, list)]
    pairs.sort(key=lambda pair: len(pair[0]), reverse=True)
    return tuple(pairs)


@lru_cache(maxsize=4096)
def infer_base_type(name: str | None) -> str | None:
    """Infere a base type de itens mágicos/normais cujo clipboard só traz o nome (sem linha da base).

    Ex.: "Shanking Emerald" → "Emerald"; "Sapphire of Rearming" → "Sapphire";
    "Baronness' Havoc Raiment of the Antitoxin" → "Havoc Raiment".
    """
    text = (name or "").strip().lower()
    if not text:
        return None
    bases, _, _ = _load()
    exact = bases.get(text)
    if isinstance(exact, list):
        return _entry_name(text, exact)
    for base_key, display in _base_names_by_length():
        if len(base_key) < 3 or base_key not in text:
            continue
        if re.search(rf"(?<![a-z0-9]){re.escape(base_key)}(?![a-z0-9])", text):
            return display
    return None


def _implicit_lines(raw_text: str | None) -> str:
    """Extrai apenas as linhas de modificadores implícitos do texto copiado do jogo."""
    if not raw_text:
        return ""
    lines = raw_text.splitlines()
    out: list[str] = []
    capturing = False
    for raw_line in lines:
        line = raw_line.strip()
        if line.startswith("{ Implicit Modifier"):
            capturing = True
            continue
        if capturing:
            if not line or line.startswith("{") or line.startswith("--------"):
                capturing = False
                continue
            out.append(line)
    return "\n".join(out)


def _tokens(text: str) -> set[str]:
    words = re.findall(r"[a-z]+", text.lower())
    return {word[:-1] if word.endswith("s") and len(word) > 3 else word for word in words}


_VARIANT_STOPWORDS = {"to", "of", "the", "and", "or", "in", "per", "second", "increased", "reduced", "more", "less"}


def _resolve_variant(variants: list[list[Any]], raw_text: str | None) -> list[Any] | None:
    """Escolhe a variante da base cujo implícito bate com o texto do item (ex.: resistência)."""
    implicit_text = _implicit_lines(raw_text)
    if not implicit_text:
        return None
    item_tokens = _tokens(implicit_text)
    for entry in variants:
        if not isinstance(entry, list) or len(entry) < 6 or not isinstance(entry[5], list):
            continue
        hints = [str(hint) for hint in entry[5] if isinstance(hint, str)]
        for hint in hints:
            wanted = {token for token in _tokens(hint) if len(token) > 2 and token not in _VARIANT_STOPWORDS}
            if wanted and wanted <= item_tokens:
                return entry
    return None


def catalog_lookup(
    name: str | None = None,
    base_type: str | None = None,
    rarity: str | None = None,
    raw_text: str | None = None,
) -> tuple[str, int, int, str] | None:
    """Resolve (dds, largura, altura, classe) pelo nome/base; None se desconhecido.

    `raw_text` permite escolher a variante correta de bases com artes alternativas por implícito.
    """
    bases, uniques, variants = _load()
    name_key = (name or "").strip().lower()
    base_key = (base_type or "").strip().lower()
    rarity_key = (rarity or "").strip().lower()
    candidates: list[tuple[dict[str, list[Any]], str]] = []
    if rarity_key == "unique":
        candidates += [(uniques, name_key), (bases, base_key), (bases, name_key), (uniques, base_key)]
    else:
        candidates += [(bases, base_key), (bases, name_key)]
        if not base_key:
            inferred = infer_base_type(name)
            if inferred:
                candidates.append((bases, inferred.strip().lower()))
        candidates += [(uniques, name_key), (uniques, base_key)]
    for table, key in candidates:
        if not key:
            continue
        entry = table.get(key)
        if not isinstance(entry, list) or len(entry) < 4 or not entry[0]:
            continue
        if table is bases and raw_text and key in variants:
            variant = _resolve_variant(variants[key], raw_text)
            if variant is not None:
                entry = variant
        width = int(entry[1]) if isinstance(entry[1], (int, float)) else 0
        height = int(entry[2]) if isinstance(entry[2], (int, float)) else 0
        return (str(entry[0]), width, height, str(entry[3] or ""))
    return None


def catalog_size(
    name: str | None = None,
    base_type: str | None = None,
    rarity: str | None = None,
    raw_text: str | None = None,
) -> tuple[int, int] | None:
    """Tamanho exato (largura, altura) na stash segundo o dump do jogo, se conhecido."""
    entry = catalog_lookup(name=name, base_type=base_type, rarity=rarity, raw_text=raw_text)
    if entry is None:
        return None
    _, width, height, _ = entry
    if width <= 0 or height <= 0:
        return None
    return (width, height)


def catalog_icon_url(dds: str) -> str:
    return ICON_CDN_WEBP.format(dds=dds)


def catalog_icon_urls(dds: str) -> tuple[str, ...]:
    """URLs candidatas da arte oficial (pobredux primeiro; CDN poe2db como fallback)."""
    return (
        ICON_CDN_WEBP.format(dds=dds),
        ICON_CDN_POE2DB_WEBP.format(dds=dds),
        ICON_CDN_POE2DB_PNG.format(dds=dds),
    )


def icon_token(dds: str) -> str:
    """Token curto e estável para servir a arte em cache local (/api/icon/<token>)."""
    return hashlib.sha1(dds.encode("utf-8")).hexdigest()[:20]
