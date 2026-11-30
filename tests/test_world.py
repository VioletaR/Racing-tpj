import math

import pytest

from racing.config.tuning import CameraTuning
from racing.core.vec2 import Vec2
from racing.world.camera import Camera
from racing.world.loader import TrackFormatError, build_track
from racing.world.tilemap import Surface, TileMap


def make_tiles(rows: tuple[str, ...] = ("##", "#."), tile_size: int = 48) -> TileMap:
    legend = {"#": Surface.ROAD, ".": Surface.VOID, "o": Surface.OBSTACLE}
    return TileMap(
        grid=tuple(tuple(legend[symbol] for symbol in row) for row in rows),
        tile_size=tile_size,
    )


def test_tilemap_lookup_and_bounds():
    tiles = make_tiles()
    assert tiles.surface_at(10, 10) == Surface.ROAD
    assert tiles.surface_at(60, 60) == Surface.VOID
    assert tiles.is_drivable(10, 10)
    assert not tiles.is_drivable(60, 60)
    # Outside the map is void, which is exactly the "fall off the table" rule.
    assert tiles.surface_at(-5, 10) == Surface.VOID
    assert tiles.surface_at(500, 500) == Surface.VOID


def test_tilemap_rejects_ragged_grids():
    with pytest.raises(ValueError):
        TileMap(grid=((Surface.ROAD, Surface.VOID), (Surface.ROAD,)), tile_size=48)
    with pytest.raises(ValueError):
        TileMap(grid=(), tile_size=48)


def test_obstacles_are_solid_not_drivable():
    tiles = make_tiles(("o#",))
    assert tiles.is_solid(10, 10)
    assert not tiles.is_drivable(10, 10)


def track_payload(**overrides):
    payload = {
        "name": "unit",
        "tile_size": 48,
        "legend": {"#": "wood", ".": "void"},
        "grid": ["####", "####"],
        "spawns": [{"x": 30.0, "y": 30.0, "heading": 90}],
        "centerline": [[x, 30.0] for x in range(20, 200, 10)]
        + [[200.0, float(y)] for y in range(30, 100, 10)]
        + [[float(x), 90.0] for x in range(190, 20, -10)],
    }
    payload.update(overrides)
    return payload


def test_build_track_reads_the_centreline_and_converts_degrees():
    track = build_track(track_payload())
    assert len(track.centerline) > 8
    assert track.length > 0.0
    assert math.isclose(track.spawns[0].heading, math.pi / 2)


def test_build_track_rebuilds_the_line_from_editor_waypoints():
    payload = track_payload()
    del payload["centerline"]
    payload["editor"] = {
        "control_points": [[0.8, 0.8], [2.7, 0.6], [3.4, 1.7], [2.6, 2.7], [0.9, 2.4]]
    }
    track = build_track(payload)
    assert len(track.centerline) > 8
    assert track.length > 0.0


def test_build_track_needs_a_line():
    payload = track_payload()
    del payload["centerline"]
    with pytest.raises(TrackFormatError):
        build_track(payload)


def test_build_track_rejects_unknown_tiles():
    with pytest.raises(TrackFormatError):
        build_track(track_payload(grid=["####", "##?%"]))


def test_build_track_rejects_points_outside_the_map():
    with pytest.raises(TrackFormatError):
        build_track(track_payload(spawns=[{"x": 10_000.0, "y": 10.0}]))


def test_build_track_rejects_missing_keys():
    payload = track_payload()
    del payload["grid"]
    with pytest.raises(TrackFormatError):
        build_track(payload)


def test_camera_centres_on_its_target():
    camera = Camera(1280, 720, CameraTuning())
    camera.snap(Vec2(700, 450), 4000, 3000)
    assert camera.view.center.x == pytest.approx(700)
    assert camera.view.center.y == pytest.approx(450)


def test_camera_clamps_to_the_world():
    camera = Camera(1280, 720, CameraTuning())
    camera.snap(Vec2(10, 10), 4000, 3000)
    assert camera.view.x == 0
    assert camera.view.y == 0


def test_camera_centres_a_world_smaller_than_the_view():
    camera = Camera(1280, 720, CameraTuning())
    camera.snap(Vec2(10, 10), 1000, 600)
    assert camera.view.x == pytest.approx((1000 - 1280) / 2)


def test_camera_ignores_a_missing_target():
    camera = Camera(1280, 720, CameraTuning())
    camera.snap(Vec2(700, 450), 4000, 3000)
    before = camera.view.as_rect()
    camera.snap(None, 4000, 3000)
    camera.update(None, 4000, 3000, 1.0 / 60.0)
    assert camera.view.as_rect() == before


def test_camera_contains_uses_the_view_rectangle():
    camera = Camera(1280, 720, CameraTuning())
    camera.snap(Vec2(2000, 1500), 4000, 3000)
    assert camera.contains(camera.view.center)
    assert not camera.contains(Vec2(0, 0))


def test_camera_reacquires_a_target_that_left_the_frame():
    camera = Camera(1280, 720, CameraTuning())
    camera.snap(Vec2(500, 400), 4000, 3000)
    camera.update(Vec2(3000, 2500), 4000, 3000, 1.0 / 60.0)
    assert camera.view.center.x == pytest.approx(3000, abs=1)
    assert camera.view.center.y == pytest.approx(2500, abs=1)


def test_camera_smooths_towards_the_target():
    camera = Camera(1280, 720, CameraTuning(follow_speed=9.0))
    camera.snap(Vec2(1000, 1000), 4000, 3000)
    start = camera.view.center
    camera.update(Vec2(1500, 1000), 4000, 3000, 1.0 / 60.0)
    assert start.x < camera.view.center.x < 1500
