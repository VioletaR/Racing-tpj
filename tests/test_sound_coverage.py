"""Every shipped sound file must be reachable from the runtime code."""

from __future__ import annotations

import re
from pathlib import Path

from racing.audio.audio import (
    ENGINE_BANDS,
    PICKUP_SOUNDS,
    SOUND_NAMES,
    _band_for,
)
from racing.config import settings

ALL_NAMES = SOUND_NAMES + ENGINE_BANDS


def triggered_names() -> set[str]:
    """Every sound name the runtime code can ask the audio service for."""
    names: set[str] = set()
    scenes = Path(__file__).resolve().parents[1] / "src" / "racing" / "scenes"
    for path in scenes.glob("*.py"):
        text = path.read_text()
        names.update(re.findall(r'audio\.play\("(\w+)"', text))
        if "audio.ui_move()" in text:
            names.add("ui_move")
        if "audio.ui_select()" in text:
            names.add("ui_select")
        if "audio.ui_back()" in text:
            names.add("ui_back")
        if "audio.pickup(" in text:
            names.update(PICKUP_SOUNDS.values())
        if "audio.crash(" in text:
            names.add("crash")
            names.add("explosion")  # bomb / hot-potato crashes use the explosion cue
    names.update(_band_for(fraction / 100) for fraction in range(101))
    return names


def test_every_shipped_sound_has_a_trigger():
    """No WAV in assets/sounds without a code path that can play it."""
    registry = set(SOUND_NAMES) | set(ENGINE_BANDS)
    assert triggered_names() == registry


def test_the_shipped_assets_are_exactly_the_used_cues():
    """No missing cue, and no leftover file in assets/sounds."""
    folder = settings.sounds_dir()
    files = {path.stem for path in folder.glob("*.wav")}
    assert files == set(ALL_NAMES)
