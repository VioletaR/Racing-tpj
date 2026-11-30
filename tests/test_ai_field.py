from racing.ai.track_field import PROBE_MAX, RoadField
from racing.core.vec2 import Vec2
from tests.helpers import circle_track


def test_the_field_knows_the_road():
    track = circle_track()
    field = RoadField(track)
    point, _ = track.point_at(track.length * 0.25)
    assert field.on_road(point.x, point.y)
    assert not field.on_road(-500.0, -500.0)


def test_probes_run_from_zero_to_one():
    track = circle_track()
    field = RoadField(track)
    position, heading = track.point_at(track.length * 0.1)
    probes = field.probes(position, heading)
    assert len(probes) == 5
    assert all(0.0 <= value <= 1.0 for value in probes)


def test_straight_ahead_over_the_void_is_short():
    track = circle_track()
    field = RoadField(track)
    position, heading = track.point_at(track.length * 0.1)
    side = Vec2.from_angle(heading).perpendicular()
    near_edge = position + side * (track.half_width - 20.0)
    across = field.clear_distance(near_edge, heading + 1.5708)  # straight at the edge
    along = field.clear_distance(near_edge, heading)  # along the road
    assert across < along
    assert across * PROBE_MAX < track.half_width
