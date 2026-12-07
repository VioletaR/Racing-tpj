"""Race screen entry point.

The scene lives in :mod:`racing.scenes.race_scene`; the grid helpers live in
:mod:`racing.scenes.race_entries`. This module preserves the historical import
surface used by the other scenes and by the tests.
"""

from __future__ import annotations

from racing.scenes.race_entries import (
    BOT_PREFIX,
    PALETTES,
    bot_brains,
    build_local_entries,
)
from racing.scenes.race_networking import LOST_GRACE
from racing.scenes.race_presentation import MESSAGE_TTL
from racing.scenes.race_scene import RaceScene

__all__ = [
    "BOT_PREFIX",
    "LOST_GRACE",
    "MESSAGE_TTL",
    "PALETTES",
    "RaceScene",
    "bot_brains",
    "build_local_entries",
]
