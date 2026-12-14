import pytest

from racing.ai.evolution import EvolutionConfig
from racing.ai.fitness import FINISH_BONUS, FRONT_BONUS_PER_SECOND, KILL_BONUS_FRACTION
from racing.ai.heat import CarStats
from racing.ai.trainer import Trainer
from racing.config.tuning import RaceRules
from racing.core.events import CarCrashed
from racing.core.vec2 import Vec2
from tests.helpers import advance_to_racing, circle_track, make_race


def tiny_config(**overrides) -> EvolutionConfig:
    values = {
        "population": 4,
        "heat_size": 4,
        "generations": 2,
        "seconds": 3.0,
        "seed": 1,
    }
    values.update(overrides)
    return EvolutionConfig(**values)


def run_to_the_end(trainer: Trainer) -> None:
    guard = 0
    while not trainer.done and guard < 10_000:
        trainer.advance(500)
        guard += 1
    assert trainer.done


def test_a_heat_can_be_larger_than_the_spawn_points():
    track = circle_track()
    trainer = Trainer(track, tiny_config(heat_size=8, population=8))
    trainer.advance(2)
    race = trainer.current_race
    assert race is not None
    assert len(race.cars) == 8
    assert len({car.position for car in race.cars}) > len(track.spawns)


def test_power_ups_and_the_mode_are_configurable():
    trainer = Trainer(circle_track(), tiny_config(generations=1), powerups=False, hot_potato=True)
    trainer.advance(2)
    race = trainer.current_race
    assert race is not None
    assert race.hot_potato is True
    assert race.powerups.zones == []


def make_trainer(track=None, **overrides) -> Trainer:
    return Trainer(track or circle_track(), tiny_config(**overrides))


def test_fitness_penalises_losing_lives():
    trainer = make_trainer()
    car = make_race_car(trainer)
    base = trainer._fitness(car, CarStats())
    hurt = trainer._fitness(car, CarStats(losses=2))
    assert hurt == base - 2 * trainer.goal.life * trainer.track.length


def test_fitness_rewards_kills_and_leading():
    trainer = make_trainer()
    car = make_race_car(trainer)
    base = trainer._fitness(car, CarStats())
    killer = trainer._fitness(car, CarStats(kills=3))
    leader = trainer._fitness(car, CarStats(front_seconds=4.0))
    lap = trainer.track.length
    assert killer == base + 3 * KILL_BONUS_FRACTION * lap
    assert leader == base + 4.0 * FRONT_BONUS_PER_SECOND * lap


def test_finishers_outrank_everyone_and_the_fastest_wins():
    trainer = make_trainer()
    car = make_race_car(trainer)
    car.finished_at = 30.0
    first = trainer._fitness(car, CarStats(front_seconds=100.0, kills=9))
    car.finished_at = 20.0
    second = trainer._fitness(car, CarStats())
    assert second == pytest.approx(FINISH_BONUS - 20.0)
    assert second > first


def test_scoring_scales_with_the_track():
    short = make_trainer(circle_track(radius_x=12.0, radius_y=8.0))
    long = make_trainer(circle_track(radius_x=20.0, radius_y=14.0))
    penalty_short = short.goal.life * short.track.length
    penalty_long = long.goal.life * long.track.length
    assert penalty_long > penalty_short


def test_crashes_name_the_car_that_caused_them():
    race = make_race(rules=RaceRules(countdown=0.0), players=2)
    race.powerups.zones.clear()
    advance_to_racing(race)
    race.force_crash(race.car(1), "bomb", by=0)
    events = [event for event in race.bus.drain() if isinstance(event, CarCrashed)]
    assert events[0].car_id == 1
    assert events[0].by_car_id == 0


def test_hot_potato_contact_credits_both_cars():
    race = make_race(rules=RaceRules(countdown=0.0), players=2)
    race.powerups.zones.clear()
    race.hot_potato = True
    advance_to_racing(race)
    first, second = race.car(0), race.car(1)
    second.body.position = first.position + Vec2(4.0, 0.0)
    race.update(1.0 / 60.0, {})
    events = [event for event in race.bus.drain() if isinstance(event, CarCrashed)]
    pairs = {(event.car_id, event.by_car_id) for event in events}
    assert pairs == {(0, 1), (1, 0)}


def make_race_car(trainer: Trainer):
    race = make_race(track=trainer.track, rules=RaceRules(countdown=0.0))
    car = race.car(0)
    car.progress = 900.0
    return car


def test_a_finished_race_ends_the_heat_even_if_cars_still_drive():
    from racing.gameplay.race_types import COUNTDOWN, RACING

    trainer = make_trainer(generations=1)
    trainer.advance(1)
    heat = trainer.heat
    assert heat is not None
    for _ in range(6):
        heat.race.update(1.0 / 60.0, {})
    assert heat.race.phase_name in {COUNTDOWN, RACING}
    heat.race._end_race()
    assert heat.race.is_over
    assert trainer._heat_over(heat) is True


def test_the_heat_has_a_frame_guard():
    trainer = make_trainer(generations=1)
    trainer.advance(1)
    heat = trainer.heat
    assert heat is not None
    from racing.ai.timing import GUARD_FRAMES, heat_seconds

    limit = heat_seconds(heat.race.track, heat.race.rules, trainer.config.seconds)
    heat.frames = int(limit * 60) + GUARD_FRAMES + 1
    assert trainer._heat_over(heat) is True


def test_pickups_are_counted_from_events():
    from racing.ai.heat import Heat
    from racing.core.events import PowerUpCollected

    trainer = make_trainer()
    race = make_race(track=trainer.track, rules=RaceRules(countdown=0.0), players=1)
    heat = Heat(race=race, drivers={}, genomes=[])
    race.bus.publish(PowerUpCollected(car_id=0, kind="speed"))
    race.bus.publish(PowerUpCollected(car_id=0, kind="bomb"))
    trainer._read_events(heat)
    assert heat.of(0).powerups == 2


def test_every_goal_pays_something_for_a_pickup():
    from racing.ai.goals import GOALS
    from racing.ai.heat import CarStats as Stats

    for goal in GOALS:
        trainer = Trainer(circle_track(), tiny_config(generations=1), goal=goal)
        test_car = make_race_car(trainer)
        base = trainer._fitness(test_car, Stats())
        paid = trainer._fitness(test_car, Stats(powerups=1))
        assert paid > base
