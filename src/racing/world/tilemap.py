"""Tile grid: the only thing the physics layer asks about the map."""

from __future__ import annotations

from dataclasses import dataclass
from enum import IntEnum


class Surface(IntEnum):
    """Tile kinds. Anything outside the grid is void, which means 'fall off'."""

    VOID = 0
    ROAD = 1
    OBSTACLE = 2


SURFACE_BY_NAME: dict[str, Surface] = {
    "void": Surface.VOID,
    "road": Surface.ROAD,
    "wood": Surface.ROAD,  # maps saved before the tarmac reskin
    "obstacle": Surface.OBSTACLE,
}

DRIVABLE: frozenset[Surface] = frozenset({Surface.ROAD})
SOLID: frozenset[Surface] = frozenset({Surface.OBSTACLE})


@dataclass(frozen=True, slots=True)
class TileMap:
    grid: tuple[tuple[Surface, ...], ...]
    tile_size: int

    def __post_init__(self) -> None:
        if not self.grid or not self.grid[0]:
            raise ValueError("tile grid must not be empty")
        width = len(self.grid[0])
        if any(len(row) != width for row in self.grid):
            raise ValueError("every tile row must have the same width")
        if self.tile_size <= 0:
            raise ValueError("tile_size must be positive")

    @property
    def width_tiles(self) -> int:
        return len(self.grid[0])

    @property
    def height_tiles(self) -> int:
        return len(self.grid)

    @property
    def width_px(self) -> int:
        return self.width_tiles * self.tile_size

    @property
    def height_px(self) -> int:
        return self.height_tiles * self.tile_size

    def surface_at(self, x: float, y: float) -> Surface:
        tile_x = int(x // self.tile_size)
        tile_y = int(y // self.tile_size)
        if 0 <= tile_x < self.width_tiles and 0 <= tile_y < self.height_tiles:
            return self.grid[tile_y][tile_x]
        return Surface.VOID

    def is_drivable(self, x: float, y: float) -> bool:
        return self.surface_at(x, y) in DRIVABLE

    def is_solid(self, x: float, y: float) -> bool:
        return self.surface_at(x, y) in SOLID
