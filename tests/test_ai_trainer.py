import math
from itertools import pairwise

import pytest

from racing.ai.evolution import EvolutionConfig
from racing.ai.network import genome_size
from racing.ai.store import load_network, load_recording, save_network
from racing.ai.trainer import (
    FINISH_BONUS,
    FRONT_BONUS_PER_SECOND,
    KILL_BONUS_FRACTION,
    LIFE_PENALTY_FRACTION,
    CarStats,
    Trainer,
)
from racing.config.tuning import RaceRules
from racing.core.events import CarCrashed
from racing.core.vec2 import Vec2
from racing.world.loader import build_track
from racing.world.track_builder import TrackDraft, build_payload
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


def test_a_short_run_finishes_and_saves(tmp_path):
    trainer = Trainer(
        circle_track(),
        tiny_config(),
        network_dir=tmp_path / "nets",
        recording_dir=tmp_path / "recs",
    )
    run_to_the_end(trainer)

    assert len(trainer.summaries) == 2
    assert trainer.summaries[0].best_score > -10_000
    assert trainer.summaries[-1].recording
    assert (tmp_path / "nets" / "gen_001.json").exists()
    recording = load_recording(tmp_path / "recs" / "gen_002.json")
    assert recording is not None
    assert recording["track"] == trainer.track.name
    assert recording["frames"]


def test_training_resumes_from_a_saved_network(tmp_path):
    genome = [0.1] * genome_size()
    path = tmp_path / "gen_001.json"
    save_network(path, genome, {"generation": 1})
    loaded = load_network(path)
    assert loaded is not None
    trainer = Trainer(circle_track(), tiny_config(generations=1), seed_genome=loaded[0])
    assert trainer.population[0] == genome
    assert any(candidate != genome for candidate in trainer.population[1:])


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


def test_a_malformed_network_file_is_rejected(tmp_path):
    path = tmp_path / "bad.json"
    path.write_text("{not json", encoding="utf-8")
    assert load_network(path) is None
    path.write_text('{"layers": [7, 4], "genome": [1, 2]}', encoding="utf-8")
    assert load_network(path) is None


def make_trainer(track=None, **overrides) -> Trainer:
    return Trainer(track or circle_track(), tiny_config(**overrides))


def test_fitness_penalises_losing_lives():
    trainer = make_trainer()
    car = make_race_car(trainer)
    base = trainer._fitness(car, CarStats())
    hurt = trainer._fitness(car, CarStats(losses=2))
    assert hurt == base - 2 * LIFE_PENALTY_FRACTION * trainer.track.length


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
    penalty_short = LIFE_PENALTY_FRACTION * short.track.length
    penalty_long = LIFE_PENALTY_FRACTION * long.track.length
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


def named_track(name: str):
    points = [
        (
            25.0 + 16.0 * math.cos(math.tau * index / 8),
            16.5 + 10.0 * math.sin(math.tau * index / 8),
        )
        for index in range(8)
    ]
    return build_track(build_payload(TrackDraft(name=name, control_points=points)))


def test_random_maps_rotate_between_generations():
    tracks = [named_track(f"map {index}") for index in range(3)]
    trainer = Trainer(
        tracks[0],
        tiny_config(generations=3, seconds=2.0),
        tracks=tracks,
    )
    run_to_the_end(trainer)
    names = [summary.track_name for summary in trainer.summaries]
    assert all(name in {track.name for track in tracks} for name in names)
    assert all(first != second for first, second in pairwise(names))


def test_a_random_run_is_reproducible_with_the_same_seed():
    tracks = [named_track(f"map {index}") for index in range(3)]
    first = Trainer(tracks[0], tiny_config(generations=3, seconds=2.0), tracks=tracks)
    second = Trainer(tracks[0], tiny_config(generations=3, seconds=2.0), tracks=tracks)
    run_to_the_end(first)
    run_to_the_end(second)
    assert [s.track_name for s in first.summaries] == [s.track_name for s in second.summaries]


def test_each_generation_races_on_its_own_track():
    tracks = [named_track(f"map {index}") for index in range(2)]
    trainer = Trainer(tracks[0], tiny_config(generations=2, seconds=2.0), tracks=tracks)
    seen = set()
    while not trainer.done:
        trainer.advance(10)
        if trainer.current_race is not None:
            assert trainer.field.track.name == trainer.track.name
            seen.add(trainer.track.name)
    assert len(seen) == 2


def test_a_finished_race_ends_the_heat_even_if_cars_still_drive():
    from racing.gameplay.race import COUNTDOWN, RACING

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
    heat.frames = int(trainer.config.seconds * 60) + 1000
    assert trainer._heat_over(heat) is True


def test_the_recording_is_a_race_with_rivals_and_power_ups(tmp_path):
    trainer = Trainer(
        circle_track(),
        tiny_config(seconds=3.0),
        recording_dir=tmp_path / "recs",
    )
    run_to_the_end(trainer)
    recording = load_recording(tmp_path / "recs" / "gen_001.json")
    assert recording is not None
    frames = recording["frames"]
    assert frames
    first = frames[0]
    for key in (
        "cars",
        "fx",
        "zones",
        "puddles",
        "global",
        "inputs",
        "kills",
        "lives",
        "powerups",
    ):
        assert key in first
    assert len(first["cars"]) >= 2  # the champion is recorded against rivals
    assert len(first["inputs"]) == 7
    assert len(first["zones"]) > 0  # pickup cooldowns are recorded


def test_pickups_are_counted_from_events():
    from racing.ai.trainer import Heat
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
    from racing.ai.trainer import CarStats as Stats

    for goal in GOALS:
        trainer = Trainer(circle_track(), tiny_config(generations=1), goal=goal)
        test_car = make_race_car(trainer)
        base = trainer._fitness(test_car, Stats())
        paid = trainer._fitness(test_car, Stats(powerups=1))
        assert paid > base
