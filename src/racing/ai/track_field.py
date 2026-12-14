"""Rangefinders: a coarse occupancy grid of the road, sampled ahead of the car.

Sampling the real track costs a nearest-point search per probe; training runs
thousands of probes per second, so each track gets a boolean grid once (12 px
cells, stamped along the racing line). The five probes then cost O(1) lookups.
"""

from __future__ import annotations

import math

from racing.core.vec2 import Vec2
from racing.world.track import Track

CELL = 12.0
PROBE_ANGLES = (-0.9, -0.45, 0.0, 0.45, 0.9)  # radians around the car's heading
PROBE_STEP = 18.0
PROBE_MAX = 216.0  # px, twelve steps of 18 px: plenty of warning at 600 px/s


class RoadField:
    """Who is on the tarmac, answerable in constant time."""

    def __init__(self, track: Track) -> None:
        self.track = track
        self.width = int(track.tiles.width_px / CELL) + 1
        self.height = int(track.tiles.height_px / CELL) + 1
        self.cells = bytearray(self.width * self.height)
        radius = track.half_width
        reach = int(radius / CELL) + 1
        for point in track.centerline:
            centre_x = int(point.x / CELL)
            centre_y = int(point.y / CELL)
            for offset_y in range(-reach, reach + 1):
                y = centre_y + offset_y
                if not 0 <= y < self.height:
                    continue
                row = y * self.width
                for offset_x in range(-reach, reach + 1):
                    x = centre_x + offset_x
                    if not 0 <= x < self.width:
                        continue
                    dx = (x + 0.5) * CELL - point.x
                    dy = (y + 0.5) * CELL - point.y
                    if dx * dx + dy * dy <= radius * radius:
                        self.cells[row + x] = 1

    def on_road(self, x: float, y: float) -> bool:
        column = int(x / CELL)
        row = int(y / CELL)
        if not (0 <= column < self.width and 0 <= row < self.height):
            return False
        return self.cells[row * self.width + column] == 1

    def clear_distance(self, position: Vec2, angle: float) -> float:
        """How far the road runs ahead along ``angle``, normalised to 0..1."""
        step = PROBE_STEP
        travelled = 0.0
        cos_angle = math.cos(angle)
        sin_angle = math.sin(angle)
        while travelled < PROBE_MAX:
            travelled += step
            if not self.on_road(
                position.x + cos_angle * travelled, position.y + sin_angle * travelled
            ):
                return (travelled - step) / PROBE_MAX
        return 1.0

    def probes(self, position: Vec2, heading: float) -> list[float]:
        return [self.clear_distance(position, heading + relative) for relative in PROBE_ANGLES]
