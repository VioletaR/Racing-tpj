"""Window, timing and asset-location constants."""

from __future__ import annotations

import os
from pathlib import Path

CAPTION = "Memory Lane — Micro Machines"

WINDOW_WIDTH = 1280
WINDOW_HEIGHT = 720
FPS = 60
STEP = 1.0 / 60.0
MAX_FRAME_DT = 0.25

BACKGROUND = (16, 16, 22)

ASSETS_ENV = "RACING_ASSETS"
DEFAULT_ASSETS = Path(__file__).resolve().parents[3] / "assets"


def assets_root() -> Path:
    """Directory holding tracks, sprites and data files."""
    override = os.environ.get(ASSETS_ENV)
    return Path(override) if override else DEFAULT_ASSETS


def tracks_dir() -> Path:
    return assets_root() / "tracks"


def saved_tracks_dir() -> Path:
    """Maps made in the editor: user data, kept apart from the shipped tracks."""
    return assets_root().parent / "saved_tracks"


NETWORK_PORT = 7777  # UDP port the host listens on


def networks_dir() -> Path:
    """Evolved drivers saved by the training screens (user data)."""
    return assets_root().parent / "saved_networks"


def recordings_dir() -> Path:
    """Champion replays saved next to the networks."""
    return assets_root().parent / "saved_recordings"


def sounds_dir() -> Path:
    """Generated WAV cues (scripts/gen_sounds.py writes these)."""
    return assets_root() / "sounds"


def controls_path() -> Path:
    """Where per-player key bindings are remembered between sessions."""
    return assets_root().parent / "controls.json"


def track_path(name: str) -> Path:
    return tracks_dir() / f"{name}.json"


def car_atlas_path() -> Path:
    return assets_root() / "sprites" / "sportscar_4colors.json"
