"""Race rules: laps, lives, elimination and finishing.

Positions come from the track's racing line, not from checkpoint bookkeeping:
a car's progress is its distance along the centreline (unwrapped across laps).
That is continuous, identical for every car, and works on maps that cross over
themselves, where "3 checkpoints behind" and "13 ahead" look the same.

The rules are split by responsibility: :mod:`race_simulation` owns the lap,
damage and respawn logic, :mod:`race_snapshot` owns the replicated wire format,
and :mod:`race_types` holds the shared constants and records. This module keeps
the public names together.
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence

from racing.config.tuning import CameraTuning, CarTuning, PowerUpTuning, RaceRules
from racing.core.events import EventBus
from racing.core.fsm import FiniteStateMachine
from racing.core.intent import Intent
from racing.core.vec2 import Vec2
from racing.entities.car import Car
from racing.gameplay.focus import choose_focus
from racing.gameplay.powerups import PowerUps
from racing.gameplay.race_simulation import RaceSimulationMixin
from racing.gameplay.race_snapshot import RaceSnapshotMixin
from racing.gameplay.race_types import (
    COUNTDOWN,
    FINISHED,
    PHASE_TRANSITIONS,
    PHASES,
    RACING,
    RESPAWN_LAG,
    RESPAWN_SAFE_GAP,
    RESPAWN_SCREEN_MARGIN,
    RaceEntry,
    Respawn,
)
from racing.world.camera import Camera
from racing.world.track import Spawn, Track

__all__ = [
    "COUNTDOWN",
    "FINISHED",
    "PHASES",
    "PHASE_TRANSITIONS",
    "RACING",
    "RESPAWN_LAG",
    "RESPAWN_SAFE_GAP",
    "RESPAWN_SCREEN_MARGIN",
    "Race",
    "RaceEntry",
    "Respawn",
]


class Race(RaceSimulationMixin, RaceSnapshotMixin):
    """Owns the cars, the clock, the camera and the rules."""

    def __init__(
        self,
        track: Track,
        rules: RaceRules,
        car_tuning: CarTuning,
        bus: EventBus,
        view_width: int,
        view_height: int,
        entries: Sequence[RaceEntry],
        camera_tuning: CameraTuning | None = None,
        spawns: Sequence[Spawn] | None = None,
    ) -> None:
        if not entries:
            raise ValueError("a race needs at least one player")
        grid = tuple(spawns) if spawns is not None else track.spawns
        if len(entries) > len(grid):
            raise ValueError("track does not have enough spawn points")
        self.track = track
        self.rules = rules
        self.bus = bus
        self.entries: tuple[RaceEntry, ...] = tuple(entries)
        self.cars: list[Car] = [
            Car.on_spawn(
                car_id=index,
                label=entry.label,
                palette=entry.palette,
                spawn=grid[index],
                tuning=car_tuning,
                lives=rules.lives,
            )
            for index, entry in enumerate(self.entries)
        ]
        for car in self.cars:
            distance = track.distance_at(car.position)
            car.last_distance = distance
            car.progress = track.unwrapped(distance)

        self._camera_tuning = camera_tuning or CameraTuning()
        self._focus_car_id: int | None = None
        self._update_focus()
        self.camera = Camera(view_width, view_height, self._camera_tuning)
        self.phase = FiniteStateMachine(COUNTDOWN, PHASE_TRANSITIONS)
        self.phase_time = 0.0
        self.elapsed = 0.0
        self.networked = False  # a replicated race cannot be restarted locally
        self.hot_potato = False  # mode: touching another car or a block explodes
        self.powerups = PowerUps(PowerUpTuning(), bus, track)
        self.camera.snap(self.camera_focus(), track.width_px, track.height_px)

    @property
    def phase_name(self) -> str:
        return self.phase.state

    @property
    def is_over(self) -> bool:
        return self.phase.state == FINISHED

    @property
    def countdown_remaining(self) -> float:
        if self.phase.state != COUNTDOWN:
            return 0.0
        return max(0.0, self.rules.countdown - self.phase_time)

    def update(self, dt: float, intents: Mapping[int, Intent] | None = None) -> None:
        commands = intents or {}
        self.phase_time += dt
        if self.phase.state == COUNTDOWN:
            if self.phase_time >= self.rules.countdown:
                self.phase.handle("go")
                self.phase_time = 0.0
        elif self.phase.state == RACING:
            self.elapsed += dt
            self.powerups.update(dt, self)
            self._simulate(dt, commands)
            self._update_laps()
            self._update_offscreen(dt)
            self._update_respawns(dt)
        self._update_focus()
        self.camera.update(self.camera_focus(), self.track.width_px, self.track.height_px, dt)

    def force_crash(self, car: Car, reason: str = "bomb", by: int | None = None) -> None:
        """Damage a car from outside the physics (a bomb), through the rules."""
        if car.is_driving:
            self._lose_life(car, reason, by)

    def ranking(self) -> list[int]:
        """Car ids, best first: finishers by time, then by progress along the line."""
        return [car.car_id for car in sorted(self.cars, key=self._rank_key)]

    def positions(self) -> dict[int, int]:
        return {car_id: place + 1 for place, car_id in enumerate(self.ranking())}

    def car(self, car_id: int) -> Car:
        return self.cars[car_id]

    @staticmethod
    def progress_of(car: Car) -> float:
        return car.progress

    def leader(self) -> Car | None:
        present = (car for car in self.cars if car.is_present)
        return max(present, key=self.progress_of, default=None)

    def camera_focus(self) -> Vec2 | None:
        """Position the camera follows (the focused car, if any)."""
        if self._focus_car_id is None:
            return None
        return self.car(self._focus_car_id).position

    def _update_focus(self) -> None:
        # A car waiting to respawn is invisible and parked where it crashed, so it
        # must not hold the camera; follow the cars that are actually racing.
        candidates = [car for car in self.cars if car.is_driving]
        if not candidates:
            candidates = [car for car in self.cars if car.is_present]
        self._focus_car_id = choose_focus(
            candidates,
            self._focus_car_id,
            self.progress_of,
            self._camera_tuning.switch_margin,
        )
