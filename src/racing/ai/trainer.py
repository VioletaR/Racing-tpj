"""The training loop: heats of cars, generations, champion replays.

Runs inside the game process. Each ``advance`` call simulates a bounded number
of fixed steps so a training screen stays responsive while the CPU works; no
pygame is touched here, so the loop is only as slow as the simulation itself.
"""

from __future__ import annotations

import math
import random
import time
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from racing.ai.driver import NeuralDriver
from racing.ai.evolution import EvolutionConfig, Genome, first_population, next_generation
from racing.ai.goals import NORMAL, Goal
from racing.ai.network import Network
from racing.ai.store import save_network, save_recording
from racing.ai.track_field import RoadField
from racing.config.tuning import CarTuning, RaceRules
from racing.core.events import CarCrashed, CarEliminated, EventBus, PowerUpCollected
from racing.core.vec2 import Vec2
from racing.gameplay.race import Race, RaceEntry
from racing.world.track import Spawn, Track

FRAME = 1.0 / 60.0
FINISH_BONUS = 1_000_000.0  # a finisher always outranks a non-finisher
RECORD_EVERY = 2  # samples per second at 30 Hz
RECORD_RIVALS = 5  # other cars the champion is recorded racing against
CLOSE_RANGE = 450.0  # px within which another car counts as "in the pack"
GUARD_FRAMES = 240  # a heat never runs longer than its time limit plus this
PALETTES = ("blue", "green", "orange", "white")  # the four sprite rows

# Scoring, as fractions of a lap so every map weighs the same. Distance is the
# base; the rest is what "racing well" means: lead the field, take rivals out,
# and stay off the wall.
KILL_BONUS_FRACTION = 0.15  # per rival life you take
FRONT_BONUS_PER_SECOND = 0.06  # of a lap, for every second spent leading
LIFE_PENALTY_FRACTION = 0.25  # per own life lost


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
    lives_lost: int = 0
    powerups: int = 0


@dataclass(slots=True)
class Trainer:
    track: Track
    config: EvolutionConfig
    tracks: list[Track] | None = None  # set to draw a different map each generation
    powerups: bool = True
    hot_potato: bool = False
    view: tuple[int, int] = (1280, 720)
    goal: Goal = NORMAL
    seed_genome: Genome | None = None
    network_dir: Path | None = None
    recording_dir: Path | None = None
    rules: RaceRules | None = None
    field_: RoadField | None = None
    rng: random.Random = field(init=False, repr=False)
    _map_rng: random.Random = field(init=False, repr=False)
    _fields: dict[str, RoadField] = field(init=False, default_factory=dict)
    population: list[Genome] = field(init=False, default_factory=list)
    generation: int = field(init=False, default=0)
    heat_index: int = field(init=False, default=0)
    heat_count: int = field(init=False, default=0)
    scored: list[tuple[float, Genome]] = field(init=False, default_factory=list)
    heat: Heat | None = field(init=False, default=None)
    summaries: list[GenerationSummary] = field(init=False, default_factory=list)
    saved_network_path: Path | None = field(init=False, default=None)
    saved_recording_path: Path | None = field(init=False, default=None)
    generation_kills: int = field(init=False, default=0)
    generation_losses: int = field(init=False, default=0)
    generation_powerups: int = field(init=False, default=0)
    done: bool = field(init=False, default=False)
    steps: int = field(init=False, default=0)

    def __post_init__(self) -> None:
        self.rng = random.Random(self.config.seed)
        self._map_rng = random.Random(self.config.seed)
        if self.field_ is None:
            self.field_ = RoadField(self.track)
        self._fields[self.track.name] = self.field_
        self.rules = self.rules or RaceRules(laps_to_win=3, lives=3, countdown=0.0)
        self.population = first_population(
            self.config.population, self.rng, self.seed_genome, self.config.layers
        )
        self.heat_count = math.ceil(self.config.population / self.config.heat_size)

    # ---- queries the training screen asks ---------------------------------
    @property
    def field(self) -> RoadField:
        assert self.field_ is not None
        return self.field_

    @property
    def heats_done(self) -> int:
        return self.heat_index

    @property
    def heats_total(self) -> int:
        return self.heat_count

    @property
    def best_so_far(self) -> float:
        return max((summary.best_score for summary in self.summaries), default=0.0)

    @property
    def current_race(self) -> Race | None:
        return self.heat.race if self.heat is not None else None

    @property
    def heat_fraction(self) -> float:
        if self.heat is None:
            return 0.0
        return min(1.0, self.heat.race.elapsed / self.config.seconds)

    @property
    def elapsed_seconds(self) -> float:
        return self.steps * FRAME

    def advance(self, steps: int) -> None:
        for _ in range(steps):
            if self.done:
                return
            if self.heat is None:
                self._start_heat()
                if self.heat is None:
                    return
            self._step()

    def run_to_end(self, budget_seconds: float = 2.0) -> None:
        """Finish training now, keeping the UI responsive."""
        deadline = time.monotonic() + budget_seconds
        while not self.done and time.monotonic() < deadline:
            self.advance(2000)

    # ---- the loop ---------------------------------------------------------
    def _step(self) -> None:
        heat = self.heat
        assert heat is not None
        intents = {car_id: driver.control() for car_id, driver in heat.drivers.items()}
        heat.race.update(FRAME, intents)
        self._read_events(heat)
        heat.frames += 1
        self.steps += 1
        if heat.frames % 6 == 0:
            self._track_closeness(heat)
        if self._heat_over(heat):
            self._finish_heat()

    def _track_closeness(self, heat: Heat) -> None:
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

    def _read_events(self, heat: Heat) -> None:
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

    def _heat_over(self, heat: Heat) -> bool:
        if heat.race.is_over or heat.race.elapsed >= self.config.seconds:
            return True  # someone finished the race: the heat is settled
        if heat.frames > int(self.config.seconds * 60) + GUARD_FRAMES:
            return True  # safety net: a heat can never spin forever
        return all(car.finished_at is not None or not car.is_present for car in heat.race.cars)

    def _choose_track(self) -> None:
        """Draw the generation's map: a new one each generation, never a repeat."""
        if self.tracks is None or len(self.tracks) < 1:
            return
        options = [track for track in self.tracks if track.name != self.track.name]
        if not options:
            options = list(self.tracks)
        track = self._map_rng.choice(options)
        if track.name not in self._fields:
            self._fields[track.name] = RoadField(track)
        self.track = track
        self.field_ = self._fields[track.name]

    def _start_heat(self) -> None:
        if self.heat_index == 0:
            self._choose_track()
        config = self.config
        start = self.heat_index * config.heat_size
        genomes = self.population[start : start + config.heat_size]
        if not genomes:
            self._finish_generation()
            return
        entries = [
            RaceEntry(label=f"N{index + 1}", palette=PALETTES[index % len(PALETTES)])
            for index in range(len(genomes))
        ]
        race = Race(
            self.track,
            self.rules,
            CarTuning(),
            EventBus(),
            self.view[0],
            self.view[1],
            entries,
            spawns=self._grid(len(entries)),
        )
        race.hot_potato = self.hot_potato
        if not self.powerups:
            race.powerups.zones.clear()
        race.update(FRAME)  # leave the countdown
        self.heat = Heat(
            race=race,
            drivers={
                car.car_id: NeuralDriver(
                    Network(genome, self.config.layers), car, self.track, self.field, race.powerups
                )
                for car, genome in zip(race.cars, genomes, strict=False)
            },
            genomes=list(genomes),
        )

    def _grid(self, count: int) -> list[Spawn]:
        """The track's spawns, then extra cars queued behind the start line."""
        spawns = list(self.track.spawns[:count])
        for extra in range(count - len(spawns)):
            distance = self.track.length - (extra + 1) * 48.0
            position, heading = self.track.point_at(distance)
            side = Vec2.from_angle(heading).perpendicular() * (24.0 if extra % 2 else -24.0)
            spawns.append(Spawn(position=position + side, heading=heading))
        return spawns

    def _finish_heat(self) -> None:
        heat = self.heat
        assert heat is not None
        for car, genome in zip(heat.race.cars, heat.genomes, strict=False):
            self.scored.append((self._fitness(car, heat.of(car.car_id)), genome))
        self.generation_kills += sum(stats.kills for stats in heat.stats.values())
        self.generation_losses += sum(stats.losses for stats in heat.stats.values())
        self.generation_powerups += sum(stats.powerups for stats in heat.stats.values())
        self.heat = None
        self.heat_index += 1
        if self.heat_index >= self.heat_count:
            self._finish_generation()

    def _fitness(self, car: Any, stats: CarStats) -> float:
        """Score a car by the run's goal: distance, leading, kills, survival."""
        goal = self.goal
        lap = self.track.length
        score = (
            car.progress * goal.distance
            + stats.front_seconds * goal.front * lap
            + stats.kills * goal.kill * lap
            - stats.losses * goal.life * lap
            + stats.close_seconds * goal.close * lap
            + stats.powerups * goal.powerup * lap
        )
        if goal.survive > 0.0:
            score += max(0, car.lives) * goal.survive * lap
        if goal.finish and car.finished_at is not None:
            score = FINISH_BONUS - car.finished_at  # fastest finisher first
        return score

    def _finish_generation(self) -> None:
        scored = sorted(self.scored, key=lambda item: item[0], reverse=True)
        best_score, best_genome = scored[0]
        recording, seconds = self._record(best_genome)
        mean_score = sum(score for score, _ in scored) / len(scored)
        self.summaries.append(
            GenerationSummary(
                number=self.generation + 1,
                best_score=best_score,
                mean_score=mean_score,
                goal=self.goal.name,
                layers=self.config.layers,
                best_genome=list(best_genome),
                recording=recording,
                track_name=self.track.name,
                seconds=seconds,
                kills=self.generation_kills,
                lives_lost=self.generation_losses,
                powerups=self.generation_powerups,
            )
        )
        self._save(best_genome, best_score, recording)
        self.generation += 1
        if self.generation >= self.config.generations:
            self.done = True
            return
        self.population = next_generation(self.scored, self.config, self.rng)
        self.scored = []
        self.heat_index = 0
        self.generation_kills = 0
        self.generation_losses = 0
        self.generation_powerups = 0

    def _record(self, genome: Genome) -> tuple[list[dict[str, Any]], float]:
        """Record the champion racing its rivals, so the preview shows a real race.

        Frames carry every car, the live power-ups and the champion's inputs, so
        the preview can draw rivals, puddles and the network without simulating.
        """
        rivals = [
            candidate
            for score, candidate in sorted(self.scored, key=lambda item: item[0], reverse=True)
            if candidate is not genome
        ][:RECORD_RIVALS]
        genomes = [genome, *rivals]
        entries = [
            RaceEntry(
                label="BEST" if index == 0 else f"R{index}",
                palette="blue" if index == 0 else "red",
            )
            for index in range(len(genomes))
        ]
        race = Race(
            self.track,
            self.rules,
            CarTuning(),
            EventBus(),
            self.view[0],
            self.view[1],
            entries,
            spawns=self._grid(len(entries)),
        )
        if not self.powerups:
            race.powerups.zones.clear()
        race.hot_potato = self.hot_potato
        race.update(FRAME)
        drivers = {
            car.car_id: NeuralDriver(
                Network(candidate, self.config.layers), car, self.track, self.field, race.powerups
            )
            for car, candidate in zip(race.cars, genomes, strict=False)
        }
        kills = lives = pickups = 0
        frames: list[dict[str, Any]] = []
        for step in range(int(self.config.seconds * 60)):
            if step % RECORD_EVERY == 0:
                frames.append(self._sample(race, drivers[0], kills, lives, pickups))
            intents = {car_id: driver.control() for car_id, driver in drivers.items()}
            race.update(FRAME, intents)
            kills, lives, pickups = self._record_events(race, kills, lives, pickups)
            if race.is_over or race.car(0).finished_at is not None:
                break
        return frames, race.elapsed

    def _record_events(
        self, race: Race, kills: int, lives: int, pickups: int
    ) -> tuple[int, int, int]:
        for event in race.bus.drain():
            if isinstance(event, PowerUpCollected):
                if event.car_id == 0:
                    pickups += 1
                continue
            if not isinstance(event, CarCrashed | CarEliminated):
                continue
            if event.car_id == 0:
                lives += 1
            if event.by_car_id == 0:
                kills += 1
        return kills, lives, pickups

    def _sample(
        self,
        race: Race,
        champion: NeuralDriver,
        kills: int,
        lives: int,
        pickups: int,
    ) -> dict[str, Any]:
        return {
            "cars": [
                [
                    round(car.position.x, 1),
                    round(car.position.y, 1),
                    round(car.body.heading, 3),
                ]
                for car in race.cars
            ],
            "fx": [
                [
                    round(car.boost_timer, 2),
                    round(car.slow_timer, 2),
                    round(car.shield_timer, 2),
                    round(car.ghost_timer, 2),
                ]
                for car in race.cars
            ],
            "zones": [round(zone.cooldown, 2) for zone in race.powerups.zones],
            "puddles": [
                [
                    round(puddle.position.x, 1),
                    round(puddle.position.y, 1),
                    round(puddle.remaining, 2),
                ]
                for puddle in race.powerups.puddles
            ],
            "global": round(race.powerups.global_timer, 2),
            "inputs": [round(value, 3) for value in champion.inputs()],
            "kills": kills,
            "lives": lives,
            "powerups": pickups,
            "progress": round(race.car(0).progress, 1),
        }

    def _save(self, genome: Genome, score: float, recording: list[dict[str, Any]]) -> None:
        meta = {
            "generation": self.summaries[-1].number,
            "score": round(score, 1),
            "track": self.track.name,
            "population": self.config.population,
            "heat_size": self.config.heat_size,
            "goal": self.goal.name,
        }
        if self.network_dir is not None:
            self.saved_network_path = self.network_dir / f"gen_{self.summaries[-1].number:03d}.json"
            save_network(self.saved_network_path, genome, meta, self.config.layers)
        if self.recording_dir is not None:
            self.saved_recording_path = (
                self.recording_dir / f"gen_{self.summaries[-1].number:03d}.json"
            )
            save_recording(
                self.saved_recording_path,
                {
                    "version": 2,
                    "track": self.track.name,
                    "fps": 60 / RECORD_EVERY,
                    "seconds": self.summaries[-1].seconds,
                    "meta": meta,
                    "frames": recording,
                },
            )
