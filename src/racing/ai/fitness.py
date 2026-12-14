"""Scoring a heat, and reading how far a training run has got.

Distance, leading, kills, closeness, pickups and survival are fractions of a
lap, so a short oval and a long circuit judge the same driving the same way.
``TrainingStats`` gives the trainer its scoring, its per-heat statistics and
the read-only progress views the training screen asks for.
"""

from __future__ import annotations

from typing import Any

from racing.ai.goals import Goal
from racing.ai.heat import CarStats
from racing.ai.timing import FRAME, heat_seconds
from racing.ai.track_field import RoadField
from racing.gameplay.race import Race

FINISH_BONUS = 1_000_000.0  # a finisher always outranks a non-finisher
KILL_BONUS_FRACTION = 0.15  # per rival life you take
FRONT_BONUS_PER_SECOND = 0.06  # of a lap, for every second spent leading


def score_car(goal: Goal, lap: float, car: Any, stats: CarStats) -> float:
    """Score a car by the run's goal: distance, leading, kills, survival."""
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


class TrainingStats:
    """Scoring, heat statistics and progress views, mixed into the trainer."""

    __slots__ = ()

    def _fitness(self, car: Any, stats: CarStats) -> float:
        return score_car(self.goal, self.track.length, car, stats)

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
        limit = heat_seconds(self.heat.race.track, self.heat.race.rules, self.config.seconds)
        return min(1.0, self.heat.race.elapsed / limit)

    @property
    def elapsed_seconds(self) -> float:
        return self.steps * FRAME
