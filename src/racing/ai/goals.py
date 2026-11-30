"""What a training run is trying to achieve.

The perception may be the same; the objective changes which behaviour wins.
Every weight is a fraction of a lap, so a short oval and a long circuit judge
the same behaviour the same way.
"""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class Goal:
    name: str
    summary: str
    distance: float = 1.0  # per px of progress
    front: float = 0.06  # lap fractions per second spent leading
    kill: float = 0.15  # lap fractions per rival life taken
    life: float = 0.25  # lap fractions deducted per own life lost
    close: float = 0.0  # lap fractions per second spent near another car
    powerup: float = 0.05  # lap fractions per pickup used
    survive: float = 0.0  # lap fractions per life still held at the end
    finish: bool = True  # finishers rank above everyone, fastest first


NORMAL = Goal(
    name="normal",
    summary="race to the front: distance first, bonuses for leading, kills and pickups",
    powerup=0.05,
)

KILLING = Goal(
    name="killing",
    summary="hunt rivals: their lives are the prize, distance only gets you there",
    distance=0.4,
    front=0.02,
    kill=0.8,
    life=0.08,
    powerup=0.10,
    finish=False,
)

SAFE = Goal(
    name="safe",
    summary="survive: keep all three lives, winning is a bonus",
    distance=0.5,
    front=0.1,
    kill=0.0,
    life=1.5,
    survive=0.35,
    powerup=0.08,
    finish=False,
)

CLOSE = Goal(
    name="close",
    summary="stay in the pack: keep a rival within reach instead of running away",
    distance=0.5,
    front=0.03,
    kill=0.0,
    life=0.5,
    close=0.12,
    powerup=0.05,
    finish=False,
)

GOALS: tuple[Goal, ...] = (NORMAL, KILLING, SAFE, CLOSE)
GOALS_BY_NAME: dict[str, Goal] = {goal.name: goal for goal in GOALS}
