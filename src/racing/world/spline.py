"""Spline maths and tile-grid constants shared by the track pipeline.

Closed Catmull-Rom sampling, tangents, tile stamping and arc-length resampling.
The builder, loader, generator and editor all go through these helpers so an
edited circuit and a generated one are measured the same way.
"""

from __future__ import annotations

import math

TILE = 48
COLUMNS = 50
ROWS = 33
SAMPLES = 480

Point = tuple[float, float]


def catmull_rom(p0: Point, p1: Point, p2: Point, p3: Point, t: float) -> Point:
    t2, t3 = t * t, t * t * t
    return (
        0.5
        * (
            (2 * p1[0])
            + (-p0[0] + p2[0]) * t
            + (2 * p0[0] - 5 * p1[0] + 4 * p2[0] - p3[0]) * t2
            + (-p0[0] + 3 * p1[0] - 3 * p2[0] + p3[0]) * t3
        ),
        0.5
        * (
            (2 * p1[1])
            + (-p0[1] + p2[1]) * t
            + (2 * p0[1] - 5 * p1[1] + 4 * p2[1] - p3[1]) * t2
            + (-p0[1] + 3 * p1[1] - 3 * p2[1] + p3[1]) * t3
        ),
    )


def sample_curve(control_points: list[Point] | tuple[Point, ...]) -> list[Point]:
    """Closed Catmull-Rom through every waypoint, resampled to ``SAMPLES`` points."""
    count = len(control_points)
    if count < 3:
        raise ValueError("a circuit needs at least 3 waypoints")
    points: list[Point] = []
    per_segment = SAMPLES // count
    for index in range(count):
        p0 = control_points[(index - 1) % count]
        p1 = control_points[index]
        p2 = control_points[(index + 1) % count]
        p3 = control_points[(index + 2) % count]
        for step in range(per_segment):
            points.append(catmull_rom(p0, p1, p2, p3, step / per_segment))
    return points


def tangent(points: list[Point], index: int) -> float:
    ahead = points[(index + 3) % len(points)]
    behind = points[(index - 3) % len(points)]
    return math.atan2(ahead[1] - behind[1], ahead[0] - behind[0])


def stamp(
    grid: list[list[str]], cx: float, cy: float, radius_tiles: float, symbol: str = "#"
) -> None:
    for tile_y in range(ROWS):
        for tile_x in range(COLUMNS):
            dx = tile_x + 0.5 - cx
            dy = tile_y + 0.5 - cy
            if dx * dx + dy * dy <= radius_tiles * radius_tiles:
                grid[tile_y][tile_x] = symbol


def obstacle_tile(points: list[Point], fraction: float, lateral: float) -> tuple[int, int]:
    """Tile for an obstacle placed ``fraction`` along the lap, ``lateral`` tiles off it."""
    index = int(fraction * len(points)) % len(points)
    cx, cy = points[index]
    angle = tangent(points, index)
    return (int(cx - math.sin(angle) * lateral), int(cy + math.cos(angle) * lateral))


def resample(points: list[Point], spacing: float) -> list[Point]:
    """Re-space a closed polyline evenly, so long spline chords stop cutting corners."""
    if len(points) < 2:
        return list(points)
    count = len(points)
    lengths = [math.dist(points[i], points[(i + 1) % count]) for i in range(count)]
    total = sum(lengths)
    if total <= 0.0:
        return list(points)
    steps = max(8, round(total / spacing))
    step = total / steps
    result: list[Point] = []
    index = 0
    along = 0.0
    for tick in range(steps):
        target = tick * step
        while index < count - 1 and along + lengths[index] < target:
            along += lengths[index]
            index += 1
        start = points[index]
        end = points[(index + 1) % count]
        fraction = (target - along) / lengths[index] if lengths[index] else 0.0
        result.append(
            (start[0] + (end[0] - start[0]) * fraction, start[1] + (end[1] - start[1]) * fraction)
        )
    return result
