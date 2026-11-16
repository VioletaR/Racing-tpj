"""Camera: a pure function of world state. It never mutates entities.

The view is fixed at one world pixel per screen pixel (crisp pixel art, no
scaling) and follows the leader. That is deliberate: falling off the back of the
screen costs a life, so the picture and the elimination rule share one source of
truth through :class:`View`.
"""

from __future__ import annotations

import math
from dataclasses import dataclass

from racing.config.tuning import CameraTuning
from racing.core.vec2 import Vec2


@dataclass(slots=True)
class View:
    """Axis-aligned world-space rectangle."""

    x: float
    y: float
    width: float
    height: float

    @property
    def center(self) -> Vec2:
        return Vec2(self.x + self.width / 2, self.y + self.height / 2)

    @property
    def right(self) -> float:
        return self.x + self.width

    @property
    def bottom(self) -> float:
        return self.y + self.height

    def contains(self, position: Vec2, margin: float = 0.0) -> bool:
        return (
            self.x - margin <= position.x <= self.right + margin
            and self.y - margin <= position.y <= self.bottom + margin
        )

    def as_rect(self) -> tuple[int, int, int, int]:
        return (round(self.x), round(self.y), round(self.width), round(self.height))


class Camera:
    """Follows a single target (the race leader), smoothed and clamped to the map."""

    def __init__(self, width: int, height: int, tuning: CameraTuning) -> None:
        self._width = float(width)
        self._height = float(height)
        self._tuning = tuning
        self._center = Vec2(width / 2, height / 2)
        self.view = View(0.0, 0.0, self._width, self._height)

    def snap(self, target: Vec2 | None, world_width: int, world_height: int) -> None:
        if target is None:
            return
        self._center = target
        self._apply(world_width, world_height)

    def update(self, target: Vec2 | None, world_width: int, world_height: int, dt: float) -> None:
        if target is None:
            return
        if not self.view.contains(target):
            # The target left the frame (new leader, respawn): reacquire at once
            # instead of gliding across the map.
            self._center = target
            self._apply(world_width, world_height)
            return
        factor = 1.0 - math.exp(-self._tuning.follow_speed * dt)
        self._center = Vec2.lerp(self._center, target, factor)
        self._apply(world_width, world_height)

    def contains(self, position: Vec2) -> bool:
        return self.view.contains(position)

    def _apply(self, world_width: int, world_height: int) -> None:
        x = self._center.x - self._width / 2
        y = self._center.y - self._height / 2
        x = (
            (world_width - self._width) / 2
            if self._width >= world_width
            else min(max(x, 0.0), world_width - self._width)
        )
        y = (
            (world_height - self._height) / 2
            if self._height >= world_height
            else min(max(y, 0.0), world_height - self._height)
        )
        self.view = View(x, y, self._width, self._height)
