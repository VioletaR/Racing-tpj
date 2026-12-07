"""Derive the engine loops from a recorded car engine.

Source: "Car Accelerating2" by enric592 on Freesound
(https://freesound.org/people/enric592/sounds/185726/), licensed CC-BY 4.0.
A 2.18 s take of a car motor accelerating in a shopping-mall car park; the
project owner supplied the low-quality MP3 preview of it.

Six pitch variants are derived from one steady window of that take, so the
car's note climbs in six steps as it accelerates. For each ratio the window is
resampled to 22050 Hz mono, the loop seam is crossfaded and the peak normalised.
Output: assets/sounds/engine_0.wav … engine_5.wav.

Usage:
    uv run python scripts/make_engine_loops.py --source ~/Downloads/185726_2530925-lq.mp3

Any format ffmpeg can read works; `--start` / `--length` pick the steady part.
"""

from __future__ import annotations

import argparse
import shutil
import struct
import subprocess
import sys
import tempfile
import wave
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SOUNDS = ROOT / "assets" / "sounds"

OUTPUT_RATE = 22050
START_SECONDS = 0.40  # the steadiest second of the take
LENGTH_SECONDS = 1.0
CROSSFADE_SECONDS = 0.04
PEAK = 0.85
BAND_RATIOS = (0.55, 0.68, 0.82, 0.96, 1.10, 1.25)


def decode(path: Path) -> Path:
    """Convert any audio file to a mono 22050 Hz WAV via ffmpeg."""
    if path.suffix.lower() == ".wav":
        return path
    if shutil.which("ffmpeg") is None:
        raise SystemExit("ffmpeg is needed to read non-WAV sources")
    with tempfile.NamedTemporaryFile(suffix=".wav", delete=False) as handle:
        target = Path(handle.name)
    subprocess.run(
        [
            "ffmpeg",
            "-v",
            "error",
            "-y",
            "-i",
            str(path),
            "-ac",
            "1",
            "-ar",
            str(OUTPUT_RATE),
            "-c:a",
            "pcm_s16le",
            str(target),
        ],
        check=True,
    )
    return target


def read_mono(path: Path) -> tuple[list[float], int]:
    with wave.open(str(path), "rb") as handle:
        channels = handle.getnchannels()
        width = handle.getsampwidth()
        rate = handle.getframerate()
        raw = handle.readframes(handle.getnframes())
    if width != 2:
        raise SystemExit(f"{path.name}: expected 16-bit PCM after decoding")
    samples = [
        int.from_bytes(raw[index : index + 2], "little", signed=True) / 32768.0
        for index in range(0, len(raw), 2)
    ]
    if channels > 1:
        samples = [
            sum(samples[index : index + channels]) / channels
            for index in range(0, len(samples), channels)
        ]
    return samples, rate


def resample(samples: list[float], rate: int, target: int) -> list[float]:
    if rate == target:
        return samples
    count = int(len(samples) * target / rate)
    step = rate / target
    return [samples[min(len(samples) - 1, int(index * step))] for index in range(count)]


def pitch(samples: list[float], ratio: float) -> list[float]:
    """Play the window `ratio` times faster: length / ratio, pitch * ratio."""
    count = max(2, int(len(samples) / ratio))
    return [samples[min(len(samples) - 1, int(index * ratio))] for index in range(count)]


def loopify(samples: list[float], rate: int) -> list[float]:
    """Crossfade the tail into the head so the wrap-around has no click."""
    fade = max(1, int(rate * CROSSFADE_SECONDS))
    fade = min(fade, len(samples) // 2)
    head = samples[:fade]
    tail = samples[-fade:]
    blended = [
        tail[index] * (1.0 - index / fade) + head[index] * (index / fade) for index in range(fade)
    ]
    return blended + samples[fade:-fade]


def write(path: Path, samples: list[float], rate: int) -> None:
    peak = max((abs(value) for value in samples), default=0.0)
    scale = PEAK / peak if peak > 1e-6 else 1.0
    frames = b"".join(
        struct.pack("<h", int(max(-1.0, min(1.0, value * scale)) * 32767)) for value in samples
    )
    with wave.open(str(path), "wb") as handle:
        handle.setnchannels(1)
        handle.setsampwidth(2)
        handle.setframerate(rate)
        handle.writeframes(frames)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source", type=Path, required=True, help="the recorded engine take")
    parser.add_argument("--start", type=float, default=START_SECONDS, help="window start (s)")
    parser.add_argument("--length", type=float, default=LENGTH_SECONDS, help="window length (s)")
    arguments = parser.parse_args()

    raw, rate = read_mono(decode(arguments.source))
    start = int(arguments.start * rate)
    length = int(arguments.length * rate)
    window = raw[start : start + length]
    if len(window) < length // 2:
        raise SystemExit("window runs past the end of the recording")

    SOUNDS.mkdir(parents=True, exist_ok=True)
    for index, ratio in enumerate(BAND_RATIOS):
        shifted = resample(pitch(window, ratio), rate, OUTPUT_RATE)
        destination = SOUNDS / f"engine_{index}.wav"
        write(destination, loopify(shifted, OUTPUT_RATE), OUTPUT_RATE)
        duration = len(loopify(shifted, OUTPUT_RATE)) / OUTPUT_RATE
        print(
            f"{destination.name}: {duration:.2f}s pitch x{ratio:.2f} "
            f"-> {destination.stat().st_size} bytes"
        )


if __name__ == "__main__":
    sys.exit(main())
