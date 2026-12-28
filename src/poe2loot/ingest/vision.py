"""Visão computacional: calibração da grade 12x12, detecção de ocupação e componentes."""

from __future__ import annotations

import math
from collections import deque
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import cv2
import numpy as np
from pydantic import BaseModel, Field


@dataclass(frozen=True)
class ItemComponent:
    """Agrupamento de células ocupadas adjacentes (retângulo delimitador)."""

    row: int
    col: int
    height: int
    width: int
    cells: tuple[tuple[int, int], ...] = ()


class GridCalibration(BaseModel):
    """Geometria da grade da stash em coordenadas relativas à área cliente do jogo."""

    columns: int = Field(gt=0)
    rows: int = Field(gt=0)
    grid_x: float
    grid_y: float
    cell_w: float = Field(gt=0)
    cell_h: float = Field(gt=0)
    client_width: int = 0
    client_height: int = 0

    def cell_center(self, col: float, row: float) -> tuple[int, int]:
        """Centro (pixel cliente) da célula (col, row); aceita valores fracionários p/ retângulos."""
        return (
            int(round(self.grid_x + (col + 0.5) * self.cell_w)),
            int(round(self.grid_y + (row + 0.5) * self.cell_h)),
        )

    def component_center(self, component: ItemComponent) -> tuple[int, int]:
        cx = self.grid_x + (component.col + component.width / 2.0) * self.cell_w
        cy = self.grid_y + (component.row + component.height / 2.0) * self.cell_h
        return int(round(cx)), int(round(cy))

    def grid_bbox(self) -> tuple[int, int, int, int]:
        return (
            int(round(self.grid_x)),
            int(round(self.grid_y)),
            int(round(self.columns * self.cell_w)),
            int(round(self.rows * self.cell_h)),
        )

    def cell_inner_bbox(self, col: int, row: int, margin_pct: float) -> tuple[int, int, int, int]:
        x0 = self.grid_x + col * self.cell_w
        y0 = self.grid_y + row * self.cell_h
        mx = self.cell_w * margin_pct
        my = self.cell_h * margin_pct
        return (
            int(round(x0 + mx)),
            int(round(y0 + my)),
            int(round(x0 + self.cell_w - mx)),
            int(round(y0 + self.cell_h - my)),
        )


@dataclass(frozen=True)
class OccupancyThresholds:
    # Valores calibrados na captura real 2560x1440: vazias std ≤ 2,7; ocupadas std ≥ 5,8.
    # Saturação fica desligada (255) porque o fundo vazio alterna azul/vermelho escuro com saturação alta.
    std_gray: float = 4.2
    mean_saturation: float = 255.0
    bright_fraction: float = 0.10
    bright_value: int = 110
    inner_margin_pct: float = 0.15

    @classmethod
    def from_config(cls, ingest_cfg: Any) -> OccupancyThresholds:
        vision = ingest_cfg.vision
        return cls(
            std_gray=float(vision.std_gray),
            mean_saturation=float(vision.mean_saturation),
            bright_fraction=float(vision.bright_fraction),
            bright_value=int(vision.bright_value),
            inner_margin_pct=float(vision.inner_margin_pct),
        )


def cell_features(image: np.ndarray, calibration: GridCalibration, thresholds: OccupancyThresholds) -> np.ndarray:
    """Matriz (rows, cols, 3): std do cinza, saturação média e fração de pixels brilhantes por célula."""
    height, width = image.shape[:2]
    gray = cv2.cvtColor(image, cv2.COLOR_BGR2GRAY)
    hsv = cv2.cvtColor(image, cv2.COLOR_BGR2HSV)
    saturation = hsv[:, :, 1]
    value = hsv[:, :, 2]
    features = np.zeros((calibration.rows, calibration.columns, 3), dtype=np.float64)
    for row in range(calibration.rows):
        for col in range(calibration.columns):
            x0, y0, x1, y1 = calibration.cell_inner_bbox(col, row, thresholds.inner_margin_pct)
            x0, y0 = max(0, x0), max(0, y0)
            x1, y1 = min(width, x1), min(height, y1)
            if x1 <= x0 or y1 <= y0:
                continue
            features[row, col, 0] = float(gray[y0:y1, x0:x1].std())
            features[row, col, 1] = float(saturation[y0:y1, x0:x1].mean())
            features[row, col, 2] = float((value[y0:y1, x0:x1] >= thresholds.bright_value).mean())
    return features


def detect_occupied_cells(
    image: np.ndarray, calibration: GridCalibration, thresholds: OccupancyThresholds
) -> np.ndarray:
    """Retorna máscara booleana (rows, cols): True se a célula tem item (ícone colorido/brilhante/texturizado)."""
    features = cell_features(image, calibration, thresholds)
    std_ok = features[:, :, 0] >= thresholds.std_gray
    sat_ok = features[:, :, 1] >= thresholds.mean_saturation
    bright_ok = features[:, :, 2] >= thresholds.bright_fraction
    return np.asarray(std_ok | sat_ok | bright_ok, dtype=bool)


@dataclass(frozen=True)
class HighlightThresholds:
    """Limiares do destaque verde (pegada do item) enquanto o mouse está sobre ele."""

    green_dominance: float = 6.0
    green_fraction: float = 0.30
    green_margin: int = 15
    inner_margin_pct: float = 0.15

    @classmethod
    def from_config(cls, ingest_cfg: Any) -> HighlightThresholds:
        vision = ingest_cfg.vision
        return cls(
            green_dominance=float(vision.highlight_green_dominance),
            green_fraction=float(vision.highlight_green_fraction),
            green_margin=int(vision.highlight_margin),
            inner_margin_pct=float(vision.inner_margin_pct),
        )


@dataclass(frozen=True)
class Footprint:
    """Pegada retangular de um item (canto superior esquerdo + altura/largura em células)."""

    row: int
    col: int
    height: int
    width: int

    def cells(self) -> list[tuple[int, int]]:
        return [(self.row + dr, self.col + dc) for dr in range(self.height) for dc in range(self.width)]


def detect_highlight_cells(
    image: np.ndarray,
    calibration: GridCalibration,
    thresholds: HighlightThresholds | None = None,
) -> np.ndarray:
    """Células com fundo verde de destaque (hover). O fundo vazio normal é azul/vermelho escuro."""
    limits = thresholds or HighlightThresholds()
    height, width = image.shape[:2]
    mask = np.zeros((calibration.rows, calibration.columns), dtype=bool)
    for row in range(calibration.rows):
        for col in range(calibration.columns):
            x0, y0, x1, y1 = calibration.cell_inner_bbox(col, row, limits.inner_margin_pct)
            x0, y0 = max(0, x0), max(0, y0)
            x1, y1 = min(width, x1), min(height, y1)
            if x1 <= x0 or y1 <= y0:
                continue
            patch = image[y0:y1, x0:x1].astype(np.int16)
            blue, green, red = patch[:, :, 0], patch[:, :, 1], patch[:, :, 2]
            dominance = float((green - np.maximum(red, blue)).mean())
            fraction = float(((green > red + limits.green_margin) & (green > blue + limits.green_margin)).mean())
            mask[row, col] = dominance >= limits.green_dominance and fraction >= limits.green_fraction
    return mask


def footprint_from_highlight(highlight_mask: np.ndarray, anchor_row: int, anchor_col: int) -> Footprint | None:
    """Extrai a pegada (retângulo delimitador do componente verde que contém a célula do cursor)."""
    rows, cols = highlight_mask.shape
    if not (0 <= anchor_row < rows and 0 <= anchor_col < cols) or not highlight_mask[anchor_row, anchor_col]:
        return None
    visited = {(anchor_row, anchor_col)}
    queue: deque[tuple[int, int]] = deque([(anchor_row, anchor_col)])
    cells: list[tuple[int, int]] = []
    while queue:
        current_row, current_col = queue.popleft()
        cells.append((current_row, current_col))
        for dr, dc in ((1, 0), (-1, 0), (0, 1), (0, -1)):
            nr, nc = current_row + dr, current_col + dc
            if 0 <= nr < rows and 0 <= nc < cols and highlight_mask[nr, nc] and (nr, nc) not in visited:
                visited.add((nr, nc))
                queue.append((nr, nc))
    r0 = min(cell[0] for cell in cells)
    r1 = max(cell[0] for cell in cells)
    c0 = min(cell[1] for cell in cells)
    c1 = max(cell[1] for cell in cells)
    return Footprint(row=r0, col=c0, height=r1 - r0 + 1, width=c1 - c0 + 1)


def group_components(mask: np.ndarray) -> list[ItemComponent]:
    """Agrupa células ocupadas adjacentemente (4-vizinhança) em componentes conexos."""
    rows, cols = mask.shape
    visited = np.zeros((rows, cols), dtype=bool)
    components: list[ItemComponent] = []
    for row in range(rows):
        for col in range(cols):
            if not mask[row, col] or visited[row, col]:
                continue
            queue: deque[tuple[int, int]] = deque([(row, col)])
            visited[row, col] = True
            cells: list[tuple[int, int]] = []
            while queue:
                current_row, current_col = queue.popleft()
                cells.append((current_row, current_col))
                for dr, dc in ((1, 0), (-1, 0), (0, 1), (0, -1)):
                    nr, nc = current_row + dr, current_col + dc
                    if 0 <= nr < rows and 0 <= nc < cols and mask[nr, nc] and not visited[nr, nc]:
                        visited[nr, nc] = True
                        queue.append((nr, nc))
            r0 = min(cell[0] for cell in cells)
            r1 = max(cell[0] for cell in cells)
            c0 = min(cell[1] for cell in cells)
            c1 = max(cell[1] for cell in cells)
            components.append(
                ItemComponent(
                    row=r0,
                    col=c0,
                    height=r1 - r0 + 1,
                    width=c1 - c0 + 1,
                    cells=tuple(sorted(cells)),
                )
            )
    components.sort(key=lambda component: (component.row, component.col))
    return components


@dataclass(frozen=True)
class GridDetection:
    grid_x: int
    grid_y: int
    cell_w: int
    cell_h: int
    columns: int
    rows: int
    score: float

    def to_calibration(self, client_width: int, client_height: int) -> GridCalibration:
        return GridCalibration(
            columns=self.columns,
            rows=self.rows,
            grid_x=float(self.grid_x),
            grid_y=float(self.grid_y),
            cell_w=float(self.cell_w),
            cell_h=float(self.cell_h),
            client_width=client_width,
            client_height=client_height,
        )


def _estimate_period(profile: np.ndarray, min_period: int = 24, max_period: int = 160) -> tuple[int, float] | None:
    """Estima o período dominante de um perfil 1D de energia de bordas por autocorrelação."""
    signal = profile.astype(np.float64)
    signal = signal - signal.mean()
    length = len(signal)
    energy = float(np.dot(signal, signal))
    if length < min_period + 4 or energy <= 0:
        return None
    ac = np.correlate(signal, signal, mode="full")[length - 1 :] / energy
    upper = min(max_period, length - 2)
    peaks: list[tuple[int, float]] = []
    for lag in range(max(2, min_period), upper + 1):
        if ac[lag] > 0 and ac[lag] >= ac[lag - 1] and ac[lag] >= ac[lag + 1]:
            peaks.append((lag, float(ac[lag])))
    if not peaks:
        return None
    max_value = max(value for _lag, value in peaks)
    if max_value < 0.12:
        return None
    strong = [(lag, value) for lag, value in peaks if value >= 0.6 * max_value]
    # Prefere o período fundamental: um pico menor cujo múltiplo também é um pico forte.
    for lag, value in sorted(strong):
        if any(other != lag and other % lag == 0 and other_value >= 0.8 * max_value for other, other_value in strong):
            return lag, value
    best_lag, best_value = max(peaks, key=lambda pair: pair[1])
    return best_lag, best_value


def detect_grid(
    image: np.ndarray,
    columns: int,
    rows: int,
    *,
    roi: tuple[int, int, int, int] | None = None,
    min_period: int = 24,
    max_period: int = 160,
) -> GridDetection | None:
    """Auto-detecta a grade da stash por periodicidade de bordas + melhor origem alinhada."""
    height, width = image.shape[:2]
    if roi is None:
        rx0, ry0, rx1, ry1 = 0, 0, width, height
    else:
        rx0 = max(0, min(width - 1, int(roi[0])))
        ry0 = max(0, min(height - 1, int(roi[1])))
        rx1 = max(rx0 + 8, min(width, int(roi[2])))
        ry1 = max(ry0 + 8, min(height, int(roi[3])))
    gray = cv2.cvtColor(image, cv2.COLOR_BGR2GRAY).astype(np.float32)
    blurred = cv2.GaussianBlur(gray, (3, 3), 0)
    grad_x = np.abs(cv2.Sobel(blurred, cv2.CV_32F, 1, 0, ksize=3))
    grad_y = np.abs(cv2.Sobel(blurred, cv2.CV_32F, 0, 1, ksize=3))

    profile_x = grad_x[ry0:ry1, rx0:rx1].sum(axis=0)
    profile_y = grad_y[ry0:ry1, rx0:rx1].sum(axis=1)
    period_x = _estimate_period(profile_x, min_period, max_period)
    period_y = _estimate_period(profile_y, min_period, max_period)
    if period_x is None or period_y is None:
        return None
    cell_w, corr_x = period_x
    cell_h, corr_y = period_y
    if rx1 - rx0 < columns * cell_w or ry1 - ry0 < rows * cell_h:
        return None

    def folded_phase(profile: np.ndarray, period: int) -> int:
        usable = (len(profile) // period) * period
        folded = profile[:usable].reshape(-1, period).sum(axis=0)
        return int(folded.argmax())

    base_x = rx0 + folded_phase(profile_x, cell_w)
    base_y = ry0 + folded_phase(profile_y, cell_h)
    line_x = grad_x.sum(axis=0)
    line_y = grad_y.sum(axis=1)

    def ring(profile: np.ndarray, position: int) -> float:
        lo = max(0, position - 1)
        hi = min(len(profile), position + 2)
        return float(profile[lo:hi].sum())

    best_x, best_x_score = 0, -1.0
    k_min = math.ceil((0 - base_x) / cell_w)
    k_max = math.floor((width - columns * cell_w - base_x) / cell_w)
    for k in range(k_min, k_max + 1):
        origin = base_x + k * cell_w
        score = sum(ring(line_x, origin + i * cell_w) for i in range(columns + 1))
        if score > best_x_score:
            best_x, best_x_score = origin, score
    best_y, best_y_score = 0, -1.0
    k_min = math.ceil((0 - base_y) / cell_h)
    k_max = math.floor((height - rows * cell_h - base_y) / cell_h)
    for k in range(k_min, k_max + 1):
        origin = base_y + k * cell_h
        score = sum(ring(line_y, origin + i * cell_h) for i in range(rows + 1))
        if score > best_y_score:
            best_y, best_y_score = origin, score
    if best_x_score < 0 or best_y_score < 0:
        return None
    return GridDetection(
        grid_x=best_x,
        grid_y=best_y,
        cell_w=cell_w,
        cell_h=cell_h,
        columns=columns,
        rows=rows,
        score=corr_x + corr_y,
    )


def draw_calibration_overlay(
    image: np.ndarray,
    calibration: GridCalibration,
    mask: np.ndarray | None = None,
    output_path: str | Path | None = None,
) -> np.ndarray:
    """Desenha a grade (verde) e os centros das células ocupadas (vermelho); salva PNG se pedido."""
    vis = image.copy()
    gx, gy, gw, gh = calibration.grid_bbox()
    for i in range(calibration.columns + 1):
        x = int(round(calibration.grid_x + i * calibration.cell_w))
        cv2.line(vis, (x, gy), (x, gy + gh), (0, 220, 0), 1)
    for j in range(calibration.rows + 1):
        y = int(round(calibration.grid_y + j * calibration.cell_h))
        cv2.line(vis, (gx, y), (gx + gw, y), (0, 220, 0), 1)
    if mask is not None:
        for row in range(min(calibration.rows, mask.shape[0])):
            for col in range(min(calibration.columns, mask.shape[1])):
                if mask[row, col]:
                    cx, cy = calibration.cell_center(col, row)
                    cv2.circle(vis, (cx, cy), 5, (0, 0, 255), -1)
    if output_path is not None:
        path = Path(output_path)
        path.parent.mkdir(parents=True, exist_ok=True)
        ok, encoded = cv2.imencode(".png", vis)
        if ok:
            encoded.tofile(str(path))
    return vis
