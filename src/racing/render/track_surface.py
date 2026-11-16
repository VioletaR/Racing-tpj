"""Bake the circuit into one world-sized surface.

The road is a smooth band drawn around the racing line — a black kerb, grey
tarmac, a white dashed centre line — rather than a staircase of tiles, so the
edge the player sees is the edge the car falls off. Tiles are only used for the
blocks scattered on the road.
"""

from __future__ import annotations

import pygame

from racing.core.vec2 import Vec2
from racing.world.tilemap import Surface, TileMap
from racing.world.track import Track

VOID_COLOR = (24, 23, 31)
VOID_GRID = (31, 30, 40)
VOID_DOT = (42, 41, 54)
ROAD_BASE = (98, 100, 106)
ROAD_DARK = (86, 88, 94)
ROAD_LIGHT = (112, 114, 120)
BORDER = (12, 12, 16)
CENTER_LINE = (238, 238, 232)
OBSTACLE_BASE = (150, 42, 48)
OBSTACLE_LIGHT = (206, 84, 84)
OBSTACLE_EDGE = (54, 16, 22)
LINE_LIGHT = (244, 244, 238)
LINE_DARK = (30, 30, 36)

START_LINE_HALF_WIDTH = 155  # px, wide enough for the whole road
START_LINE_CELL = 14  # px
START_LINE_ROWS = 2
BORDER_WIDTH = 6
DASH_ON = 26.0  # px of paint
DASH_OFF = 20.0  # px of gap
DASH_WIDTH = 4


def _hash01(first: int, second: int) -> float:
    value = (first * 374761393 + second * 668265263) & 0xFFFFFFFF
    value = ((value ^ (value >> 13)) * 1274126177) & 0xFFFFFFFF
    return ((value ^ (value >> 16)) & 0xFFFF) / 0xFFFF


def render_track_map(track: Track) -> pygame.Surface:
    tiles = track.tiles
    surface = pygame.Surface((tiles.width_px, tiles.height_px)).convert()
    surface.fill(VOID_COLOR)
    _draw_void_texture(surface, tiles)
    _draw_road(surface, track)
    _draw_obstacles(surface, tiles)
    _draw_center_line(surface, track)
    _draw_start_line(surface, track)
    return surface


def _draw_void_texture(surface: pygame.Surface, tiles: TileMap) -> None:
    """The drop beside the road: a faint grid so falling reads as a place."""
    step = 24
    for x in range(0, tiles.width_px, step):
        pygame.draw.line(surface, VOID_GRID, (x, 0), (x, tiles.height_px), 1)
    for y in range(0, tiles.height_px, step):
        pygame.draw.line(surface, VOID_GRID, (0, y), (tiles.width_px, y), 1)
    for tile_y in range(tiles.height_tiles):
        for tile_x in range(tiles.width_tiles):
            if _hash01(tile_x, tile_y) > 0.7:
                centre = (tile_x * tiles.tile_size + 12, tile_y * tiles.tile_size + 30)
                pygame.draw.circle(surface, VOID_DOT, centre, 1)


def _draw_road(surface: pygame.Surface, track: Track) -> None:
    """Kerb and tarmac as one capsule chain along the line: no tile staircase."""
    points = [(round(point.x), round(point.y)) for point in track.centerline]
    inner = round(track.half_width)
    outer = inner + BORDER_WIDTH
    _draw_band(surface, points, BORDER, outer)
    _draw_band(surface, points, ROAD_BASE, inner)
    _draw_tarmac_texture(surface, track)


def _draw_band(
    surface: pygame.Surface,
    points: list[tuple[int, int]],
    colour: tuple[int, int, int],
    radius: int,
) -> None:
    """A polyline thick enough to cover its joints, plus round caps at the vertices."""
    width = radius * 2
    for index, start in enumerate(points):
        end = points[(index + 1) % len(points)]
        pygame.draw.line(surface, colour, start, end, width)
    for point in points:
        pygame.draw.circle(surface, colour, point, radius)


def _draw_tarmac_texture(surface: pygame.Surface, track: Track) -> None:
    """A little grain so the tarmac is not a flat slab of grey."""
    for index in range(0, len(track.centerline), 2):
        point = track.centerline[index]
        for speck in range(4):
            offset_x = (_hash01(index, speck) - 0.5) * 2.0 * track.half_width * 0.8
            offset_y = (_hash01(speck, index) - 0.5) * 2.0 * track.half_width * 0.8
            position = (round(point.x + offset_x), round(point.y + offset_y))
            if not track.is_on_road(Vec2(*position), 4.0):
                continue
            colour = ROAD_DARK if _hash01(index + speck, 3) < 0.5 else ROAD_LIGHT
            surface.fill(colour, pygame.Rect(position[0], position[1], 3, 2))


def _draw_obstacles(surface: pygame.Surface, tiles: TileMap) -> None:
    for tile_y in range(tiles.height_tiles):
        for tile_x in range(tiles.width_tiles):
            if tiles.grid[tile_y][tile_x] != Surface.OBSTACLE:
                continue
            rect = pygame.Rect(
                tile_x * tiles.tile_size,
                tile_y * tiles.tile_size,
                tiles.tile_size,
                tiles.tile_size,
            )
            body = rect.inflate(-6, -6)
            pygame.draw.rect(surface, OBSTACLE_EDGE, body.move(2, 3), border_radius=6)
            pygame.draw.rect(surface, OBSTACLE_BASE, body, border_radius=6)
            pygame.draw.rect(
                surface, OBSTACLE_LIGHT, body.inflate(-8, -10).move(0, 2), border_radius=4
            )


def _draw_center_line(surface: pygame.Surface, track: Track) -> None:
    """White dashes along the racing line."""
    period = DASH_ON + DASH_OFF
    distance = 0.0
    length = track.length
    while distance < length:
        start, _ = track.point_at(distance)
        end, _ = track.point_at(min(distance + DASH_ON, length))
        pygame.draw.line(surface, CENTER_LINE, (start.x, start.y), (end.x, end.y), DASH_WIDTH)
        distance += period


def _draw_start_line(surface: pygame.Surface, track: Track) -> None:
    """A chequered band across the road where the racing line starts."""
    position, heading = track.point_at(0.0)
    forward = Vec2.from_angle(heading)
    side = forward.perpendicular()
    column = 0
    offset = -START_LINE_HALF_WIDTH
    while offset <= START_LINE_HALF_WIDTH:
        for row in range(START_LINE_ROWS):
            centre = (
                position
                + side * offset
                + forward * ((row - (START_LINE_ROWS - 1) / 2) * START_LINE_CELL)
            )
            if not track.is_on_road(centre):
                continue
            color = LINE_LIGHT if (column + row) % 2 == 0 else LINE_DARK
            rect = pygame.Rect(
                round(centre.x - START_LINE_CELL / 2),
                round(centre.y - START_LINE_CELL / 2),
                START_LINE_CELL,
                START_LINE_CELL,
            )
            surface.fill(color, rect)
        offset += START_LINE_CELL
        column += 1
