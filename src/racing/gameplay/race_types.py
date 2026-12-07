"""Race rules types: phase names, respawn constants and entry records.

Kept apart from the :class:`~racing.gameplay.race.Race` object so the runtime
rules, the snapshot codec and the public module can all share them without
import cycles.
"""

from __future__ import annotations

from dataclasses import dataclass

from racing.world.track import Spawn

COUNTDOWN = "countdown"
RACING = "racing"
FINISHED = "finished"

PHASES = frozenset({COUNTDOWN, RACING, FINISHED})

PHASE_TRANSITIONS: dict[tuple[str, str], str] = {
    (COUNTDOWN, "go"): RACING,
    (RACING, "finish"): FINISHED,
}

RESPAWN_SCREEN_MARGIN = 70.0  # px inside the view border a respawn must land
RESPAWN_SAFE_GAP = 260.0  # px behind the pack: closer than this, restart in place
RESPAWN_LAG = 260.0  # px behind the leader for a rescue rejoin


@dataclass(frozen=True, slots=True)
class Respawn:
    """A planned rejoin: where, and the racing-line progress that goes with it."""

    spawn: Spawn
    progress: float


@dataclass(frozen=True, slots=True)
class RaceEntry:
    """One human player taking part: display label plus sprite palette."""

    label: str
    palette: str
