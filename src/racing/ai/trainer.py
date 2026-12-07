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

from racing.ai.evolution import EvolutionConfig, Genome, first_population, next_generation

# Re-exported so ``racing.ai.trainer`` keeps its original public names.
from racing.ai.fitness import (  # noqa: F401
    FINISH_BONUS,
    FRONT_BONUS_PER_SECOND,
    KILL_BONUS_FRACTION,
    LIFE_PENALTY_FRACTION,
    TrainingStats,
)
from racing.ai.goals import NORMAL, Goal
from racing.ai.heat import (  # noqa: F401
    CLOSE_RANGE,
    FRAME,
    GUARD_FRAMES,
    PALETTES,
    CarStats,
    GenerationSummary,
    Heat,
    choose_track,
    heat_over,
    read_events,
    start_heat,
    track_closeness,
)
from racing.ai.recording import (  # noqa: F401
    RECORD_EVERY,
    RECORD_RIVALS,
    record_champion,
    save_generation,
)
from racing.ai.track_field import RoadField
from racing.config.tuning import RaceRules
from racing.world.track import Track


@dataclass(slots=True)
class Trainer(TrainingStats):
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

    _track_closeness = staticmethod(track_closeness)
    _read_events = staticmethod(read_events)

    def _heat_over(self, heat: Heat) -> bool:
        return heat_over(heat, self.config.seconds)

    def _start_heat(self) -> None:
        if self.heat_index == 0 and self.tracks:
            self.track, self.field_ = choose_track(
                self.tracks, self.track, self._map_rng, self._fields
            )
        assert self.rules is not None
        self.heat = start_heat(
            self.track,
            self.rules,
            self.config,
            self.population,
            self.heat_index,
            self.view,
            self.field,
            self.powerups,
            self.hot_potato,
        )
        if self.heat is None:
            self._finish_generation()

    def _finish_generation(self) -> None:
        scored = sorted(self.scored, key=lambda item: item[0], reverse=True)
        best_score, best_genome = scored[0]
        assert self.rules is not None
        recording, seconds = record_champion(
            self.track,
            self.rules,
            self.config,
            self.field,
            self.view,
            self.powerups,
            self.hot_potato,
            self.scored,
            best_genome,
        )
        mean_score = sum(score for score, _ in scored) / len(scored)
        summary = GenerationSummary(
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
        self.summaries.append(summary)
        self.saved_network_path, self.saved_recording_path = save_generation(
            best_genome, best_score, summary, self.config, self.network_dir, self.recording_dir
        )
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
