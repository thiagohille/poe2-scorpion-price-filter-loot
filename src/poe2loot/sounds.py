"""Sons do app (sintetizados em Python - sem arquivos externos).

Catálogo (`SOUND_KINDS`):
- `sparkle`  : brilho rápido de loot (estilo PoE 2, padrão do alerta 🟡)
- `medium`   : chime clássico de duas notas (alerta 🟡)
- `coin`     : moeda / Exalted (clink metálico curto)
- `high`     : fanfarra clássica (alerta 🟢)
- `divine`   : Divine Drop (arpejo cristalino ascendente, estilo PoE 2, padrão do 🟢)
- `podium`   : anúncio de pódio (novo 2º/3º no ranking histórico da liga)
- `champion` : fanfarra especial de campeão (novo Top 1 da liga)
- `tritone`  : toque clássico de notificação (padrão de "análises concluídas")
- `bell`     : sino de prata
- `harp`     : harpa etérea (arpejo suave)
- `coins`    : chuva de moedas (cascata de clinks metálicos)

No Windows toca de forma assíncrona via `winsound`; em outros sistemas retorna False (o app segue normal).
"""

from __future__ import annotations

import io
import math
import struct
import sys
import wave
from pathlib import Path

SAMPLE_RATE = 44100

# (frequência Hz, início s, duração s, amplitude)
_NOTE = tuple[float, float, float, float]

_CLASSIC_MEDIUM: tuple[_NOTE, ...] = (
    (659.25, 0.00, 0.30, 0.55),  # E5
    (987.77, 0.13, 0.42, 0.50),  # B5
    (1318.51, 0.13, 0.42, 0.14),  # E6 (brilho)
)
_CLASSIC_HIGH: tuple[_NOTE, ...] = (
    (523.25, 0.00, 0.18, 0.55),  # C5
    (659.25, 0.09, 0.18, 0.55),  # E5
    (783.99, 0.18, 0.18, 0.58),  # G5
    (1046.50, 0.27, 0.85, 0.62),  # C6
    (1318.51, 0.27, 0.85, 0.30),  # E6
    (1567.98, 0.27, 0.85, 0.26),  # G6
    (2093.00, 0.27, 0.70, 0.14),  # C7 (brilho)
)

# kind -> (notas, duração total em segundos)
_SOUNDS: dict[str, tuple[tuple[_NOTE, ...], float]] = {
    "medium": (_CLASSIC_MEDIUM, 0.58),
    "high": (_CLASSIC_HIGH, 1.16),
    "sparkle": (
        (
            (783.99, 0.00, 0.18, 0.34),  # G5
            (1046.50, 0.04, 0.22, 0.40),  # C6
            (1567.98, 0.08, 0.28, 0.36),  # G6
            (2093.00, 0.12, 0.36, 0.28),  # C7
            (2637.02, 0.16, 0.26, 0.12),  # E7 (faísca)
        ),
        0.52,
    ),
    "coin": (
        (
            (1046.50, 0.00, 0.20, 0.18),  # C6 (corpo)
            (1318.51, 0.00, 0.12, 0.34),  # E6
            (1760.00, 0.03, 0.18, 0.30),  # A6
            (2093.00, 0.11, 0.30, 0.42),  # C7
            (2793.83, 0.14, 0.24, 0.18),  # F7
        ),
        0.56,
    ),
    "divine": (
        (
            (587.33, 0.00, 0.30, 0.22),  # D5 (base calorosa)
            (1174.66, 0.04, 0.35, 0.30),  # D6
            (1479.98, 0.09, 0.35, 0.30),  # F#6
            (1760.00, 0.14, 0.38, 0.32),  # A6
            (2349.32, 0.19, 0.45, 0.26),  # D7
            (2959.96, 0.24, 0.55, 0.18),  # F#7 (shimmer)
            (4698.64, 0.28, 0.40, 0.08),  # D8 (faísca)
            (1174.66, 0.36, 1.00, 0.28),  # D6 (cauda)
            (1760.00, 0.36, 1.00, 0.16),  # A6 (cauda)
        ),
        1.42,
    ),
    "podium": (
        (
            (392.00, 0.00, 0.22, 0.30),  # G4
            (523.25, 0.12, 0.26, 0.38),  # C5
            (659.25, 0.24, 0.30, 0.42),  # E5
            (783.99, 0.36, 0.60, 0.46),  # G5
            (1567.98, 0.36, 0.55, 0.16),  # G6 (brilho metálico)
        ),
        0.96,
    ),
    "champion": (
        (
            (261.63, 0.00, 0.45, 0.22),  # C4 (fundação)
            (392.00, 0.00, 0.32, 0.24),  # G4
            (523.25, 0.14, 0.26, 0.34),  # C5
            (659.25, 0.26, 0.26, 0.36),  # E5
            (783.99, 0.38, 0.26, 0.38),  # G5
            (1046.50, 0.50, 0.42, 0.44),  # C6
            (523.25, 0.72, 1.05, 0.18),  # C5 (acorde final)
            (1046.50, 0.72, 1.05, 0.30),  # C6
            (1318.51, 0.72, 1.05, 0.24),  # E6
            (1567.98, 0.72, 1.05, 0.24),  # G6
            (2093.00, 0.72, 0.90, 0.18),  # C7
            (2637.02, 0.80, 0.75, 0.10),  # E7 (brilho)
        ),
        1.80,
    ),
    "tritone": (
        (
            (523.25, 0.00, 0.35, 0.16),  # C5 (corpo suave)
            (1046.50, 0.00, 0.20, 0.40),  # C6
            (1318.51, 0.12, 0.20, 0.42),  # E6
            (1567.98, 0.24, 0.56, 0.46),  # G6
            (3135.96, 0.24, 0.40, 0.10),  # G7 (brilho)
        ),
        0.86,
    ),
    "bell": (
        (
            (440.00, 0.00, 0.95, 0.20),  # A4 (corpo)
            (880.00, 0.00, 0.96, 0.36),  # A5
            (1318.51, 0.00, 0.84, 0.24),  # E6
            (1760.00, 0.00, 0.70, 0.16),  # A6
            (2637.02, 0.01, 0.50, 0.10),  # E7
        ),
        1.04,
    ),
    "harp": (
        (
            (392.00, 0.00, 0.30, 0.22),  # G4
            (523.25, 0.08, 0.32, 0.26),  # C5
            (659.25, 0.16, 0.34, 0.28),  # E5
            (783.99, 0.24, 0.38, 0.30),  # G5
            (1046.50, 0.32, 0.42, 0.32),  # C6
            (1318.51, 0.40, 0.66, 0.28),  # E6
            (1567.98, 0.40, 0.66, 0.18),  # G6
        ),
        1.12,
    ),
    "coins": (
        (
            (1567.98, 0.00, 0.12, 0.22),  # G6
            (2093.00, 0.05, 0.14, 0.26),  # C7
            (1760.00, 0.10, 0.13, 0.22),  # A6
            (2637.02, 0.15, 0.16, 0.24),  # E7
            (2093.00, 0.21, 0.15, 0.22),  # C7
            (3135.96, 0.26, 0.18, 0.20),  # G7
            (2349.32, 0.32, 0.22, 0.20),  # D7
            (2793.83, 0.37, 0.30, 0.16),  # F7
            (3520.00, 0.42, 0.32, 0.12),  # A7
        ),
        0.80,
    ),
    "alert": (
        (
            (659.25, 0.00, 0.16, 0.36),  # E5 (chamada curta)
            (880.00, 0.13, 0.44, 0.50),  # A5 (toque principal)
            (1760.00, 0.13, 0.26, 0.14),  # A6 (brilho metálico)
            (2637.02, 0.13, 0.16, 0.06),  # E7 (faísca)
        ),
        0.64,
    ),
}

SOUND_KINDS: tuple[str, ...] = (
    "sparkle",
    "medium",
    "coin",
    "bell",
    "high",
    "divine",
    "harp",
    "coins",
    "podium",
    "champion",
    "tritone",
    "alert",
)
DEFAULT_MEDIUM_KIND = "sparkle"
DEFAULT_HIGH_KIND = "divine"
DEFAULT_RANK_KIND = "podium"
DEFAULT_CHAMPION_KIND = "champion"
DEFAULT_COMPLETE_KIND = "tritone"
DEFAULT_ALERT_KIND = "alert"


def normalize_sound_kind(value: object, default: str = DEFAULT_MEDIUM_KIND) -> str:
    text = str(value or "").strip().lower()
    return text if text in _SOUNDS else default


def sound_duration(kind: str) -> float:
    """Duração total (s) do som; 0 se desconhecido."""
    entry = _SOUNDS.get(str(kind or "").strip().lower())
    return entry[1] if entry is not None else 0.0


def _render(notes: tuple[_NOTE, ...], total_seconds: float) -> bytes:
    total = int(SAMPLE_RATE * total_seconds)
    samples = [0.0] * total
    for freq, start, duration, amp in notes:
        begin = int(start * SAMPLE_RATE)
        length = int(duration * SAMPLE_RATE)
        attack = max(1, int(0.008 * SAMPLE_RATE))
        release = max(1, int(0.05 * SAMPLE_RATE))
        for i in range(length):
            idx = begin + i
            if idx >= total:
                break
            t = i / SAMPLE_RATE
            # envelope: ataque suave + decaimento exponencial + fade final
            if i < attack:
                env = i / attack
            else:
                env = math.exp(-3.2 * t / duration)
            if i > length - release:
                env *= max(0.0, (length - i) / release)
            # timbre de sino: fundamental + 2ª/3ª harmônicas mais fracas
            phase = 2.0 * math.pi * freq * t
            wave_value = math.sin(phase) + 0.32 * math.sin(2.0 * phase) + 0.12 * math.sin(3.0 * phase)
            samples[idx] += amp * env * wave_value
    out = bytearray()
    for value in samples:
        clamped = max(-1.0, min(1.0, value * 0.62))
        out += struct.pack("<h", int(clamped * 32767))
    return bytes(out)


def build_wav(kind: str, volume: float = 0.8) -> bytes:
    """Gera o WAV (mono 16-bit) do som `kind`, escalado pelo volume (0..1)."""
    key = str(kind or "").strip().lower()
    if key not in _SOUNDS:
        raise ValueError(f"som desconhecido: {kind}")
    notes, total_seconds = _SOUNDS[key]
    pcm = _render(notes, total_seconds)
    gain = max(0.0, min(1.0, float(volume)))
    if gain < 0.999:
        pcm = b"".join(
            struct.pack("<h", int(struct.unpack("<h", pcm[i : i + 2])[0] * gain)) for i in range(0, len(pcm), 2)
        )
    buffer = io.BytesIO()
    with wave.open(buffer, "wb") as handle:
        handle.setnchannels(1)
        handle.setsampwidth(2)
        handle.setframerate(SAMPLE_RATE)
        handle.writeframes(pcm)
    return buffer.getvalue()


def ensure_wav(kind: str, volume: float, directory: Path) -> Path:
    key = str(kind or "").strip().lower()
    if key not in _SOUNDS:
        raise ValueError(f"som desconhecido: {kind}")
    directory.mkdir(parents=True, exist_ok=True)
    pct = int(round(max(0.0, min(1.0, float(volume))) * 100))
    path = directory / f"{key}_{pct}.wav"
    if not path.exists():
        path.write_bytes(build_wav(key, volume))
    return path


def play_sound(kind: str, volume: float = 0.8, directory: Path | None = None) -> bool:
    """Toca o som em background (Windows/winsound). Retorna False se indisponível."""
    if sys.platform != "win32":
        return False
    try:
        import winsound

        base = directory if directory is not None else Path.cwd() / "data" / "sounds"
        path = ensure_wav(kind, volume, base)
        winsound.PlaySound(str(path), winsound.SND_FILENAME | winsound.SND_ASYNC | winsound.SND_NODEFAULT)
        return True
    except Exception:  # noqa: BLE001 - som é opcional
        return False
