import pytest

from racing.config.tuning import CarTuning
from racing.core.intent import Intent
from racing.core.vec2 import Vec2
from racing.physics.body import Body, step_body, substep_count
from racing.physics.collision import resolve_bodies, resolve_solid_tiles
from racing.world.tilemap import Surface, TileMap

FRAME = 1.0 / 60.0


def drive(body: Body, intent: Intent, frames: int, tuning: CarTuning | None = None) -> None:
    for _ in range(frames):
        step_body(body, intent, FRAME, tuning or CarTuning())


def test_throttle_accelerates_forward():
    body = Body()
    drive(body, Intent(throttle=1.0), 30)
    assert body.forward_speed > 200
    assert body.position.x > 0


def test_speed_is_capped():
    tuning = CarTuning()
    body = Body()
    drive(body, Intent(throttle=1.0), 600, tuning)
    assert body.forward_speed == pytest.approx(tuning.max_speed, rel=1e-6)


def test_a_stationary_car_cannot_steer():
    body = Body()
    drive(body, Intent(steer=1.0), 10)
    assert body.heading == 0.0
    assert body.position == Vec2()


def test_steering_turns_a_moving_car():
    body = Body(heading=0.0, velocity=Vec2(300, 0))
    drive(body, Intent(throttle=1.0, steer=1.0), 10)
    assert body.heading > 0.0


def test_braking_reduces_speed():
    body = Body(heading=0.0, velocity=Vec2(400, 0))
    step_body(body, Intent(throttle=-1.0), FRAME, CarTuning())
    assert body.forward_speed < 400


def test_drag_stops_a_coasting_car():
    body = Body(heading=0.0, velocity=Vec2(200, 0))
    drive(body, Intent(), 600)
    assert body.speed < 5


def test_lateral_velocity_is_damped_by_grip():
    body = Body(heading=0.0, velocity=Vec2(0, 200))
    drive(body, Intent(), 30)
    assert abs(body.velocity.y) < 40


def test_substeps_keep_displacement_bounded():
    assert substep_count(Vec2(), FRAME) == 1
    assert substep_count(Vec2(600, 0), FRAME) == 2
    assert substep_count(Vec2(10_000, 0), FRAME) <= 8


def test_obstacle_pushes_the_car_out():
    obstacle = Surface.OBSTACLE
    tiles = TileMap(grid=((Surface.ROAD, obstacle), (Surface.ROAD, Surface.ROAD)), tile_size=48)
    # 24,24 is the exact centre of the obstacle tile at (48..96, 0..48).
    body = Body(position=Vec2(72, 24))
    assert resolve_solid_tiles(tiles, body, 15.0)
    assert not tiles.is_solid(body.position.x, body.position.y)


def test_obstacle_contact_kills_inward_velocity():
    tiles = TileMap(grid=((Surface.OBSTACLE,),), tile_size=48)
    body = Body(position=Vec2(10, 24), velocity=Vec2(300, 0))
    resolve_solid_tiles(tiles, body, 15.0)
    assert body.velocity.x <= 0


def test_two_cars_separate_and_exchange_momentum():
    first = Body(position=Vec2(0, 0), velocity=Vec2(100, 0))
    second = Body(position=Vec2(20, 0), velocity=Vec2(-100, 0))
    assert resolve_bodies(first, second, 15.0)
    assert (second.position - first.position).length() == pytest.approx(30.0)
    assert first.velocity.x < 0 < second.velocity.x


def test_apart_cars_do_not_collide():
    first = Body(position=Vec2(0, 0))
    second = Body(position=Vec2(100, 0))
    assert not resolve_bodies(first, second, 15.0)
