"""JSON -> :class:`Track`. All track validation lives here, not in the scenes."""

from __future__ import annotations

import json
import logging
import math
from pathlib import Path
from typing import Any

from racing.core.vec2 import Vec2
from racing.world.tilemap import SURFACE_BY_NAME, Surface, TileMap
from racing.world.track import Spawn, Track
from racing.world.track_builder import TILE, resample, sample_curve

logger = logging.getLogger(__name__)


class TrackFormatError(ValueError):
    """Raised when a track file is malformed."""


def load_track(path: Path) -> Track:
    try:
        payload = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError) as error:
        raise TrackFormatError(f"cannot read track {path}: {error}") from error
    return build_track(payload, source=path.name)


def load_tracks(directory: Path) -> list[Track]:
    """Every readable ``*.json`` track in ``directory``, ordered by file name.

    Maps can be written by the in-game editor, so a single malformed file is
    skipped with a warning instead of taking the whole game down.
    """
    if not directory.exists():
        return []
    paths = sorted(directory.glob("*.json"))
    if not paths:
        return []
    tracks: list[Track] = []
    for path in paths:
        try:
            tracks.append(load_track(path))
        except TrackFormatError as error:
            logger.warning("skipping track %s: %s", path.name, error)
    if not tracks:
        raise TrackFormatError(f"no readable track files in {directory}")
    return tracks


def save_track(payload: dict[str, Any], directory: Path) -> Path:
    """Write a track, keeping both the file name and the map name unique."""
    directory.mkdir(parents=True, exist_ok=True)
    taken = _track_names(directory)
    name = str(payload.get("name", "track")).strip() or "track"
    unique, counter = name, 2
    while unique in taken:
        unique = f"{name} {counter}"
        counter += 1
    payload = {**payload, "name": unique}

    slug = _slugify(unique)
    path = directory / f"{slug}.json"
    suffix = 2
    while path.exists():
        path = directory / f"{slug}-{suffix}.json"
        suffix += 1
    path.write_text(json.dumps(payload, indent=1) + "\n", encoding="utf-8")
    return path


def _track_names(directory: Path) -> set[str]:
    names: set[str] = set()
    for path in directory.glob("*.json"):
        try:
            names.add(str(json.loads(path.read_text(encoding="utf-8")).get("name", "")))
        except (OSError, ValueError):
            continue
    return names


def _slugify(name: str) -> str:
    slug = "".join(character if character.isalnum() else "-" for character in name.lower())
    while "--" in slug:
        slug = slug.replace("--", "-")
    return slug.strip("-") or "track"


def build_track(payload: dict[str, Any], source: str = "<memory>") -> Track:
    try:
        name = str(payload["name"])
        tile_size = int(payload["tile_size"])
        grid_rows = payload["grid"]
        legend = payload["legend"]
    except (KeyError, TypeError) as error:
        raise TrackFormatError(f"{source}: missing key {error.args[0]!r}") from error

    if not isinstance(legend, dict):
        raise TrackFormatError(f"{source}: legend must be an object")
    symbol_to_surface: dict[str, Surface] = {}
    for symbol, surface_name in legend.items():
        if surface_name not in SURFACE_BY_NAME:
            raise TrackFormatError(f"{source}: unknown surface {surface_name!r}")
        symbol_to_surface[symbol] = SURFACE_BY_NAME[surface_name]

    grid: list[tuple[Surface, ...]] = []
    for row_index, row in enumerate(grid_rows):
        if not isinstance(row, str):
            raise TrackFormatError(f"{source}: row {row_index} is not a string")
        cells: list[Surface] = []
        for symbol in row:
            if symbol not in symbol_to_surface:
                raise TrackFormatError(f"{source}: row {row_index} uses unknown tile {symbol!r}")
            cells.append(symbol_to_surface[symbol])
        grid.append(tuple(cells))

    tiles = TileMap(grid=tuple(grid), tile_size=tile_size)

    spawns = tuple(_spawn(item, tiles, source) for item in payload.get("spawns", []))
    half_width = payload.get("road_half_width")
    return Track(
        name=name,
        tiles=tiles,
        spawns=spawns,
        centerline=_centerline(payload, tiles, source),
        half_width=float(half_width) if isinstance(half_width, int | float) else 2.7 * tile_size,
    )


def _centerline(payload: dict[str, Any], tiles: TileMap, source: str) -> tuple[Vec2, ...]:
    """Racing line: stored in new maps, rebuilt from waypoints in editor maps."""
    raw = payload.get("centerline")
    if raw:
        stored = [(float(point[0]), float(point[1])) for point in raw]
        if len(stored) < 8:
            raise TrackFormatError(f"{source}: centreline needs at least 8 points")
        return tuple(Vec2(x, y) for x, y in resample(stored, 20.0))
    control = (payload.get("editor") or {}).get("control_points")
    if control:
        try:
            sampled = sample_curve([(float(point[0]), float(point[1])) for point in control])
        except (ValueError, TypeError, IndexError) as error:
            raise TrackFormatError(f"{source}: cannot rebuild the centreline") from error
        scaled = [(x * TILE, y * TILE) for x, y in sampled]
        return tuple(Vec2(x, y) for x, y in resample(scaled, 20.0))
    raise TrackFormatError(f"{source}: no centreline (old map format?)")


def _spawn(item: dict[str, Any], tiles: TileMap, source: str) -> Spawn:
    position = _position(item, tiles, source)
    return Spawn(position=position, heading=_heading(item, source))


def _position(item: dict[str, Any], tiles: TileMap, source: str) -> Vec2:
    try:
        position = Vec2(float(item["x"]), float(item["y"]))
    except (KeyError, TypeError, ValueError) as error:
        raise TrackFormatError(f"{source}: spawn/checkpoint needs numeric x and y") from error
    if not (0 <= position.x < tiles.width_px and 0 <= position.y < tiles.height_px):
        raise TrackFormatError(f"{source}: point {position} is outside the map")
    return position


def _heading(item: dict[str, Any], source: str) -> float:
    try:
        return math.radians(float(item.get("heading", 0.0)))
    except (TypeError, ValueError) as error:
        raise TrackFormatError(f"{source}: heading must be a number of degrees") from error
