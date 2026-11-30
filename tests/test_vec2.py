import math

import pytest

from racing.core.vec2 import Vec2, wrap_angle


def test_vector_arithmetic():
    a, b = Vec2(1, 2), Vec2(3, 5)
    assert a + b == Vec2(4, 7)
    assert b - a == Vec2(2, 3)
    assert a * 2 == Vec2(2, 4)
    assert 2 * a == Vec2(2, 4)
    assert -a == Vec2(-1, -2)
    assert a / 2 == Vec2(0.5, 1)


def test_length_and_normalisation():
    assert Vec2(3, 4).length() == 5
    assert Vec2(3, 4).length_squared() == 25
    assert Vec2(3, 4).normalized().length() == 1
    assert Vec2().normalized() == Vec2()
    assert Vec2(10, 0).clamped_length(4).length() == 4
    assert Vec2(1, 0).clamped_length(4) == Vec2(1, 0)


def test_dot_and_perpendicular():
    assert Vec2(1, 0).dot(Vec2(0, 1)) == 0
    assert Vec2(1, 0).perpendicular() == Vec2(0, 1)


def test_rotation_is_clockwise_in_screen_space():
    rotated = Vec2(1, 0).rotated(math.pi / 2)
    assert math.isclose(rotated.x, 0.0, abs_tol=1e-9)
    assert math.isclose(rotated.y, 1.0, abs_tol=1e-9)


def test_from_angle_and_angle_round_trip():
    for angle in (-2.0, 0.0, 0.5, math.pi):
        vector = Vec2.from_angle(angle, 3.0)
        assert math.isclose(vector.length(), 3.0)
        assert math.isclose(vector.angle(), angle, abs_tol=1e-9)


def test_lerp():
    assert Vec2.lerp(Vec2(0, 0), Vec2(10, 20), 0.5) == Vec2(5, 10)
    assert Vec2.lerp(Vec2(0, 0), Vec2(10, 20), 0.0) == Vec2()


def test_wrap_angle():
    assert math.isclose(abs(wrap_angle(3 * math.pi)), math.pi)
    assert math.isclose(wrap_angle(0.5), 0.5)


def test_division_by_zero_is_loud():
    with pytest.raises(ZeroDivisionError):
        Vec2(1, 1) / 0
