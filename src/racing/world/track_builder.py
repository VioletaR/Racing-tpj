"""Build a playable track from waypoints.

One implementation of "closed circuit -> tile grid -> checkpoints -> spawns",
shared by the bundled-track generator and the in-game map editor. Keeping it in
one place is what guarantees an edited map is as valid as a generated one: the
checkpoints are ordered along the same spline that paints the road.

The spline maths and tile-grid constants live in :mod:`racing.world.spline`;
they are re-exported here so existing importers keep working unchanged.
"""

from __future__ import annotations

import math
from dataclasses import dataclass, field

from racing.world.spline import (
    COLUMNS,
    ROWS,
    SAMPLES,  # noqa: F401  (re-exported)
    TILE,
    Point,
    catmull_rom,  # noqa: F401  (re-exported)
    obstacle_tile,  # noqa: F401  (re-exported)
    resample,
    sample_curve,
    stamp,
    tangent,
)

TRACK_RADIUS_TILES = 2.7
CENTERLINE_SPACING = 20.0  # px between racing-line points
MIN_CONTROL_POINTS = 4
SPAWN_OFFSETS = (-18, -26, -34, -42)  # samples behind checkpoint 0
SPAWN_LATERAL = (-1.2, 1.2, -1.2, 1.2)  # tiles, alternating sides of the line
LEGEND = {".": "void", "#": "road", "o": "obstacle"}

WORLD_WIDTH = COLUMNS * TILE
WORLD_HEIGHT = ROWS * TILE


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


def _centerline(points: list[Point]) -> list[list[float]]:
    """The racing line in world px: the ordering used for positions and laps."""
    scaled = [(x * TILE, y * TILE) for x, y in points]
    return [[round(x, 1), round(y, 1)] for x, y in resample(scaled, CENTERLINE_SPACING)]
