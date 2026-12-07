"""Saving and loading networks and their recordings, as plain JSON."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from racing.ai.evolution import Genome, check_genome
from racing.ai.network import LAYERS, perception_of


def save_network(
    path: Path,
    genome: Genome,
    meta: dict[str, Any],
    layers: tuple[int, ...] = LAYERS,
) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    payload = {
        "layers": list(layers),
        "perception": perception_of(layers),
        "genome": genome,
        "meta": meta,
    }
    path.write_text(json.dumps(payload, indent=1) + "\n", encoding="utf-8")


def load_network(
    path: Path,
) -> tuple[Genome, dict[str, Any], tuple[int, ...]] | None:
    try:
        payload = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None
    if not isinstance(payload, dict):
        return None
    raw_layers = payload.get("layers")
    if not isinstance(raw_layers, list) or len(raw_layers) < 2:
        return None
    if not all(isinstance(width, int) and width >= 1 for width in raw_layers):
        return None
    layers = tuple(raw_layers)
    genome = payload.get("genome")
    if not isinstance(genome, list):
        return None
    try:
        return check_genome(genome, layers), payload.get("meta") or {}, layers
    except (TypeError, ValueError):
        return None


def list_networks(folder: Path) -> list[Path]:
    """Saved drivers, oldest generation first."""
    if not folder.is_dir():
        return []
    return sorted(folder.glob("gen_*.json"))


def cycle_network(files: list[Path], current: Path | None, step: int = 1) -> Path | None:
    """Move the selection through the saved drivers; ``None`` means "newest"."""
    if not files:
        return None
    index = files.index(current) if current in files else len(files) - 1
    return files[(index + step) % len(files)]


def save_recording(path: Path, recording: dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(recording, separators=(",", ":")) + "\n", encoding="utf-8")


def load_recording(path: Path) -> dict[str, Any] | None:
    try:
        payload = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None
    return payload if isinstance(payload, dict) else None
