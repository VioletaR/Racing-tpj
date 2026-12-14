"""Training heats: length, rules and the pace the population is judged at."""

from racing.ai.evolution import EvolutionConfig
from racing.ai.timing import PACE, heat_seconds
from racing.ai.trainer import Trainer
from racing.config.tuning import CarTuning, RaceRules
from tests.helpers import circle_track


def tiny_config(**overrides) -> EvolutionConfig:
    values = {"population": 4, "heat_size": 4, "generations": 1, "seconds": 10.0, "seed": 3}
    values.update(overrides)
    return EvolutionConfig(**values)


def test_training_rules_are_one_lap_without_elimination():
    trainer = Trainer(circle_track(), tiny_config())
    assert trainer.rules.laps_to_win == 1
    assert trainer.rules.lives == 5
    assert trainer.rules.offscreen_life_loss is False
    assert trainer.rules.life_loss is False


def test_a_normal_race_keeps_the_death_rules():
    rules = RaceRules()
    assert rules.offscreen_life_loss is True
    assert rules.life_loss is True


def test_a_heat_is_long_enough_for_a_car_to_finish():
    track = circle_track()
    rules = RaceRules(laps_to_win=1, countdown=0.0)
    needed = track.length / (CarTuning().max_speed * PACE)
    assert heat_seconds(track, rules, 1.0) > needed
    assert heat_seconds(track, rules, 1.0) > 10.0


def test_a_longer_setting_wins_over_the_computed_floor():
    track = circle_track()
    rules = RaceRules(laps_to_win=1, countdown=0.0)
    assert heat_seconds(track, rules, 500.0) == 500.0
