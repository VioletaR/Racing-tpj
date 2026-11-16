"""Collision detection and resolution for circle footprints.

Broad phase is a tile-range scan for static geometry and an O(n^2) pair loop for
cars; both are behind plain functions so a spatial grid can replace them later
without touching the rules. Detection and resolution are separate steps.
"""

from __future__ import annotations

import math

from racing.core.vec2 import Vec2
from racing.physics.body import Body
from racing.world.tilemap import SOLID, TileMap


def _clamp(value: float, low: float, high: float) -> float:
    return max(low, min(high, value))


def resolve_solid_tiles(
    tiles: TileMap, body: Body, radius: float, restitution: float = 0.25
) -> bool:
    """Push ``body`` out of every solid tile it overlaps. Returns True on contact."""
    tile_size = tiles.tile_size
    min_tx = max(0, int((body.position.x - radius) // tile_size))
    max_tx = min(tiles.width_tiles - 1, int((body.position.x + radius) // tile_size))
    min_ty = max(0, int((body.position.y - radius) // tile_size))
    max_ty = min(tiles.height_tiles - 1, int((body.position.y + radius) // tile_size))

    collided = False
    for tile_y in range(min_ty, max_ty + 1):
        for tile_x in range(min_tx, max_tx + 1):
            if tiles.grid[tile_y][tile_x] not in SOLID:
                continue
            normal, penetration = _penetration(
                body.position,
                tile_x * tile_size,
                tile_y * tile_size,
                tile_size,
                radius,
            )
            if normal is None:
                continue
            body.position += normal * penetration
            closing = body.velocity.dot(normal)
            if closing < 0.0:
                body.velocity -= normal * closing * (1.0 + restitution)
            collided = True
    return collided


def _penetration(
    center: Vec2, left: float, top: float, size: float, radius: float
) -> tuple[Vec2 | None, float]:
    """Shortest push that moves ``center`` (a circle of ``radius``) out of a tile."""
    closest = Vec2(
        _clamp(center.x, left, left + size),
        _clamp(center.y, top, top + size),
    )
    delta = center - closest
    distance_squared = delta.length_squared()
    if distance_squared > radius * radius:
        return None, 0.0
    if distance_squared > 1e-9:
        distance = math.sqrt(distance_squared)
        return delta / distance, radius - distance
    # Centre is inside the tile: leave through the nearest edge.
    candidates = (
        (center.x - left, Vec2(-1.0, 0.0)),
        (left + size - center.x, Vec2(1.0, 0.0)),
        (center.y - top, Vec2(0.0, -1.0)),
        (top + size - center.y, Vec2(0.0, 1.0)),
    )
    depth, normal = min(candidates, key=lambda candidate: candidate[0])
    return normal, depth + radius


def resolve_bodies(a: Body, b: Body, radius: float, restitution: float = 0.6) -> bool:
    """Separate two equal-mass circles and exchange their normal velocities."""
    delta = b.position - a.position
    distance = delta.length()
    if distance >= radius * 2.0:
        return False
    normal = delta / distance if distance > 1e-9 else Vec2(1.0, 0.0)
    overlap = radius * 2.0 - distance
    a.position -= normal * (overlap / 2.0)
    b.position += normal * (overlap / 2.0)

    closing = (b.velocity - a.velocity).dot(normal)
    if closing < 0.0:
        impulse = -(1.0 + restitution) * closing / 2.0
        a.velocity -= normal * impulse
        b.velocity += normal * impulse
    return True
