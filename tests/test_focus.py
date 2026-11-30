from racing.config.tuning import CarTuning
from racing.core.vec2 import Vec2
from racing.entities.car import Car
from racing.gameplay.focus import choose_focus
from racing.world.track import Spawn

MARGIN = 5.0


def make_car(car_id: int, x: float) -> Car:
    spawn = Spawn(Vec2(x, 0.0), 0.0)
    return Car.on_spawn(car_id, f"P{car_id + 1}", "blue", spawn, CarTuning(), 3)


def ahead(car: Car) -> float:
    return car.body.position.x


def test_no_cars_means_no_focus():
    assert choose_focus([], None, ahead, MARGIN) is None


def test_first_choice_is_the_leading_car():
    cars = [make_car(0, 10.0), make_car(1, 20.0)]
    assert choose_focus(cars, None, ahead, MARGIN) == 1


def test_focus_stays_inside_the_margin():
    cars = [make_car(0, 10.0), make_car(1, 12.0)]
    assert choose_focus(cars, 0, ahead, MARGIN) == 0


def test_focus_switches_when_the_lead_is_clear():
    cars = [make_car(0, 10.0), make_car(1, 20.0)]
    assert choose_focus(cars, 0, ahead, MARGIN) == 1


def test_focus_keeps_the_current_car_when_it_still_leads():
    cars = [make_car(0, 30.0), make_car(1, 20.0)]
    assert choose_focus(cars, 0, ahead, MARGIN) == 0


def test_focus_falls_back_when_the_current_car_is_eliminated():
    cars = [make_car(0, 10.0), make_car(1, 5.0)]
    cars[0].eliminate()
    assert choose_focus(cars, 0, ahead, MARGIN) == 1
