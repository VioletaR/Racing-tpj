"""Immutable 2D vector used by every layer except rendering."""

from __future__ import annotations

import math
from dataclasses import dataclass

_TAU = math.tau


@dataclass(frozen=True, slots=True)
class Vec2:
    """A point or a direction in world pixels.

    Angles are radians measured from the +x axis, growing clockwise on screen
    (screen y points down), which is the same convention as the car heading.
    """

    x: float = 0.0
    y: float = 0.0

    def __add__(self, other: Vec2) -> Vec2:
        return Vec2(self.x + other.x, self.y + other.y)

    def __sub__(self, other: Vec2) -> Vec2:
        return Vec2(self.x - other.x, self.y - other.y)

    def __mul__(self, scalar: float) -> Vec2:
        return Vec2(self.x * scalar, self.y * scalar)

    def __rmul__(self, scalar: float) -> Vec2:
        return self * scalar

    def __truediv__(self, scalar: float) -> Vec2:
        if scalar == 0:
            raise ZeroDivisionError("Vec2 divided by zero")
        return Vec2(self.x / scalar, self.y / scalar)

    def __neg__(self) -> Vec2:
        return Vec2(-self.x, -self.y)

    def length(self) -> float:
        return math.hypot(self.x, self.y)

    def length_squared(self) -> float:
        return self.x * self.x + self.y * self.y

    def dot(self, other: Vec2) -> float:
        return self.x * other.x + self.y * other.y

    def normalized(self) -> Vec2:
        magnitude = self.length()
        return self / magnitude if magnitude else Vec2()

    def perpendicular(self) -> Vec2:
        """Rotate 90 degrees clockwise (screen space)."""
        return Vec2(-self.y, self.x)

    def rotated(self, angle: float) -> Vec2:
        cos_a, sin_a = math.cos(angle), math.sin(angle)
        return Vec2(self.x * cos_a - self.y * sin_a, self.x * sin_a + self.y * cos_a)

    def angle(self) -> float:
        return math.atan2(self.y, self.x)

    def clamped_length(self, maximum: float) -> Vec2:
        magnitude = self.length()
        return self * (maximum / magnitude) if magnitude > maximum else self

    @classmethod
    def from_angle(cls, angle: float, magnitude: float = 1.0) -> Vec2:
        return Vec2(math.cos(angle) * magnitude, math.sin(angle) * magnitude)

    @classmethod
    def lerp(cls, start: Vec2, end: Vec2, factor: float) -> Vec2:
        return start + (end - start) * factor


def wrap_angle(angle: float) -> float:
    """Wrap an angle into ``[-pi, pi)``."""
    return (angle + math.pi) % _TAU - math.pi
