from __future__ import annotations

from pathlib import Path

import numpy as np

from conftest import make_stash_image
from poe2loot.ingest.vision import (
    GridCalibration,
    OccupancyThresholds,
    cell_features,
    detect_grid,
    detect_occupied_cells,
    draw_calibration_overlay,
    group_components,
)

CELL = 56
ORIGIN = (40, 30)


def _calibration(image: np.ndarray, columns: int = 12, rows: int = 12) -> GridCalibration:
    return GridCalibration(
        columns=columns,
        rows=rows,
        grid_x=float(ORIGIN[0]),
        grid_y=float(ORIGIN[1]),
        cell_w=float(CELL),
        cell_h=float(CELL),
        client_width=image.shape[1],
        client_height=image.shape[0],
    )


def _expected_mask(items: list[tuple[int, int, int, int, tuple[int, int, int]]]) -> np.ndarray:
    mask = np.zeros((12, 12), dtype=bool)
    for row, col, height, width, _color in items:
        mask[row : row + height, col : col + width] = True
    return mask


def test_detect_occupied_cells_and_features() -> None:
    image = make_stash_image()
    calib = _calibration(image)
    thresholds = OccupancyThresholds()
    features = cell_features(image, calib, thresholds)
    assert features.shape == (12, 12, 3)
    assert features[0, 0, 0] > thresholds.std_gray  # célula com item
    assert features[11, 11, 0] < thresholds.std_gray  # célula vazia
    assert features[11, 11, 1] < thresholds.mean_saturation
    mask = detect_occupied_cells(image, calib, thresholds)
    assert mask.shape == (12, 12)
    assert mask.dtype == bool
    expected = _expected_mask(
        [
            (0, 0, 1, 1, (0, 0, 0)),
            (2, 3, 2, 2, (0, 0, 0)),
            (5, 8, 1, 2, (0, 0, 0)),
            (9, 1, 2, 1, (0, 0, 0)),
        ]
    )
    assert np.array_equal(mask, expected)
    assert int(mask.sum()) == 1 + 4 + 2 + 2


def test_empty_stash_has_no_occupied_cells() -> None:
    image = make_stash_image(items=[])
    mask = detect_occupied_cells(image, _calibration(image), OccupancyThresholds())
    assert int(mask.sum()) == 0
    assert group_components(mask) == []


def test_group_components_sizes_and_centers() -> None:
    image = make_stash_image()
    calib = _calibration(image)
    mask = detect_occupied_cells(image, calib, OccupancyThresholds())
    components = group_components(mask)
    assert [(c.row, c.col, c.height, c.width) for c in components] == [
        (0, 0, 1, 1),
        (2, 3, 2, 2),
        (5, 8, 1, 2),
        (9, 1, 2, 1),
    ]
    big = components[1]
    assert len(big.cells) == 4
    assert calib.component_center(big) == (ORIGIN[0] + 4 * CELL, ORIGIN[1] + 3 * CELL)
    assert calib.cell_center(0, 0) == (ORIGIN[0] + CELL // 2, ORIGIN[1] + CELL // 2)


def test_full_tab_merges_into_single_component_but_cells_remain_individual() -> None:
    items = [(row, col, 1, 1, (40, 180, 240)) for row in range(12) for col in range(12)]
    image = make_stash_image(items=items)
    calib = _calibration(image)
    mask = detect_occupied_cells(image, calib, OccupancyThresholds())
    assert int(mask.sum()) == 144
    components = group_components(mask)
    assert len(components) == 1
    assert (components[0].row, components[0].col, components[0].height, components[0].width) == (0, 0, 12, 12)
    # O scanner usa células + dedupe por texto (não componentes) justamente por causa do tab cheio.
    assert [(row, col) for row in range(12) for col in range(12) if mask[row, col]][:3] == [(0, 0), (0, 1), (0, 2)]


def test_thresholds_are_configurable() -> None:
    image = make_stash_image(items=[])
    calib = _calibration(image)
    strict = OccupancyThresholds(std_gray=0.5, mean_saturation=0.0, bright_fraction=0.0)
    assert int(detect_occupied_cells(image, calib, strict).sum()) == 144
    loose = OccupancyThresholds(std_gray=1000.0, mean_saturation=1000.0, bright_fraction=1.0, bright_value=255)
    assert int(detect_occupied_cells(image, calib, loose).sum()) == 0


def test_grid_auto_detect_on_synthetic_image() -> None:
    image = make_stash_image()
    detection = detect_grid(image, 12, 12)
    assert detection is not None
    assert detection.cell_w == CELL and detection.cell_h == CELL
    assert abs(detection.grid_x - ORIGIN[0]) <= 2
    assert abs(detection.grid_y - ORIGIN[1]) <= 2
    assert detection.score > 0.5
    calib = detection.to_calibration(image.shape[1], image.shape[0])
    assert calib.columns == 12 and calib.rows == 12
    mask = detect_occupied_cells(image, calib, OccupancyThresholds())
    expected = _expected_mask(
        [(0, 0, 1, 1, (0, 0, 0)), (2, 3, 2, 2, (0, 0, 0)), (5, 8, 1, 2, (0, 0, 0)), (9, 1, 2, 1, (0, 0, 0))]
    )
    assert np.array_equal(mask, expected)


def test_grid_auto_detect_with_roi() -> None:
    image = make_stash_image()
    detection = detect_grid(image, 12, 12, roi=(0, 0, ORIGIN[0] + 12 * CELL + 10, ORIGIN[1] + 12 * CELL + 10))
    assert detection is not None
    assert detection.cell_w == CELL and detection.cell_h == CELL
    assert abs(detection.grid_x - ORIGIN[0]) <= 2 and abs(detection.grid_y - ORIGIN[1]) <= 2


def test_grid_auto_detect_returns_none_on_noise() -> None:
    rng = np.random.default_rng(7)
    noise = rng.integers(0, 255, (600, 800, 3), dtype=np.uint8)
    assert detect_grid(noise, 12, 12) is None


def test_detect_highlight_cells_and_footprint() -> None:
    from poe2loot.ingest.vision import Footprint, HighlightThresholds, detect_highlight_cells, footprint_from_highlight

    base = make_stash_image()
    calib = _calibration(base)
    # Sem hover: nenhuma célula destacada.
    assert int(detect_highlight_cells(base, calib).sum()) == 0
    # Simula o destaque verde do jogo numa pegada 2x2 nas células (2,3)-(3,4).
    hover = base.astype("float32")
    for row in range(2, 4):
        for col in range(3, 5):
            x0, y0, x1, y1 = calib.cell_inner_bbox(col, row, 0.0)
            hover[y0:y1, x0:x1] = hover[y0:y1, x0:x1] * 0.10 + np.array([30.0, 80.0, 40.0], dtype="float32") * 0.90
    hover_image = np.clip(hover, 0, 255).astype("uint8")
    mask = detect_highlight_cells(hover_image, calib, HighlightThresholds())
    highlighted = [(r, c) for r in range(12) for c in range(12) if mask[r, c]]
    assert highlighted == [(2, 3), (2, 4), (3, 3), (3, 4)]
    assert footprint_from_highlight(mask, 2, 3) == Footprint(row=2, col=3, height=2, width=2)
    assert footprint_from_highlight(mask, 2, 4) == Footprint(row=2, col=3, height=2, width=2)
    assert footprint_from_highlight(mask, 0, 0) is None  # fora do destaque
    # Destaque numa célula sem arte: pegada 1x3 é detectada mesmo assim.
    plain = make_stash_image(items=[])
    tinted = plain.astype("float32")
    for row in range(5, 8):
        x0, y0, x1, y1 = calib.cell_inner_bbox(7, row, 0.0)
        tinted[y0:y1, x0:x1] = tinted[y0:y1, x0:x1] * 0.10 + np.array([30.0, 80.0, 40.0], dtype="float32") * 0.90
    mask2 = detect_highlight_cells(np.clip(tinted, 0, 255).astype("uint8"), calib)
    assert footprint_from_highlight(mask2, 6, 7) == Footprint(row=5, col=7, height=3, width=1)


def test_draw_overlay_saves_png(tmp_path: Path) -> None:
    image = make_stash_image()
    calib = _calibration(image)
    mask = detect_occupied_cells(image, calib, OccupancyThresholds())
    out = tmp_path / "overlay.png"
    vis = draw_calibration_overlay(image, calib, mask, out)
    assert vis.shape == image.shape
    assert out.exists() and out.stat().st_size > 0
    assert not np.array_equal(vis, image)  # desenhou grid/pontos
