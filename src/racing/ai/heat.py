"""One heat of training: its cars, statistics and race-level bookkeeping.

The trainer advances these heats; keeping the race-level work here means the
scoring, recording and orchestration modules depend on data rather than on the
whole training loop.
"""

from __future__ import annotations

import random
from dataclasses import dataclass, field
from typing import Any

from racing.ai.driver import NeuralDriver
from racing.ai.evolution import EvolutionConfig, Genome
from racing.ai.network import Network
from racing.ai.timing import FRAME, GUARD_FRAMES, heat_seconds
from racing.ai.track_field import RoadField
from racing.config.tuning import CarTuning, RaceRules
from racing.core.events import CarCrashed, CarEliminated, EventBus, PowerUpCollected
from racing.core.vec2 import Vec2
from racing.gameplay.race import Race
from racing.gameplay.race_types import RaceEntry
from racing.world.track import Spawn, Track

CLOSE_RANGE = 450.0  # px within which another car counts as "in the pack"
PALETTES = ("blue", "green", "orange", "white")  # the four sprite rows


@dataclass(slots=True)
class CarStats:
    """What a car did in its heat beyond the distance it covered."""

    losses: int = 0
    kills: int = 0
    front_seconds: float = 0.0
    close_seconds: float = 0.0
    powerups: int = 0


@dataclass(slots=True)
class Heat:
    race: Race
    drivers: dict[int, NeuralDriver]
    genomes: list[Genome]
    frames: int = 0
    stats: dict[int, CarStats] = field(default_factory=dict)

    def of(self, car_id: int) -> CarStats:
        return self.stats.setdefault(car_id, CarStats())


@dataclass(slots=True)
class GenerationSummary:
    number: int
    best_score: float
    mean_score: float
    best_genome: Genome
    recording: list[dict[str, Any]]
    track_name: str
    seconds: float
    goal: str = "normal"
    layers: tuple[int, ...] = ()
    kills: int = 0
    crashes: int = 0  # a crash costs a respawn, and a life in a normal race
    powerups: int = 0


def track_closeness(heat: Heat) -> None:
    """Who is leading, and who has a rival at arm's length this instant."""
    race = heat.race
    leader = race.leader()
    if leader is not None:
        heat.of(leader.car_id).front_seconds += 6 * FRAME
    driving = [car for car in race.cars if car.is_driving]
    for car in driving:
        nearest = min(
            (
                (car.position - other.position).length()
                for other in driving
                if other.car_id != car.car_id
            ),
            default=CLOSE_RANGE * 10.0,
        )
        if nearest <= CLOSE_RANGE:
            heat.of(car.car_id).close_seconds += 6 * FRAME


def read_events(heat: Heat) -> None:
    """Crashes tell us who lost a life and, when caused, who took it."""
    for event in heat.race.bus.drain():
        if isinstance(event, PowerUpCollected):
            heat.of(event.car_id).powerups += 1
            continue
        if not isinstance(event, CarCrashed | CarEliminated):
            continue
        heat.of(event.car_id).losses += 1
        if event.by_car_id is not None and event.by_car_id != event.car_id:
            heat.of(event.by_car_id).kills += 1


def grid_spawns(track: Track, count: int) -> list[Spawn]:
    """The track's spawns, then extra cars queued behind the start line."""
    spawns = list(track.spawns[:count])
    for extra in range(count - len(spawns)):
        distance = track.length - (extra + 1) * 48.0
        position, heading = track.point_at(distance)
        side = Vec2.from_angle(heading).perpendicular() * (24.0 if extra % 2 else -24.0)
        spawns.append(Spawn(position=position + side, heading=heading))
    return spawns


def start_heat(
    track: Track,
    rules: RaceRules,
    config: EvolutionConfig,
    population: list[Genome],
    heat_index: int,
    view: tuple[int, int],
    road_field: RoadField,
    powerups: bool,
    hot_potato: bool,
) -> Heat | None:
    """Build the next heat, or return None when the population is exhausted."""
    start = heat_index * config.heat_size
    genomes = population[start : start + config.heat_size]
    if not genomes:
        return None
    entries = [
        RaceEntry(label=f"N{index + 1}", palette=PALETTES[index % len(PALETTES)])
        for index in range(len(genomes))
    ]
    race = Race(
        track,
        rules,
        CarTuning(),
        EventBus(),
        view[0],
        view[1],
        entries,
        spawns=grid_spawns(track, len(entries)),
    )
    race.hot_potato = hot_potato
    # Bombs pick their victim at random, so the power-up director gets a seeded RNG:
    # a run with a fixed seed then reproduces its heats exactly.
    race.powerups.rng = random.Random(config.seed)
    if not powerups:
        race.powerups.zones.clear()
    race.update(FRAME)  # leave the countdown
    return Heat(
        race=race,
        drivers={
            car.car_id: NeuralDriver(
                Network(genome, config.layers), car, track, road_field, race.powerups
            )
            for car, genome in zip(race.cars, genomes, strict=False)
        },
        genomes=list(genomes),
    )


def choose_track(
    tracks: list[Track] | None,
    current: Track,
    rng: random.Random,
    fields: dict[str, RoadField],
) -> tuple[Track, RoadField]:
    """Draw the generation's map: a new one each generation, never a repeat."""
    if tracks is None or len(tracks) < 1:
        return current, fields[current.name]
    options = [track for track in tracks if track.name != current.name]
    if not options:
        options = list(tracks)
    track = rng.choice(options)
    if track.name not in fields:
        fields[track.name] = RoadField(track)
    return track, fields[track.name]


def heat_over(heat: Heat, seconds: float) -> bool:
    limit = heat_seconds(heat.race.track, heat.race.rules, seconds)
    if heat.race.is_over or heat.race.elapsed >= limit:
        return True  # someone finished the race: the heat is settled
    if heat.frames > int(limit * 60) + GUARD_FRAMES:
        return True  # safety net: a heat can never spin forever
    return all(car.finished_at is not None or not car.is_present for car in heat.race.cars)
