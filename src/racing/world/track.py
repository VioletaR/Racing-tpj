"""Static race data: the map, where cars start, and the racing line.

The centreline is the authoritative ordering of the circuit: a closed polyline
with precomputed arc lengths. "Who is in front" is a distance along it, which
works on any layout — including maps that cross over themselves, where
checkpoint index arithmetic cannot tell "3 behind" from "13 ahead".
"""

from __future__ import annotations

import math
from bisect import bisect_right
from dataclasses import dataclass, field

from racing.core.vec2 import Vec2
from racing.world.tilemap import TileMap

SEARCH_SPAN = 24  # segments either side of the previous position (~480px)
STALE_HINT = 250.0  # px: a car this far from its hinted lane is a stale hint


@dataclass(frozen=True, slots=True)
class Spawn:
    position: Vec2
    heading: float  # radians, 0 = +x


@dataclass(slots=True)
class Track:
    name: str
    tiles: TileMap
    spawns: tuple[Spawn, ...]
    centerline: tuple[Vec2, ...]
    half_width: float = 129.6  # px from the line to the edge of the tarmac
    _cumulative: tuple[float, ...] = field(init=False, repr=False)
    _length: float = field(init=False, repr=False)

    def __post_init__(self) -> None:
        if not self.spawns:
            raise ValueError("track needs at least one spawn")
        if len(self.centerline) < 8:
            raise ValueError("track needs a centreline of at least 8 points")
        cumulative: list[float] = []
        total = 0.0
        for index, point in enumerate(self.centerline):
            if index:
                total += (point - self.centerline[index - 1]).length()
            cumulative.append(total)
        total += (self.centerline[-1] - self.centerline[0]).length()
        if total <= 0.0:
            raise ValueError("track centreline has no length")
        self._cumulative = tuple(cumulative)
        self._length = total

    @property
    def width_px(self) -> int:
        return self.tiles.width_px

    @property
    def height_px(self) -> int:
        return self.tiles.height_px

    @property
    def length(self) -> float:
        """Lap length in px."""
        return self._length

    def spawn(self, index: int) -> Spawn:
        return self.spawns[index % len(self.spawns)]

    def is_on_road(self, position: Vec2, margin: float = 0.0, near: float | None = None) -> bool:
        """True while ``position`` is on the tarmac, allowing ``margin`` px of overhang."""
        return self.distance_to_line(position, near) <= self.half_width + margin

    def distance_to_line(self, position: Vec2, near: float | None = None) -> float:
        """Shortest distance from ``position`` to the racing line."""
        return self._nearest(position, near)[1]

    def distance_at(self, position: Vec2, near: float | None = None) -> float:
        return self._nearest(position, near)[0]

    def _nearest(self, position: Vec2, near: float | None) -> tuple[float, float]:
        """Arc length and distance of the closest point on the line.

        ``near`` is the car's previous distance. Where a circuit crosses itself the
        two lanes are geometrically close, so the nearest-point answer flips lanes;
        preferring the candidate closest to ``near`` keeps progress continuous.
        """
        points = self.centerline
        count = len(points)
        if near is None:
            indices: list[int] | range = range(count)
        else:
            # Only the few segments around the previous position can be the nearest
            # one; scanning the whole loop per car per substep would be wasteful.
            centre = max(0, min(bisect_right(self._cumulative, near % self._length) - 1, count - 1))
            indices = [(centre + offset) % count for offset in range(-SEARCH_SPAN, SEARCH_SPAN + 1)]
        candidates: list[tuple[float, float]] = []
        for index in indices:
            start = points[index]
            segment = points[(index + 1) % count] - start
            segment_squared = segment.length_squared()
            if segment_squared <= 0.0:
                continue
            fraction = (position - start).dot(segment) / segment_squared
            fraction = min(1.0, max(0.0, fraction))
            offset = position - (start + segment * fraction)
            candidates.append(
                (offset.length_squared(), self._cumulative[index] + segment.length() * fraction)
            )
        if not candidates:
            return 0.0, math.inf
        nearest = min(squared for squared, _arc in candidates)
        if near is not None and math.sqrt(nearest) > STALE_HINT:
            # The hint is nowhere near the car (a teleport that did not update it):
            # scan the whole loop rather than answer with the wrong lane.
            return self._nearest(position, None)
        if near is None:
            best = min(candidates)
        else:
            half = self._length / 2
            plausible = [item for item in candidates if item[0] <= nearest + 400.0]
            best = min(
                plausible, key=lambda item: abs((item[1] - near + half) % self._length - half)
            )
        return best[1] % self._length, math.sqrt(best[0])

    def point_at(self, distance: float) -> tuple[Vec2, float]:
        """Position and heading at an arc length along the line."""
        along = distance % self._length
        points = self.centerline
        index = max(0, min(bisect_right(self._cumulative, along) - 1, len(points) - 1))
        start = points[index]
        segment = points[(index + 1) % len(points)] - start
        segment_length = segment.length()
        if segment_length <= 0.0:
            return start, 0.0
        fraction = (along - self._cumulative[index]) / segment_length
        return start + segment * fraction, segment.angle()

    def unwrapped(self, distance: float) -> float:
        """Put an arc length next to the start line as a signed distance (-half..)."""
        half = self._length / 2
        if distance > half:
            return distance - self._length
        return distance
