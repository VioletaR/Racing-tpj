import pytest

from racing.config import settings
from racing.render.track_surface import render_track_map
from racing.world.loader import load_track
from racing.world.tilemap import Surface

BUNDLED = ("dumbbell", "oval", "ring")


@pytest.fixture(scope="module")
def tracks():
    """The tracks we ship; maps saved from the editor are not part of the build."""
    return [load_track(settings.track_path(name)) for name in BUNDLED]


def test_multiple_tracks_are_available(tracks):
    assert len(tracks) >= 3
    names = [track.name for track in tracks]
    assert len(set(names)) == len(names)


def test_every_track_has_spawns_and_a_racing_line(tracks):
    for track in tracks:
        assert len(track.spawns) >= 4, track.name
        assert len(track.centerline) >= 8, track.name
        assert track.length > 1000.0, track.name


def test_every_spawn_and_line_point_is_on_the_table(tracks):
    for track in tracks:
        for spawn in track.spawns:
            assert track.tiles.is_drivable(spawn.position.x, spawn.position.y), track.name
        for point in track.centerline:
            assert track.tiles.is_drivable(point.x, point.y), track.name


def test_tracks_have_obstacles(tracks):
    def obstacle_count(track) -> int:
        return sum(row.count(Surface.OBSTACLE) for row in track.tiles.grid)

    assert any(obstacle_count(track) > 0 for track in tracks)


def test_spawns_are_not_inside_obstacles(tracks):
    for track in tracks:
        for spawn in track.spawns:
            assert not track.tiles.is_solid(spawn.position.x, spawn.position.y), track.name


def test_start_line_is_painted_at_the_line_origin(tracks, display):
    track = tracks[0]
    surface = render_track_map(track)
    centre = track.point_at(0.0)[0]
    bright = 0
    for dx in range(-90, 91, 3):
        for dy in range(-90, 91, 3):
            x, y = int(centre.x + dx), int(centre.y + dy)
            if 0 <= x < surface.get_width() and 0 <= y < surface.get_height():
                red, green, blue, *_ = surface.get_at((x, y))
                if red > 220 and green > 220 and blue > 220:
                    bright += 1
    assert bright > 10
