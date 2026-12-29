"""Sons do app - pacote NeverSink PoE 2 ("Lootfilter Pingy").

Os WAVs em `data/sounds/*.wav` (44,1 kHz, estéreo, 16-bit) foram decodificados
sem alteração dos MP3s originais do pacote de sons customizados do
NeverSink's Filter for PoE 2 (licença MIT, Copyright (c) 2026 NeverSink;
ver `data/sounds/LICENSE-NeverSink.txt` e `data/sounds/SOURCES.txt`).

Catálogo (`SOUND_KINDS`), nomes exibidos na interface:
- `ns_veryvaluable`  : Muito Valioso (alerta de valor máximo, tier S)
- `ns_maybevaluable` : Possível Valioso (alerta de alto valor, tier A)
- `ns_uniques`       : Únicos (valor notável, tier B)
- `ns_currency`      : Moeda (moedas comuns, tier C)
- `ns_highmaps`      : Mapas de Alto Tier (waystones valiosos)
- `ns_maps`          : Mapas (waystones comuns)
- `ns_chancing`      : Base de Chance (bases para Orb of Chance)
- `ns_leveling`      : Nivelamento (ping curto e sutil)
- `ns_placeholder`   : Placeholder (som de teste do pacote)

O volume é aplicado em Python sobre o PCM e cacheado em
`data/sounds/<kind>_v3_<pct>.wav`; no Windows toca de forma assíncrona via
`winsound` (em outros sistemas retorna False e o app segue normal).
"""

from __future__ import annotations

import io
import sys
import wave
from array import array
from functools import cache
from pathlib import Path

SAMPLE_RATE = 44100
#: Versão do cache de WAVs por volume; entra no nome do arquivo em cache.
SYNTH_VERSION = 3

SOUND_DIR = Path(__file__).resolve().parent / "data" / "sounds"

SOUND_KINDS: tuple[str, ...] = (
    "ns_veryvaluable",
    "ns_maybevaluable",
    "ns_uniques",
    "ns_currency",
    "ns_highmaps",
    "ns_maps",
    "ns_chancing",
    "ns_leveling",
    "ns_placeholder",
)
DEFAULT_HIGH_KIND = "ns_maybevaluable"
DEFAULT_MEDIUM_KIND = "ns_currency"
DEFAULT_RANK_KIND = "ns_uniques"
DEFAULT_CHAMPION_KIND = "ns_veryvaluable"
DEFAULT_COMPLETE_KIND = "ns_leveling"
DEFAULT_ALERT_KIND = "ns_highmaps"

_SOUND_FILES: dict[str, str] = {kind: f"{kind}.wav" for kind in SOUND_KINDS}


@cache
def _source_bytes(kind: str) -> bytes:
    path = SOUND_DIR / _SOUND_FILES[kind]
    if not path.exists():
        raise ValueError(f"arquivo de som ausente: {path}")
    return path.read_bytes()


def _scale_wav(data: bytes, gain: float) -> bytes:
    with wave.open(io.BytesIO(data), "rb") as source:
        channels = source.getnchannels()
        width = source.getsampwidth()
        rate = source.getframerate()
        frames = source.readframes(source.getnframes())
    if gain <= 0.0 or not frames:
        scaled = bytes(len(frames)) if gain <= 0.0 else frames
    else:
        samples = array("h")
        samples.frombytes(frames)
        if sys.byteorder != "little":
            samples.byteswap()
        for index, value in enumerate(samples):
            samples[index] = int(value * gain)
        if sys.byteorder != "little":
            samples.byteswap()
        scaled = samples.tobytes()
    buffer = io.BytesIO()
    with wave.open(buffer, "wb") as target:
        target.setnchannels(channels)
        target.setsampwidth(width)
        target.setframerate(rate)
        target.writeframes(scaled)
    return buffer.getvalue()


def normalize_sound_kind(value: object, default: str = DEFAULT_MEDIUM_KIND) -> str:
    text = str(value or "").strip().lower()
    return text if text in _SOUND_FILES else default


@cache
def sound_duration(kind: str) -> float:
    """Duração total (s) do som; 0 se desconhecido."""
    key = str(kind or "").strip().lower()
    if key not in _SOUND_FILES:
        return 0.0
    with wave.open(io.BytesIO(_source_bytes(key)), "rb") as handle:
        return handle.getnframes() / float(handle.getframerate())


def build_wav(kind: str, volume: float = 0.8) -> bytes:
    """Retorna o WAV (estéreo 16-bit) do som `kind`, escalado pelo volume (0..1)."""
    key = str(kind or "").strip().lower()
    if key not in _SOUND_FILES:
        raise ValueError(f"som desconhecido: {kind}")
    data = _source_bytes(key)
    gain = max(0.0, min(1.0, float(volume)))
    if gain >= 0.999:
        return data
    return _scale_wav(data, gain)


def ensure_wav(kind: str, volume: float, directory: Path) -> Path:
    key = str(kind or "").strip().lower()
    if key not in _SOUND_FILES:
        raise ValueError(f"som desconhecido: {kind}")
    directory.mkdir(parents=True, exist_ok=True)
    pct = int(round(max(0.0, min(1.0, float(volume))) * 100))
    path = directory / f"{key}_v{SYNTH_VERSION}_{pct}.wav"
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
