import random

import pytest

from racing.ai.driver import NeuralDriver
from racing.ai.evolution import EvolutionConfig
from racing.ai.goals import CLOSE, GOALS, GOALS_BY_NAME, KILLING, NORMAL, SAFE
from racing.ai.heat import CarStats
from racing.ai.network import LAYERS_POWERUPS, Network, layers_for, perception_of, random_genome
from racing.ai.track_field import RoadField
from racing.ai.trainer import Trainer
from racing.config.tuning import RaceRules
from racing.core.vec2 import Vec2
from racing.gameplay.powerup_types import Puddle
from tests.helpers import advance_to_racing, circle_track, make_race


def tiny_config(**overrides) -> EvolutionConfig:
    values = {"population": 4, "heat_size": 4, "generations": 1, "seconds": 2.0, "seed": 5}
    values.update(overrides)
    return EvolutionConfig(**values)


def goal_trainer(goal):
    return Trainer(circle_track(), tiny_config(), goal=goal)


def driving_car(trainer):
    race = make_race(track=trainer.track, rules=RaceRules(countdown=0.0), players=1)
    car = race.car(0)
    car.progress = 900.0
    return car, race


def test_the_layouts_map_to_the_two_perceptions():
    assert layers_for("road")[0] == 7
    assert layers_for("powerups")[0] == 14
    assert perception_of(layers_for("powerups")) == "powerups"
    assert perception_of(layers_for("road")) == "road"


def test_a_road_network_gets_seven_inputs():
    race = make_race(rules=RaceRules(countdown=0.0), players=1)
    advance_to_racing(race)
    car = race.car(0)
    driver = NeuralDriver(
        Network(random_genome(random.Random(1))), car, race.track, RoadField(race.track)
    )
    assert len(driver.inputs()) == 7


def test_a_wide_network_senses_pickups_puddles_and_its_own_timers():
    race = make_race(rules=RaceRules(countdown=0.0), players=1)
    advance_to_racing(race)
    car = race.car(0)
    zone = race.powerups.zones[0]
    car.body.position = zone.position + Vec2(120.0, 0.0)
    car.boost_timer = 2.0
    race.powerups.puddles = [Puddle(car.position + Vec2(90.0, 0.0), 5.0, -1, 0.0)]
    driver = NeuralDriver(
        Network(random_genome(random.Random(2), LAYERS_POWERUPS), LAYERS_POWERUPS),
        car,
        race.track,
        RoadField(race.track),
        race.powerups,
    )
    inputs = driver.inputs()
    assert len(inputs) == 14
    pickup_distance, puddle_distance = inputs[8], inputs[10]
    assert 0.0 < pickup_distance < 0.5  # 120 px of the 420 px range
    assert 0.0 < puddle_distance < 0.5
    assert inputs[11] == pytest.approx(0.5)  # half the boost duration left
    assert inputs[12] == pytest.approx(0.0)


def test_killing_goal_pays_more_for_a_kill():
    normal = goal_trainer(NORMAL)
    killing = goal_trainer(KILLING)
    car, _race = driving_car(normal)
    normal_gain = normal._fitness(car, CarStats(kills=1)) - normal._fitness(car, CarStats())
    kill_gain = killing._fitness(car, CarStats(kills=1)) - killing._fitness(car, CarStats())
    assert kill_gain > normal_gain


def test_safe_goal_punishes_losing_a_life_more():
    normal = goal_trainer(NORMAL)
    safe = goal_trainer(SAFE)
    car, _race = driving_car(normal)
    normal_loss = normal._fitness(car, CarStats()) - normal._fitness(car, CarStats(losses=1))
    safe_loss = safe._fitness(car, CarStats()) - safe._fitness(car, CarStats(losses=1))
    assert safe_loss > normal_loss * 2


def test_only_the_racing_goal_ranks_finishers_above_everyone():
    normal = goal_trainer(NORMAL)
    killing = goal_trainer(KILLING)
    car, _race = driving_car(normal)
    car.finished_at = 12.0
    assert normal._fitness(car, CarStats()) > 500_000
    other, _race2 = driving_car(killing)
    other.finished_at = 12.0
    assert killing._fitness(other, CarStats()) < 500_000


def test_safe_goal_values_the_lives_still_held():
    safe = goal_trainer(SAFE)
    car, _race = driving_car(safe)
    car.lives = 3
    full = safe._fitness(car, CarStats())
    car.lives = 1
    hurt = safe._fitness(car, CarStats())
    assert full > hurt


def test_goals_are_keyed_by_name():
    assert set(GOALS_BY_NAME) == {"normal", "killing", "safe", "close"}
    assert set(GOALS_BY_NAME) == {goal.name for goal in GOALS}


def test_close_goal_pays_for_staying_near_rivals():
    close = goal_trainer(CLOSE)
    car, _race = driving_car(close)
    base = close._fitness(car, CarStats())
    near = close._fitness(car, CarStats(close_seconds=5.0))
    assert near == pytest.approx(base + 5.0 * CLOSE.close * close.track.length)


def test_only_the_close_goal_rewards_proximity():
    normal = goal_trainer(NORMAL)
    car, _race = driving_car(normal)
    assert normal._fitness(car, CarStats(close_seconds=5.0)) == normal._fitness(car, CarStats())


def test_closeness_is_measured_per_car():
    from racing.ai.heat import Heat

    trainer = goal_trainer(CLOSE)
    race = make_race(track=trainer.track, rules=RaceRules(countdown=0.0), players=2)
    advance_to_racing(race)
    first, second = race.car(0), race.car(1)
    second.body.position = first.body.position + Vec2(200.0, 0.0)
    heat = Heat(race=race, drivers={}, genomes=[])
    trainer._track_closeness(heat)
    trainer._track_closeness(heat)
    assert heat.of(0).close_seconds > 0.0
    assert heat.of(1).close_seconds > 0.0

    before = (heat.of(0).close_seconds, heat.of(1).close_seconds)
    second.body.position = first.body.position + Vec2(2000.0, 0.0)
    trainer._track_closeness(heat)
    assert (heat.of(0).close_seconds, heat.of(1).close_seconds) == before


def test_training_in_the_wide_layout_records_fourteen_inputs():
    trainer = Trainer(circle_track(), tiny_config(layers=LAYERS_POWERUPS))
    guard = 0
    while not trainer.done and guard < 2000:
        trainer.advance(500)
        guard += 1
    summary = trainer.summaries[-1]
    assert summary.layers == LAYERS_POWERUPS
    assert len(summary.recording[0]["inputs"]) == 14
