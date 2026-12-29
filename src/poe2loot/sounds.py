"""Sons do app: pacote NeverSink PoE 2 + 6 opcoes classicas de sintese propria.

Pacote principal (padroes) - NeverSink's Filter for PoE 2, "Lootfilter Pingy"
(licenca MIT, Copyright (c) 2026 NeverSink; tags de album/artista
"Lootfilter Pingy" / "Vestige Ouroboros"). Os WAVs em `data/sounds/ns_*.wav`
(44,1 kHz, estereo, 16-bit) foram decodificados sem alteracao dos MP3s
originais em `data/sounds/upstream/` (ver `LICENSE-NeverSink.txt` e
`SOURCES.txt`). Chaves e papeis no filtro:
- `ns_veryvaluable`  : Muito Valioso (valor maximo, tier S) - padrao do Top 1
- `ns_maybevaluable` : Possivel Valioso (alto valor, tier A) - padrao de alto valor
- `ns_uniques`       : Unicos (valor notavel, tier B) - padrao do 2o/3o lugar
- `ns_currency`      : Moeda (moedas comuns, tier C) - padrao de valor medio
- `ns_highmaps`      : Mapas de Alto Tier - padrao de avisos do app
- `ns_maps`          : Mapas (waystones comuns)
- `ns_chancing`      : Base de Chance (bases para Orb of Chance)
- `ns_leveling`      : Nivelamento (ping curto) - padrao de analises concluidas
- `ns_placeholder`   : Placeholder (som de teste do pacote)

Opcoes classicas opcionais (sintese propria em Python, sem arquivos externos;
os 6 sons aprovados anteriormente): `sparkle` (Brilho), `medium` (Cristal),
`tritone` (Tres Notas), `bell` (Sino), `podium` (Podio) e `champion` (Campeao).

O volume e aplicado em Python sobre o PCM e cacheado em
`data/sounds/<kind>_v3_<pct>.wav`; no Windows toca de forma assincrona via
`winsound` (em outros sistemas retorna False e o app segue normal).
"""

from __future__ import annotations

import io
import math
import random
import sys
import wave
from array import array
from dataclasses import dataclass
from functools import cache
from pathlib import Path

SAMPLE_RATE = 44100
#: Versao do cache de WAVs por volume; entra no nome do arquivo em cache.
SYNTH_VERSION = 3

SOUND_DIR = Path(__file__).resolve().parent / "data" / "sounds"

_SAMPLE_KINDS: tuple[str, ...] = (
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
_CLASSIC_KINDS: tuple[str, ...] = (
    "sparkle",
    "medium",
    "tritone",
    "bell",
    "podium",
    "champion",
)
SOUND_KINDS: tuple[str, ...] = _SAMPLE_KINDS + _CLASSIC_KINDS

DEFAULT_HIGH_KIND = "ns_maybevaluable"
DEFAULT_MEDIUM_KIND = "ns_currency"
DEFAULT_RANK_KIND = "ns_uniques"
DEFAULT_CHAMPION_KIND = "ns_veryvaluable"
DEFAULT_COMPLETE_KIND = "ns_leveling"
DEFAULT_ALERT_KIND = "ns_highmaps"

_SOUND_FILES: dict[str, str] = {kind: f"{kind}.wav" for kind in _SAMPLE_KINDS}


# --------------------------------------------------------------------------- #
# Pacote NeverSink: WAVs reais embutidos (44,1 kHz, estereo, 16-bit)
# --------------------------------------------------------------------------- #
@cache
def _source_bytes(kind: str) -> bytes:
    path = SOUND_DIR / _SOUND_FILES[kind]
    if not path.exists():
        raise ValueError(f"arquivo de som ausente: {path}")
    return path.read_bytes()


def _scale_sample_wav(data: bytes, gain: float) -> bytes:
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


# --------------------------------------------------------------------------- #
# Opcoes classicas: sintese original (mono 16-bit), somente os 6 aprovados
# --------------------------------------------------------------------------- #
_SEMITONES = {"C": 0, "C#": 1, "D": 2, "D#": 3, "E": 4, "F": 5, "F#": 6, "G": 7, "G#": 8, "A": 9, "A#": 10, "B": 11}


def _hz(note: str) -> float:
    """Frequencia (Hz) de uma nota tipo 'C6', 'F#5' (temperamento igual, A4=440)."""
    name, octave = note[:-1], int(note[-1])
    midi = 12 * (octave + 1) + _SEMITONES[name]
    return 440.0 * (2.0 ** ((midi - 69) / 12.0))


@dataclass(frozen=True)
class Event:
    """Um evento de sintese: voz, frequencia, inicio/duracao (s), amplitude e parametros."""

    voice: str
    freq: float
    start: float
    dur: float
    amp: float
    attack: float = 0.004
    decay: float = 5.0
    ratio: float = 3.0
    index: float = 1.2
    detune: float = 0.004
    partial: float = 0.5


@cache
def _render_synth(kind: str) -> bytes:
    total_seconds, events = _SYNTH_SONGS[kind]
    total = int(SAMPLE_RATE * total_seconds)
    mix = [0.0] * total
    for event in events:
        _add_event(mix, event)

    # Reverb/ambiente: ecos multi-tap com passa-baixa (cauda escura e suave).
    dry = list(mix)
    for delay_ms, gain in ((29, 0.22), (47, 0.16), (79, 0.12), (127, 0.085), (191, 0.055)):
        delay = int(SAMPLE_RATE * delay_ms / 1000.0)
        if delay >= total:
            continue
        lowpass = 0.0
        alpha = 0.34
        for i in range(delay, total):
            lowpass += alpha * (dry[i - delay] - lowpass)
            mix[i] += gain * lowpass

    # Normaliza para pico ~0.9, com saturacao suave (calor) e fades nas pontas.
    peak = max((abs(value) for value in mix), default=0.0)
    if peak > 0:
        scale = 0.9 / peak
        drive = math.tanh(1.25)
        for i in range(total):
            mix[i] = math.tanh(mix[i] * scale * 1.25) / drive
    fade_in = max(1, int(0.002 * SAMPLE_RATE))
    fade_out = max(1, int(0.025 * SAMPLE_RATE))
    for i in range(min(fade_in, total)):
        mix[i] *= i / fade_in
    for i in range(min(fade_out, total)):
        mix[total - 1 - i] *= i / fade_out

    pcm = array("h")
    for value in mix:
        clamped = max(-1.0, min(1.0, value))
        pcm.append(int(clamped * 32767))
    return pcm.tobytes()


def _add_event(mix: list[float], ev: Event) -> None:
    total = len(mix)
    begin = int(SAMPLE_RATE * ev.start)
    length = min(int(SAMPLE_RATE * ev.dur), total - begin)
    if length <= 0:
        return
    attack = max(1, int(SAMPLE_RATE * ev.attack))
    release = max(1, int(0.035 * SAMPLE_RATE))
    two_pi = 2.0 * math.pi
    voice = ev.voice

    if voice == "noise":
        rng = random.Random(7919 + int(ev.start * 10000) + int(ev.freq))
        alpha = max(0.02, min(0.95, ev.partial))
        lowpass = 0.0
        for i in range(length):
            t = i / SAMPLE_RATE
            env = (i / attack) if i < attack else math.exp(-ev.decay * t / ev.dur)
            if length - i < release:
                env *= (length - i) / release
            white = rng.uniform(-1.0, 1.0)
            lowpass += alpha * (white - lowpass)
            mix[begin + i] += ev.amp * env * lowpass
        return

    if voice == "pad":
        detune = ev.detune
        for i in range(length):
            t = i / SAMPLE_RATE
            if i < attack:
                env = 0.5 - 0.5 * math.cos(math.pi * i / attack)
            elif length - i < release:
                env = 0.5 - 0.5 * math.cos(math.pi * (length - i) / release)
            else:
                env = 1.0
            # vibrato suave (0,15%) e tres camadas levemente desafinadas
            vibrato = 1.0 + 0.0015 * math.sin(two_pi * 4.6 * t)
            phase = two_pi * ev.freq * t * vibrato
            wave = (
                math.sin(phase)
                + 0.55 * math.sin(phase * (1.0 + detune))
                + 0.55 * math.sin(phase * (1.0 - detune))
                + 0.14 * math.sin(phase * 2.0)
                + 0.05 * math.sin(phase * 3.0)
            )
            mix[begin + i] += ev.amp * env * wave * 0.42
        return

    if voice == "sub":
        for i in range(length):
            t = i / SAMPLE_RATE
            if i < attack:
                env = i / attack
            else:
                env = math.exp(-ev.decay * t / ev.dur)
            if length - i < release:
                env *= (length - i) / release
            phase = two_pi * ev.freq * t
            wave = math.sin(phase) + 0.16 * math.sin(2.0 * phase)
            mix[begin + i] += ev.amp * env * wave
        return

    if voice == "mallet":
        ratio = ev.ratio
        for i in range(length):
            t = i / SAMPLE_RATE
            if i < attack:
                env = i / attack
            else:
                env = math.exp(-ev.decay * t / ev.dur)
            if length - i < release:
                env *= (length - i) / release
            phase = two_pi * ev.freq * t
            mod_index = ev.index * math.exp(-t * ev.decay * 1.9 / ev.dur)
            body = math.sin(phase + mod_index * math.sin(phase * ratio))
            warm = 0.22 * math.sin(phase * 0.5 + 0.4)
            mix[begin + i] += ev.amp * env * (0.82 * body + warm)
        return

    # voice == "glass": parciais inarmonicos de sino/cristal, com leve coro
    partials = ((1.0, 1.0, 1.0), (2.0, 0.26, 1.75), (2.76, 0.16, 2.5), (4.07, 0.09, 3.4), (5.4, 0.05, 4.4))
    for i in range(length):
        t = i / SAMPLE_RATE
        if i < attack:
            env = i / attack
        else:
            env = math.exp(-ev.decay * 0.65 * t / ev.dur)
        if length - i < release:
            env *= (length - i) / release
        phase = two_pi * ev.freq * t
        wave = 0.0
        for mult, amp, damp in partials:
            p_env = math.exp(-ev.decay * (damp - 0.65) * 0.55 * t / ev.dur)
            wave += amp * p_env * math.sin(phase * mult)
        # camada ligeiramente desafinada para um brilho "chorus"
        wave += 0.32 * math.sin(phase * (1.0 + ev.detune))
        mix[begin + i] += ev.amp * env * wave * 0.68


def _m(freq: float, start: float, dur: float, amp: float, **kw: float) -> Event:
    return Event("mallet", freq, start, dur, amp, **kw)


def _g(freq: float, start: float, dur: float, amp: float, **kw: float) -> Event:
    return Event("glass", freq, start, dur, amp, **kw)


def _pad(freq: float, start: float, dur: float, amp: float, **kw: float) -> Event:
    return Event("pad", freq, start, dur, amp, **kw)


def _sub(freq: float, start: float, dur: float, amp: float, **kw: float) -> Event:
    return Event("sub", freq, start, dur, amp, **kw)


def _air(start: float, dur: float, amp: float, **kw: float) -> Event:
    return Event("noise", 0.0, start, dur, amp, **kw)


def _build_songs() -> tuple[dict[str, tuple[float, tuple[Event, ...]]], dict[str, float]]:
    songs: dict[str, tuple[float, tuple[Event, ...]]] = {
        # ping curto e moderno de loot (3 notas cristalinas + ar)
        "sparkle": (
            0.62,
            (
                _g(_hz("C6"), 0.00, 0.46, 0.52, decay=6.0, attack=0.003),
                _g(_hz("G6"), 0.055, 0.42, 0.40, decay=6.5, attack=0.003),
                _g(_hz("C7"), 0.11, 0.38, 0.26, decay=7.0, attack=0.003),
                _g(_hz("E7"), 0.16, 0.30, 0.12, decay=8.0, attack=0.003),
                _air(0.0, 0.14, 0.055, attack=0.002, decay=26, partial=0.72),
            ),
        ),
        # chime suave de duas notas (madeira + vidro)
        "medium": (
            0.58,
            (
                _m(_hz("E5"), 0.00, 0.34, 0.52, ratio=3.01, index=0.9, decay=5.5, attack=0.005),
                _g(_hz("E5"), 0.00, 0.34, 0.16, decay=7.0, attack=0.004),
                _m(_hz("B5"), 0.12, 0.42, 0.46, ratio=3.02, index=1.0, decay=5.8, attack=0.005),
                _g(_hz("B6"), 0.12, 0.38, 0.10, decay=8.0, attack=0.004),
                _sub(_hz("E4"), 0.00, 0.30, 0.12, decay=4.0, attack=0.008),
            ),
        ),
        # sino moderno com corpo e cauda longa
        "bell": (
            1.06,
            (
                _air(0.0, 0.05, 0.07, attack=0.001, decay=45, partial=0.6),
                _g(_hz("A5"), 0.00, 1.0, 0.46, decay=4.2, attack=0.005, detune=0.005),
                _m(_hz("A4"), 0.00, 0.85, 0.34, ratio=2.0, index=1.1, decay=4.6, attack=0.006),
                _g(_hz("E6"), 0.006, 0.86, 0.15, decay=5.0, attack=0.004),
                _sub(_hz("A3"), 0.00, 0.70, 0.12, decay=3.2, attack=0.01),
            ),
        ),
        # anuncio de podio (2o/3o): motivo ascendente quente com sino
        "podium": (
            0.94,
            (
                _pad(_hz("C4"), 0.00, 0.90, 0.14, attack=0.09, detune=0.006),
                _m(_hz("G4"), 0.00, 0.30, 0.42, ratio=3.0, index=0.9, decay=6.0),
                _m(_hz("C5"), 0.12, 0.32, 0.44, ratio=3.0, index=1.0, decay=5.8),
                _m(_hz("E5"), 0.24, 0.36, 0.46, ratio=3.0, index=1.0, decay=5.4),
                _g(_hz("G5"), 0.36, 0.56, 0.44, decay=4.8, attack=0.004),
                _m(_hz("G5"), 0.36, 0.54, 0.34, ratio=2.01, index=0.9, decay=4.6),
                _g(_hz("D6"), 0.365, 0.52, 0.14, decay=5.5, attack=0.004),
                _sub(_hz("C3"), 0.34, 0.52, 0.14, decay=2.8, attack=0.012),
            ),
        ),
        # campeao da liga (Top 1): fanfarra moderna com acorde final amplo
        "champion": (
            1.78,
            (
                _sub(_hz("C3"), 0.00, 1.6, 0.18, decay=1.8, attack=0.02),
                _pad(_hz("C4"), 0.00, 1.72, 0.16, attack=0.14, detune=0.007),
                _pad(_hz("G4"), 0.06, 1.66, 0.14, attack=0.16, detune=0.007),
                _pad(_hz("E5"), 0.46, 1.28, 0.12, attack=0.14, detune=0.007),
                _m(_hz("C5"), 0.00, 0.36, 0.42, ratio=3.0, index=0.9, decay=5.5),
                _m(_hz("E5"), 0.12, 0.36, 0.44, ratio=3.0, index=1.0, decay=5.5),
                _m(_hz("G5"), 0.24, 0.38, 0.46, ratio=3.01, index=1.0, decay=5.2),
                _g(_hz("C6"), 0.36, 0.48, 0.44, decay=4.8, attack=0.004),
                _g(_hz("C6"), 0.54, 1.10, 0.42, decay=3.6, attack=0.005),
                _m(_hz("C6"), 0.54, 1.06, 0.36, ratio=2.01, index=0.9, decay=3.4),
                _g(_hz("E6"), 0.55, 1.02, 0.24, decay=3.8, attack=0.005),
                _g(_hz("G6"), 0.56, 0.98, 0.20, decay=4.0, attack=0.005),
                _g(_hz("C7"), 0.60, 0.88, 0.12, decay=4.6, attack=0.005),
                _air(0.52, 0.75, 0.05, attack=0.06, decay=6.0, partial=0.64),
            ),
        ),
        # tres notas ascendentes suaves
        "tritone": (
            0.86,
            (
                _m(_hz("C5"), 0.00, 0.40, 0.16, ratio=2.0, index=0.8, decay=5.5),
                _g(_hz("C6"), 0.00, 0.46, 0.40, decay=6.0, attack=0.004),
                _g(_hz("E6"), 0.11, 0.48, 0.40, decay=6.0, attack=0.004),
                _g(_hz("G6"), 0.22, 0.56, 0.42, decay=5.4, attack=0.004),
                _air(0.20, 0.34, 0.035, attack=0.05, decay=12, partial=0.55),
            ),
        ),
    }
    durations = {key: entry[0] for key, entry in songs.items()}
    return songs, durations


_SYNTH_SONGS, _SYNTH_DURATIONS = _build_songs()


def _build_synth_wav(kind: str, volume: float) -> bytes:
    base = array("h")
    base.frombytes(_render_synth(kind))
    gain = max(0.0, min(1.0, float(volume)))
    if gain >= 0.999:
        pcm = base
    elif gain <= 0.0:
        pcm = array("h", [0]) * len(base)
    else:
        pcm = array("h", (int(sample * gain) for sample in base))
    buffer = io.BytesIO()
    with wave.open(buffer, "wb") as handle:
        handle.setnchannels(1)
        handle.setsampwidth(2)
        handle.setframerate(SAMPLE_RATE)
        handle.writeframes(pcm.tobytes())
    return buffer.getvalue()


# --------------------------------------------------------------------------- #
# API publica
# --------------------------------------------------------------------------- #
def normalize_sound_kind(value: object, default: str = DEFAULT_MEDIUM_KIND) -> str:
    text = str(value or "").strip().lower()
    return text if text in SOUND_KINDS else default


@cache
def sound_duration(kind: str) -> float:
    """Duracao total (s) do som; 0 se desconhecido."""
    key = str(kind or "").strip().lower()
    if key in _SYNTH_DURATIONS:
        return _SYNTH_DURATIONS[key]
    if key in _SOUND_FILES:
        with wave.open(io.BytesIO(_source_bytes(key)), "rb") as handle:
            return handle.getnframes() / float(handle.getframerate())
    return 0.0


def build_wav(kind: str, volume: float = 0.8) -> bytes:
    """WAV (16-bit PCM) do som `kind`, escalado pelo volume (0..1)."""
    key = str(kind or "").strip().lower()
    if key in _SOUND_FILES:
        data = _source_bytes(key)
        gain = max(0.0, min(1.0, float(volume)))
        return data if gain >= 0.999 else _scale_sample_wav(data, gain)
    if key in _SYNTH_SONGS:
        return _build_synth_wav(key, volume)
    raise ValueError(f"som desconhecido: {kind}")


def ensure_wav(kind: str, volume: float, directory: Path) -> Path:
    key = str(kind or "").strip().lower()
    if key not in SOUND_KINDS:
        raise ValueError(f"som desconhecido: {kind}")
    directory.mkdir(parents=True, exist_ok=True)
    pct = int(round(max(0.0, min(1.0, float(volume))) * 100))
    path = directory / f"{key}_v{SYNTH_VERSION}_{pct}.wav"
    if not path.exists():
        path.write_bytes(build_wav(key, volume))
    return path


def play_sound(kind: str, volume: float = 0.8, directory: Path | None = None) -> bool:
    """Toca o som em background (Windows/winsound). Retorna False se indisponivel."""
    if sys.platform != "win32":
        return False
    try:
        import winsound

        base = directory if directory is not None else Path.cwd() / "data" / "sounds"
        path = ensure_wav(kind, volume, base)
        winsound.PlaySound(str(path), winsound.SND_FILENAME | winsound.SND_ASYNC | winsound.SND_NODEFAULT)
        return True
    except Exception:  # noqa: BLE001 - som e opcional
        return False
