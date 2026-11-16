"""Build a playable track from waypoints.

One implementation of "closed circuit -> tile grid -> checkpoints -> spawns",
shared by the bundled-track generator and the in-game map editor. Keeping it in
one place is what guarantees an edited map is as valid as a generated one: the
checkpoints are ordered along the same spline that paints the road.
"""

from __future__ import annotations

import math
from dataclasses import dataclass, field

TILE = 48
COLUMNS = 50
ROWS = 33
SAMPLES = 480
TRACK_RADIUS_TILES = 2.7
CENTERLINE_SPACING = 20.0  # px between racing-line points
MIN_CONTROL_POINTS = 4
SPAWN_OFFSETS = (-18, -26, -34, -42)  # samples behind checkpoint 0
SPAWN_LATERAL = (-1.2, 1.2, -1.2, 1.2)  # tiles, alternating sides of the line
LEGEND = {".": "void", "#": "road", "o": "obstacle"}

WORLD_WIDTH = COLUMNS * TILE
WORLD_HEIGHT = ROWS * TILE

Point = tuple[float, float]


@dataclass(slots=True)
class TrackDraft:
    """What the editor manipulates: waypoints in tile space plus placed blocks."""

    name: str = "Custom Circuit"
    control_points: list[Point] = field(default_factory=list)
    obstacles: set[tuple[int, int]] = field(default_factory=set)

    @property
    def ready(self) -> bool:
        return len(self.control_points) >= MIN_CONTROL_POINTS

    def add_point(self, x: float, y: float) -> int:
        self.control_points.append((x, y))
        return len(self.control_points) - 1

    def move_point(self, index: int, x: float, y: float) -> None:
        if 0 <= index < len(self.control_points):
            self.control_points[index] = (x, y)

    def remove_point(self, index: int) -> bool:
        if not 0 <= index < len(self.control_points):
            return False
        del self.control_points[index]
        return True

    def nearest_point(self, x: float, y: float, radius: float) -> int | None:
        limit = radius * radius
        found: int | None = None
        for index, (point_x, point_y) in enumerate(self.control_points):
            distance = (point_x - x) ** 2 + (point_y - y) ** 2
            if distance <= limit:
                limit = distance
                found = index
        return found

    def toggle_obstacle(self, tile_x: int, tile_y: int) -> None:
        key = (tile_x, tile_y)
        if key in self.obstacles:
            self.obstacles.discard(key)
        else:
            self.obstacles.add(key)

    def clear(self) -> None:
        self.control_points.clear()
        self.obstacles.clear()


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


def build_payload(draft: TrackDraft) -> dict:
    """JSON-serialisable track description; raises ``ValueError`` if not ready."""
    if not draft.ready:
        raise ValueError(f"a circuit needs at least {MIN_CONTROL_POINTS} waypoints")
    points = sample_curve(draft.control_points)
    grid = [["." for _ in range(COLUMNS)] for _ in range(ROWS)]
    for cx, cy in points:
        stamp(grid, cx, cy, TRACK_RADIUS_TILES)
    for tile_x, tile_y in sorted(draft.obstacles):
        if 0 <= tile_x < COLUMNS and 0 <= tile_y < ROWS and grid[tile_y][tile_x] == "#":
            grid[tile_y][tile_x] = "o"

    return {
        "name": draft.name,
        "tile_size": TILE,
        "legend": dict(LEGEND),
        "grid": ["".join(row) for row in grid],
        "spawns": _spawns(points),
        "road_half_width": round(TRACK_RADIUS_TILES * TILE, 1),
        "centerline": _centerline(points),
        "editor": {
            "control_points": [[round(x, 2), round(y, 2)] for x, y in draft.control_points],
            "obstacles": [list(tile) for tile in sorted(draft.obstacles)],
        },
    }


def _spawns(points: list[Point]) -> list[dict[str, float]]:
    spawns = []
    for offset, lateral in zip(SPAWN_OFFSETS, SPAWN_LATERAL, strict=True):
        index = (len(points) + offset) % len(points)
        cx, cy = points[index]
        angle = tangent(points, index)
        offset_x = -math.sin(angle) * lateral * TILE
        offset_y = math.cos(angle) * lateral * TILE
        spawns.append(
            {
                "x": round(cx * TILE + offset_x, 1),
                "y": round(cy * TILE + offset_y, 1),
                "heading": round(math.degrees(angle), 2),
            }
        )
    return spawns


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


def _centerline(points: list[Point]) -> list[list[float]]:
    """The racing line in world px: the ordering used for positions and laps."""
    scaled = [(x * TILE, y * TILE) for x, y in points]
    return [[round(x, 1), round(y, 1)] for x, y in resample(scaled, CENTERLINE_SPACING)]
