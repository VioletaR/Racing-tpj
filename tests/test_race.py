import pytest

from racing.config.tuning import RaceRules
from racing.core.events import (
    CarCrashed,
    CarEliminated,
    CarRespawned,
    LapCompleted,
    RaceFinished,
)
from racing.core.intent import Intent
from racing.core.vec2 import Vec2
from racing.entities.car import DRIVING, ELIMINATED, RESPAWNING
from racing.gameplay.race import COUNTDOWN, FINISHED, RACING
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


def test_race_waits_for_the_countdown():
    race = make_race(rules=RaceRules(countdown=1.0))
    assert race.phase_name == COUNTDOWN
    assert race.countdown_remaining == pytest.approx(1.0)
    for _ in range(61):
        race.update(FRAME)
    assert race.phase_name == RACING


def test_cars_do_not_move_before_the_start():
    race = make_race(rules=RaceRules(countdown=1.0))
    start = race.car(0).position
    for _ in range(30):
        race.update(FRAME, {0: Intent(throttle=1.0)})
    assert race.car(0).position == start


def test_progress_starts_behind_the_line():
    race = make_race(rules=rules())
    advance_to_racing(race)
    for car in race.cars:
        assert car.progress < 0.0  # on the grid, before the start line


def test_crossing_the_line_completes_a_lap():
    race = make_race(rules=rules())
    advance_to_racing(race)
    car = race.car(0)
    length = race.track.length

    drive_forward(race, 0, length / 2)
    assert car.laps == 0

    drive_forward(race, 0, length / 2 + 300)
    assert car.laps == 1
    assert any(isinstance(event, LapCompleted) for event in race.bus.drain())


def test_first_car_to_the_lap_target_wins():
    race = make_race(rules=rules(laps_to_win=1))
    advance_to_racing(race)
    drive_forward(race, 0, race.track.length + 300)

    assert race.is_over
    assert race.phase_name == FINISHED
    finished = [event for event in race.bus.drain() if isinstance(event, RaceFinished)]
    assert len(finished) == 1
    assert finished[0].ranking[0] == 0


def test_falling_off_costs_a_life_and_starts_a_respawn():
    race = make_race(rules=rules(respawn_delay=0.5))
    advance_to_racing(race)
    car = race.car(0)
    car.body.position = Vec2(-100, -100)
    race.update(FRAME)
    assert car.lives == 2
    assert car.state == RESPAWNING
    assert any(isinstance(event, CarCrashed) for event in race.bus.drain())


def test_respawn_at_the_start_lands_just_behind_the_line():
    race = make_race(rules=rules(respawn_delay=0.0))
    advance_to_racing(race)
    car = race.car(0)
    start = race.track.point_at(0.0)[0]
    car.body.position = Vec2(-100, -100)
    race.update(FRAME)

    assert car.state == DRIVING
    assert (car.position - start).length() < 500
    assert race.camera.view.contains(car.position)
    assert any(isinstance(event, CarRespawned) for event in race.bus.drain())


def test_respawn_reuses_the_crash_position_when_it_is_on_screen():
    race = make_race(rules=rules(respawn_delay=0.0))
    advance_to_racing(race)
    car = race.car(0)
    target = race.track.length * 0.25
    place_car(race, 0, target)
    place_car(race, 1, target - 150.0)  # the pack is right behind
    race.update(FRAME)
    race.camera.snap(car.position, race.track.width_px, race.track.height_px)

    car.body.position = Vec2(-100, -100)
    race.update(FRAME)

    assert car.state == DRIVING
    assert car.progress == pytest.approx(target, abs=1.0)
    assert race.camera.view.contains(car.position)


def test_crash_far_behind_rejoins_near_the_leader():
    race = make_race(rules=rules(respawn_delay=0.0))
    advance_to_racing(race)
    leader, chaser = race.car(0), race.car(1)
    length = race.track.length
    place_car(race, 0, length * 0.4)
    place_car(race, 1, length * 0.1)  # more than a screen behind
    race.update(FRAME)
    race.camera.snap(leader.position, race.track.width_px, race.track.height_px)

    chaser.body.position = Vec2(-100, -100)
    race.update(FRAME)

    assert chaser.state == DRIVING
    assert race.camera.view.contains(chaser.position)
    assert 0.0 < leader.progress - chaser.progress <= 600.0


def test_off_screen_costs_a_life_and_respawns_into_view():
    race = make_race(rules=rules(offscreen_grace=0.05, respawn_delay=0.0))
    race.powerups.zones.clear()  # isolate the respawn rule from pickups on the line
    advance_to_racing(race)
    leader, chaser = race.car(0), race.car(1)
    length = race.track.length
    place_car(race, 0, length * 0.5)
    place_car(race, 1, length * 0.05)
    race.update(FRAME)
    race.camera.snap(leader.position, race.track.width_px, race.track.height_px)

    for _ in range(5):
        race.update(FRAME)

    assert chaser.lives == 2
    assert chaser.state == DRIVING
    assert race.camera.view.contains(chaser.position)


def test_camera_ignores_a_car_that_is_respawning():
    race = make_race(rules=rules(respawn_delay=1.0))
    advance_to_racing(race)
    leader, chaser = race.car(0), race.car(1)
    length = race.track.length
    place_car(race, 0, length * 0.5)
    place_car(race, 1, length * 0.45)
    race.update(FRAME)
    race.camera.snap(leader.position, race.track.width_px, race.track.height_px)

    leader.body.position = Vec2(-100, -100)
    race.update(FRAME)

    assert leader.state == RESPAWNING
    assert race.camera_focus() == chaser.position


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
