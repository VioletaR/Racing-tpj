import random

import pytest

from racing.config.tuning import RaceRules
from racing.world.generator import MIN_LENGTH, generate_track, random_draft
from racing.world.spline import COLUMNS, ROWS
from racing.world.tilemap import Surface
from racing.world.track_builder import MIN_CONTROL_POINTS
from tests.helpers import advance_to_racing, make_race

FRAME = 1.0 / 60.0


def obstacles_of(track) -> int:
    return sum(1 for row in track.tiles.grid for kind in row if kind is Surface.OBSTACLE)


def test_a_random_draft_stays_inside_the_map():
    draft = random_draft(random.Random(1))
    assert len(draft.control_points) >= MIN_CONTROL_POINTS
    for x, y in draft.control_points:
        assert 0.0 < x < COLUMNS
        assert 0.0 < y < ROWS


def test_generation_is_deterministic_for_a_seed():
    assert generate_track(seed=7).centerline == generate_track(seed=7).centerline
    assert generate_track(seed=7).centerline != generate_track(seed=8).centerline


def test_a_generated_track_is_playable():
    track = generate_track(seed=3)
    assert track.length >= MIN_LENGTH
    assert len(track.spawns) == 4
    for spawn in track.spawns:
        assert track.is_on_road(spawn.position)
    for point in track.centerline:
        assert track.is_on_road(point)


@pytest.mark.parametrize("seed", range(20))
def test_every_seed_generates_a_circuit(seed):
    track = generate_track(seed=seed)
    assert track.length >= MIN_LENGTH


def test_generated_circuits_can_have_blocks():
    total = sum(obstacles_of(generate_track(seed=seed)) for seed in range(12))
    assert total > 0


def test_a_generated_track_can_be_raced():
    race = make_race(track=generate_track(seed=5), rules=RaceRules(countdown=0.0), players=4)
    advance_to_racing(race)
    for _ in range(90):
        race.update(FRAME, {})
    assert len(race.cars) == 4
    assert all(car.is_present for car in race.cars)
