"""Procedural sound effects, synthesised with the standard library.

Every non-engine cue is a short WAV generated from sines, saws and shaped noise.
That keeps the cues tweakable in code and lets `scripts/gen_sounds.py` rebuild
them at any time. The engine loops are the exception: they are a real CC0
recording, derived by `scripts/make_engine_loops.py` (see CREDITS.md).
"""

from __future__ import annotations

import math
import random
import struct
import wave
from collections.abc import Callable
from pathlib import Path

SAMPLE_RATE = 22050
TAU = math.tau

Sound = list[float]


def _render(duration: float, sample: Callable[[float], float]) -> Sound:
    count = max(1, int(SAMPLE_RATE * duration))
    return [sample(index / SAMPLE_RATE) for index in range(count)]


def _quiet(sound: Sound) -> Sound:
    """Short fades in and out so no one-shot starts or ends with a click."""
    fade = min(len(sound) // 4, int(SAMPLE_RATE * 0.006))
    result = list(sound)
    for index in range(fade):
        gain = index / fade
        result[index] *= gain
        result[-1 - index] *= gain
    return result


def _write(path: Path, sound: Sound) -> None:
    peak = max((abs(value) for value in sound), default=0.0)
    scale = 0.85 / peak if peak > 1e-6 else 1.0
    frames = b"".join(
        struct.pack("<h", int(max(-1.0, min(1.0, value * scale)) * 32767)) for value in sound
    )
    with wave.open(str(path), "wb") as handle:
        handle.setnchannels(1)
        handle.setsampwidth(2)
        handle.setframerate(SAMPLE_RATE)
        handle.writeframes(frames)


def blip(f0: float, f1: float, duration: float, wave_shape: str = "square") -> Sound:
    def sample(t: float) -> float:
        progress = t / duration
        freq = f0 + (f1 - f0) * progress
        phase = (freq * t) % 1.0
        raw = (1.0 if phase < 0.5 else -1.0) if wave_shape == "square" else math.sin(TAU * phase)
        envelope = (1.0 - progress) ** 2
        return raw * envelope

    return _quiet(_render(duration, sample))


def chord(frequencies: tuple[float, ...], duration: float, decay: float = 3.0) -> Sound:
    def sample(t: float) -> float:
        envelope = math.exp(-decay * t)
        return envelope * sum(math.sin(TAU * freq * t) for freq in frequencies) / len(frequencies)

    return _quiet(_render(duration, sample))


def noise_burst(duration: float, decay: float = 9.0, lowpass: float = 0.35, seed: int = 1) -> Sound:
    rng = random.Random(seed)
    state = 0.0
    count = max(1, int(SAMPLE_RATE * duration))
    samples: Sound = []
    for index in range(count):
        t = index / SAMPLE_RATE
        state = state * (1.0 - lowpass) + rng.uniform(-1.0, 1.0) * lowpass
        samples.append(state * math.exp(-decay * t))
    return _quiet(samples)


def crash(seed: int = 1) -> Sound:
    """A short scrape: filtered noise plus a low thud."""
    duration = 0.38
    hit = noise_burst(duration, decay=11.0, lowpass=0.5, seed=seed)
    thud = chord((78.0,), duration, decay=16.0)
    return _quiet([(a + 0.8 * b) for a, b in zip(hit, thud, strict=False)])


def explosion() -> Sound:
    duration = 0.75
    rumble = _render(
        duration, lambda t: math.sin(TAU * (120.0 - 60.0 * t) * t) * math.exp(-4.5 * t)
    )
    noise = noise_burst(duration, decay=5.5, lowpass=0.22, seed=7)
    return _quiet([(0.7 * a + 1.0 * b) for a, b in zip(rumble, noise, strict=False)])


def whoosh() -> Sound:
    duration = 0.45
    rng = random.Random(3)

    def sample(t: float) -> float:
        progress = t / duration
        bright = 0.15 + 0.75 * progress
        return rng.uniform(-1.0, 1.0) * bright * (1.0 - progress) ** 1.5

    return _quiet(_render(duration, sample))


def write_sounds(folder: Path) -> list[Path]:
    """Generate every cue; returns the files written."""
    folder.mkdir(parents=True, exist_ok=True)
    cues: dict[str, Sound] = {
        "ui_move": blip(820.0, 820.0, 0.05, "sine"),
        "ui_select": blip(980.0, 1320.0, 0.10),
        "ui_back": blip(620.0, 420.0, 0.09),
        "countdown": blip(660.0, 660.0, 0.14, "square"),
        "go": blip(880.0, 1320.0, 0.30, "square"),
        "lap": chord((1046.5, 1568.0), 0.30, decay=7.0),
        "finish": _render(0.9, lambda t: _fanfare(t)),
        "crash": crash(),
        "explosion": explosion(),
        "pickup": blip(880.0, 1480.0, 0.16, "sine"),
        "pickup_power": blip(660.0, 1760.0, 0.26, "sine"),
        "pickup_shield": chord((1200.0, 1800.0, 2400.0), 0.35, decay=9.0),
        "pickup_ghost": whoosh(),
        "life": chord((1318.5, 1760.0), 0.32, decay=6.0),
    }
    written: list[Path] = []
    for name, sound in cues.items():
        path = folder / f"{name}.wav"
        _write(path, _quiet(sound) if name != "finish" else sound)
        written.append(path)
    return written


def _fanfare(t: float) -> float:
    """Finish jingle: four rising notes."""
    notes = ((523.25, 0.0), (659.25, 0.22), (783.99, 0.44), (1046.5, 0.66))
    value = 0.0
    for frequency, start in notes:
        local = t - start
        if 0.0 <= local < 0.28:
            envelope = math.exp(-6.0 * local) * min(1.0, local / 0.01)
            value += envelope * math.sin(TAU * frequency * local)
    return value
