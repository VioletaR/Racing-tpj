import json

import pytest

from racing.world.loader import TrackFormatError, build_track, load_tracks, save_track
from racing.world.spline import SAMPLES, obstacle_tile, sample_curve
from racing.world.track_builder import MIN_CONTROL_POINTS, TrackDraft, build_payload

CIRCUIT = [(8.0, 8.0), (30.0, 6.0), (42.0, 16.0), (30.0, 27.0), (10.0, 24.0)]


def make_draft(name: str = "Test Loop") -> TrackDraft:
    return TrackDraft(name=name, control_points=list(CIRCUIT))


def test_draft_only_becomes_ready_with_enough_waypoints():
    draft = TrackDraft()
    for index in range(MIN_CONTROL_POINTS - 1):
        draft.add_point(10.0 + index, 10.0)
    assert not draft.ready
    draft.add_point(30.0, 10.0)
    assert draft.ready


def test_draft_moves_and_removes_waypoints():
    draft = make_draft()
    draft.move_point(0, 12.0, 9.0)
    assert draft.control_points[0] == (12.0, 9.0)
    assert draft.remove_point(0)
    assert len(draft.control_points) == len(CIRCUIT) - 1
    assert not draft.remove_point(99)


def test_nearest_point_respects_the_radius():
    draft = make_draft()
    assert draft.nearest_point(8.2, 8.2, 1.0) == 0
    assert draft.nearest_point(20.0, 20.0, 1.0) is None


def test_sample_curve_needs_three_points():
    with pytest.raises(ValueError):
        sample_curve([(1.0, 1.0), (2.0, 2.0)])


def test_sample_curve_is_dense():
    assert len(sample_curve(CIRCUIT)) == SAMPLES


def test_payload_builds_a_playable_track():
    track = build_track(build_payload(make_draft()))
    assert track.name == "Test Loop"
    assert len(track.spawns) == 4
    assert len(track.centerline) >= 8
    assert track.length > 0.0
    for spawn in track.spawns:
        assert track.tiles.is_drivable(spawn.position.x, spawn.position.y)
    for point in track.centerline:
        assert track.tiles.is_drivable(point.x, point.y)


def test_payload_keeps_the_waypoints_for_later_editing():
    payload = build_payload(make_draft())
    assert len(payload["editor"]["control_points"]) == len(CIRCUIT)


def test_obstacles_are_stamped_on_the_road_only():
    draft = make_draft()
    points = sample_curve(CIRCUIT)
    for fraction in (0.1, 0.35, 0.6, 0.85):
        draft.toggle_obstacle(*obstacle_tile(points, fraction, 1.6))
    draft.toggle_obstacle(0, 0)  # corner of the map: not on the road
    payload = build_payload(draft)
    assert any("o" in row for row in payload["grid"])
    assert payload["grid"][0][0] == "."


def test_toggling_the_same_obstacle_twice_removes_it():
    draft = make_draft()
    points = sample_curve(CIRCUIT)
    tile = obstacle_tile(points, 0.2, 1.6)
    draft.toggle_obstacle(*tile)
    draft.toggle_obstacle(*tile)
    assert not draft.obstacles


def test_moving_a_waypoint_changes_the_road():
    draft = make_draft()
    before = build_payload(draft)["grid"]
    draft.move_point(3, 34.0, 22.0)
    assert build_payload(draft)["grid"] != before


def test_save_track_never_overwrites_and_keeps_names_unique(tmp_path):
    payload = build_payload(make_draft(name="My Track"))
    first = save_track(payload, tmp_path)
    second = save_track(payload, tmp_path)
    assert first.name == "my-track.json"
    assert second.name == "my-track-2.json"
    assert first.exists() and second.exists()
    assert json.loads(second.read_text())["name"] == "My Track 2"


def test_saved_track_can_be_loaded_again(tmp_path):
    save_track(build_payload(make_draft(name="Reloaded Circuit")), tmp_path)
    tracks = load_tracks(tmp_path)
    assert [track.name for track in tracks] == ["Reloaded Circuit"]
    assert len(tracks[0].spawns) == 4


def test_missing_track_directory_loads_nothing(tmp_path):
    assert load_tracks(tmp_path / "missing") == []


def test_broken_track_files_are_skipped(tmp_path):
    save_track(build_payload(make_draft(name="Good Map")), tmp_path)
    (tmp_path / "broken.json").write_text("{not json", encoding="utf-8")
    tracks = load_tracks(tmp_path)
    assert [track.name for track in tracks] == ["Good Map"]


def test_directory_with_only_broken_files_raises(tmp_path):
    (tmp_path / "broken.json").write_text("{not json", encoding="utf-8")
    with pytest.raises(TrackFormatError):
        load_tracks(tmp_path)
