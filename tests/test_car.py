import pytest

from racing.config.tuning import CarTuning
from racing.core.vec2 import Vec2
from racing.entities.car import DRIVING, ELIMINATED, FINISHED, RESPAWNING, Car
from racing.world.track import Spawn

FRAME = 1.0 / 60.0


def make_car(lives: int = 3) -> Car:
    return Car.on_spawn(0, "P1", "blue", Spawn(Vec2(100, 100), 0.0), CarTuning(), lives)


def test_spawn_starts_driving_with_full_lives():
    car = make_car()
    assert car.state == DRIVING
    assert car.label == "P1"
    assert car.lives == 3
    assert car.laps == 0


def test_car_moves_while_driving():
    car = make_car()
    from racing.core.intent import Intent

    for _ in range(60):
        car.drive(Intent(throttle=1.0), FRAME)
    assert car.position.x > 100


def test_crash_cancels_momentum():
    car = make_car()
    car.body.velocity = Vec2(300, 0)
    car.begin_respawn(0.5)
    assert car.state == RESPAWNING
    assert car.body.velocity == Vec2()
    assert not car.respawn_ready


def test_respawn_timer_then_driving_again():
    car = make_car()
    car.begin_respawn(0.2)
    car.tick_respawn(0.2)
    assert car.respawn_ready
    car.respawn_at(Spawn(Vec2(10, 20), 1.0))
    assert car.state == DRIVING
    assert car.position == Vec2(10, 20)
    assert car.body.heading == 1.0


def test_respawning_car_ignores_driver_input():
    from racing.core.intent import Intent

    car = make_car()
    car.begin_respawn(1.0)
    for _ in range(10):
        car.drive(Intent(throttle=1.0), FRAME)
    assert car.position == Vec2(100, 100)


def test_elimination_removes_the_car_from_the_picture():
    car = make_car(lives=1)
    car.eliminate()
    assert car.state == ELIMINATED
    assert not car.is_present
    assert not car.is_driving


def test_finish_records_the_race_time():
    car = make_car()
    car.finish(12.5)
    assert car.state == FINISHED
    assert car.finished_at == pytest.approx(12.5)


def test_progress_is_a_distance_along_the_racing_line():
    car = make_car()
    assert car.progress == 0.0
    car.progress = 1234.5
    assert car.progress == pytest.approx(1234.5)
