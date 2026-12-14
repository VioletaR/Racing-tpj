import pytest

from racing.config.tuning import RaceRules
from racing.core.events import CarEliminated
from racing.core.vec2 import Vec2
from racing.entities.car import DRIVING, ELIMINATED, RESPAWNING
from racing.gameplay.race_types import COUNTDOWN
from tests.helpers import (
    advance_to_racing,
    circle_track,
    drive_forward,
    make_race,
    place_car,
)

FRAME = 1.0 / 60.0


def rules(**overrides) -> RaceRules:
    defaults = {"countdown": 0.0}
    defaults.update(overrides)
    return RaceRules(**defaults)


def test_leader_is_the_car_furthest_along():
    race = make_race(rules=rules())
    advance_to_racing(race)
    place_car(race, 0, 500.0)
    place_car(race, 1, 900.0)
    race.update(FRAME)

    assert race.leader() is race.car(1)
    assert race.ranking() == [1, 0]
    assert race.positions()[1] == 1


def test_last_life_eliminates_and_publishes_an_event():
    race = make_race(rules=rules(lives=1))
    advance_to_racing(race)
    car = race.car(0)
    car.body.position = Vec2(-100, -100)
    race.update(FRAME)

    assert car.state == ELIMINATED
    assert not car.is_present
    assert any(isinstance(event, CarEliminated) for event in race.bus.drain())


def test_eliminated_cars_rank_last():
    race = make_race(rules=rules(lives=1))
    advance_to_racing(race)
    place_car(race, 0, 900.0)
    place_car(race, 1, 400.0)
    race.update(FRAME)
    race.car(0).body.position = Vec2(-100, -100)
    race.update(FRAME)

    assert race.ranking()[-1] == 0


def test_four_players_can_race():
    race = make_race(rules=rules(), players=4)
    assert len(race.cars) == 4
    assert [car.label for car in race.cars] == ["P1", "P2", "P3", "P4"]
    assert len(race.ranking()) == 4


def test_the_road_is_a_band_around_the_racing_line():
    track = circle_track()
    position, heading = track.point_at(track.length * 0.3)
    side = Vec2.from_angle(heading).perpendicular()

    assert track.is_on_road(position)
    assert track.is_on_road(position + side * (track.half_width - 10.0))
    assert not track.is_on_road(position + side * (track.half_width + 10.0))


def test_brushing_the_kerb_does_not_cost_a_life():
    race = make_race(rules=rules())
    advance_to_racing(race)
    car = race.car(0)
    place_car(race, 0, race.track.length * 0.3)
    position, heading = race.track.point_at(car.last_distance)
    side = Vec2.from_angle(heading).perpendicular()

    car.body.position = position + side * (race.track.half_width + 4.0)
    race.update(FRAME)

    assert car.state == DRIVING
    assert car.lives == race.rules.lives


def test_a_real_overhang_still_falls_off():
    race = make_race(rules=rules())
    advance_to_racing(race)
    car = race.car(0)
    place_car(race, 0, race.track.length * 0.3)
    position, heading = race.track.point_at(car.last_distance)
    side = Vec2.from_angle(heading).perpendicular()

    car.body.position = position + side * (race.track.half_width + 40.0)
    race.update(FRAME)

    assert car.state == RESPAWNING
    assert car.lives == race.rules.lives - 1


def test_the_road_check_survives_a_stale_position_hint():
    track = circle_track()
    position, _ = track.point_at(track.length * 0.5)
    # hint says "near the start line" while the car is halfway round
    assert track.is_on_road(position, near=0.0)


def test_a_snapshot_round_trips_into_a_replica():
    race = make_race(rules=rules())
    advance_to_racing(race)
    drive_forward(race, 0, 400)
    race.update(FRAME, {})

    replica = make_race(track=race.track, rules=rules())
    for _ in range(40):
        replica.apply_snapshot(race.snapshot(), FRAME)

    source = race.car(0)
    copy = replica.car(0)
    assert (copy.position - source.position).length() < 2.0
    assert copy.progress == pytest.approx(source.progress, abs=0.2)
    assert copy.laps == source.laps
    assert copy.lives == source.lives
    assert replica.phase_name == race.phase_name


def test_a_malformed_snapshot_is_ignored_not_trusted():
    replica = make_race(rules=rules())
    replica.apply_snapshot(
        {"phase": "teleporting", "elapsed": "soon", "cars": [[1.0, 2.0], "junk", 7]}, FRAME
    )
    assert replica.phase_name == COUNTDOWN
    assert replica.elapsed == 0.0
    assert replica.car(0).position == replica.track.spawn(0).position


def test_ending_a_race_during_the_countdown_does_nothing():
    race = make_race(rules=RaceRules(countdown=3.0))
    race._end_race()
    assert race.phase_name == COUNTDOWN
    assert race.bus.drain() == []


def _park_far_from_camera(race) -> object:
    """Put car 0 on the road, but well outside the camera view."""
    car = race.car(0)
    distance = race.track.length / 2
    position, heading = race.track.point_at(distance)
    car.body.position = position
    car.body.heading = heading
    car.last_distance = distance
    car.offscreen_timer = 0.0
    assert race.track.is_on_road(car.position)
    assert not race.camera.contains(car.position)
    return car


def test_a_race_can_switch_off_the_off_screen_life_loss():
    race = make_race(rules=RaceRules(countdown=0.0, offscreen_life_loss=False))
    advance_to_racing(race)
    car = _park_far_from_camera(race)
    for _ in range(10):
        race._update_offscreen(1.0)
    assert car.lives == race.rules.lives


def test_a_normal_race_still_loses_a_life_off_screen():
    race = make_race(rules=RaceRules(countdown=0.0))
    advance_to_racing(race)
    car = _park_far_from_camera(race)
    for _ in range(10):
        race._update_offscreen(1.0)
    assert car.lives == race.rules.lives - 1


def test_training_crashes_respawn_without_costing_a_life():
    race = make_race(rules=RaceRules(countdown=0.0, life_loss=False))
    advance_to_racing(race)
    car = race.car(0)
    car.body.position = Vec2(-5000.0, -5000.0)
    race._update_laps()
    for _ in range(5):
        race._simulate(1 / 60, {})
    assert car.lives == race.rules.lives
    assert car.is_present
