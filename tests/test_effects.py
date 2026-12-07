import pytest

from racing.config.tuning import CarTuning, EffectsTuning
from racing.core.vec2 import Vec2
from racing.entities.car import Car
from racing.render.effects import Effects, lateral_slip
from racing.world.track import Spawn

FRAME = 1.0 / 60.0


def make_car(velocity: Vec2) -> Car:
    car = Car.on_spawn(0, "P1", "blue", Spawn(Vec2(100, 100), 0.0), CarTuning(), 3)
    car.body.velocity = velocity
    return car


def test_lateral_slip_measures_sideways_speed():
    assert lateral_slip(make_car(Vec2(0, 300))) == pytest.approx(300)
    assert lateral_slip(make_car(Vec2(400, 0))) == pytest.approx(0)


def test_straight_line_driving_leaves_no_marks():
    effects = Effects()
    car = make_car(Vec2(400, 0))
    for _ in range(10):
        effects.update(FRAME, [car])
    assert effects.mark_count == 0
    assert effects.smoke_count == 0


def test_drifting_emits_marks_and_smoke():
    effects = Effects()
    car = make_car(Vec2(400, 250))
    for _ in range(30):
        effects.update(FRAME, [car])
    assert effects.mark_count > 0
    assert effects.smoke_count > 0


def test_slow_cars_leave_no_marks():
    effects = Effects()
    car = make_car(Vec2(10, 100))  # sliding, but below min_speed
    for _ in range(30):
        effects.update(FRAME, [car])
    assert effects.mark_count == 0


def test_marks_expire_once_the_car_stops_drifting():
    effects = Effects(EffectsTuning(mark_lifetime=0.05))
    car = make_car(Vec2(400, 250))
    effects.update(FRAME, [car])
    assert effects.mark_count > 0
    car.body.velocity = Vec2(400, 0)
    for _ in range(10):
        effects.update(FRAME, [car])
    assert effects.mark_count == 0


def test_marks_are_capped():
    from racing.render.particles import MAX_MARKS

    effects = Effects()
    car = make_car(Vec2(400, 250))
    for _ in range(2000):
        effects.update(FRAME, [car])
    assert effects.mark_count <= MAX_MARKS
