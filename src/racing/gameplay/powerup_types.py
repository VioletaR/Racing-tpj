"""Power-up kinds and the plain records the director manipulates.

Keeping the enum and the two dataclasses here means the director and the public
module can share them without a cycle, and renderers can import just the kinds.
"""

from __future__ import annotations

from dataclasses import dataclass
from enum import StrEnum

from racing.core.vec2 import Vec2

BOMB_REASON = "bomb"
MAX_PUDDLES = 12  # bounds the replicated state (and the snapshot size)


class PowerUpKind(StrEnum):
    SPEED = "speed"  # local speed-up
    GLOBAL = "global"  # everyone, really fast
    STICKY = "sticky"  # a puddle left behind for the others
    LIFE = "life"
    BOMB = "bomb"
    SHIELD = "shield"  # absorb the next crash
    GHOST = "ghost"  # pass through cars and blocks
    LIGHTNING = "lightning"  # everyone else is stuck for a moment


ZONE_CYCLE: tuple[PowerUpKind, ...] = (
    PowerUpKind.SPEED,
    PowerUpKind.STICKY,
    PowerUpKind.GLOBAL,
    PowerUpKind.LIFE,
    PowerUpKind.BOMB,
    PowerUpKind.SHIELD,
    PowerUpKind.GHOST,
    PowerUpKind.LIGHTNING,
)


@dataclass(slots=True)
class Zone:
    """One pickup spot on the racing line."""

    position: Vec2
    kind: PowerUpKind
    cooldown: float = 0.0


@dataclass(slots=True)
class Puddle:
    """Sticky patch left by a player, slowing whoever drives into it."""

    position: Vec2
    remaining: float
    owner: int
    grace: float
