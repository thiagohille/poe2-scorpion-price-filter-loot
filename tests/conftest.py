from __future__ import annotations

import json
from pathlib import Path

import pytest

from poe2loot.parser import StatsIndex

ROOT = Path(__file__).resolve().parents[1]
FIXTURES = Path(__file__).parent / "fixtures"


@pytest.fixture(scope="session")
def stats_index() -> StatsIndex:
    payload = json.loads((FIXTURES / "market" / "trade2_stats_sample.json").read_text(encoding="utf-8"))
    return StatsIndex.from_trade_stats(payload)


@pytest.fixture(scope="session")
def clipboard_dir() -> Path:
    return FIXTURES / "clipboard"


@pytest.fixture(scope="session")
def market_dir() -> Path:
    return FIXTURES / "market"


@pytest.fixture(scope="session")
def project_config_path() -> Path:
    return ROOT / "config.yaml"


def make_stash_image(
    items: list[tuple[int, int, int, int, tuple[int, int, int]]] | None = None,
    *,
    cols: int = 12,
    rows: int = 12,
    cell: int = 56,
    origin: tuple[int, int] = (40, 30),
    margin: int = 40,
):
    """Gera screenshot sintético de stash (BGR): fundo escuro, grade fina e ícones coloridos.

    `items`: lista de (row, col, height, width, cor BGR). Default: 4 itens de tamanhos variados.
    """
    import numpy as np

    if items is None:
        items = [
            (0, 0, 1, 1, (40, 180, 240)),
            (2, 3, 2, 2, (220, 120, 40)),
            (5, 8, 1, 2, (230, 120, 60)),
            (9, 1, 2, 1, (200, 60, 200)),
        ]
    ox, oy = origin
    width = ox + cols * cell + margin
    height = oy + rows * cell + margin
    rng = np.random.default_rng(1234)
    base = np.array([26.0, 24.0, 22.0], dtype=np.float32)  # BGR quase cinza → saturação baixa
    img = base[None, None, :] + rng.normal(0.0, 3.0, (height, width, 1)).astype(np.float32)
    img = np.clip(img, 0, 255).astype(np.uint8)
    line = np.array([46, 42, 38], dtype=np.uint8)
    for i in range(cols + 1):
        x = ox + i * cell
        img[max(0, oy - 1) : oy + rows * cell + 1, max(0, x - 1) : min(width, x + 1)] = line
    for j in range(rows + 1):
        y = oy + j * cell
        img[max(0, y - 1) : min(height, y + 1), max(0, ox - 1) : ox + cols * cell + 1] = line
    for idx, (row, col, h_cells, w_cells, color) in enumerate(items):
        y0, x0 = oy + row * cell + 3, ox + col * cell + 3
        y1, x1 = oy + (row + h_cells) * cell - 3, ox + (col + w_cells) * cell - 3
        patch = np.zeros((y1 - y0, x1 - x0, 3), dtype=np.float32)
        patch[:, :] = color
        yy, xx = np.mgrid[0 : y1 - y0, 0 : x1 - x0]
        texture = 55.0 * np.sin((xx + yy) * 0.35 + idx) + 35.0 * np.cos(xx * 0.2 - yy * 0.15)
        patch += texture[:, :, None]
        cx, cy = (x1 - x0) / 2.0, (y1 - y0) / 2.0
        glow = np.clip(1.0 - np.sqrt((xx - cx) ** 2 + (yy - cy) ** 2) / max(x1 - x0, y1 - y0), 0.0, 1.0)
        patch += (glow * 70.0)[:, :, None]
        img[y0:y1, x0:x1] = np.clip(patch, 0, 255).astype(np.uint8)
    return img
