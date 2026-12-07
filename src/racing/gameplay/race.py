"""Race rules: laps, lives, elimination and finishing.

Positions come from the track's racing line, not from checkpoint bookkeeping:
a car's progress is its distance along the centreline (unwrapped across laps).
That is continuous, identical for every car, and works on maps that cross over
themselves, where "3 checkpoints behind" and "13 ahead" look the same.
"""

from __future__ import annotations

import math
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from itertools import combinations

from racing.config.tuning import CameraTuning, CarTuning, PowerUpTuning, RaceRules
from racing.core.events import (
    CarCrashed,
    CarEliminated,
    CarRespawned,
    EventBus,
    LapCompleted,
    RaceFinished,
    ShieldBlocked,
)
from racing.core.fsm import FiniteStateMachine
from racing.core.intent import Intent
from racing.core.vec2 import Vec2, wrap_angle
from racing.entities.car import RESPAWNING, Car
from racing.gameplay.focus import choose_focus
from racing.gameplay.powerups import PowerUps
from racing.physics.body import substep_count
from racing.physics.collision import resolve_bodies, resolve_solid_tiles
from racing.world.camera import Camera
from racing.world.track import Spawn, Track

COUNTDOWN = "countdown"
RACING = "racing"
FINISHED = "finished"

PHASES = frozenset({COUNTDOWN, RACING, FINISHED})

PHASE_TRANSITIONS: dict[tuple[str, str], str] = {
    (COUNTDOWN, "go"): RACING,
    (RACING, "finish"): FINISHED,
}

RESPAWN_SCREEN_MARGIN = 70.0  # px inside the view border a respawn must land
RESPAWN_SAFE_GAP = 260.0  # px behind the pack: closer than this, restart in place
RESPAWN_LAG = 260.0  # px behind the leader for a rescue rejoin


@dataclass(frozen=True, slots=True)
class Respawn:
    """A planned rejoin: where, and the racing-line progress that goes with it."""

    spawn: Spawn
    progress: float


@dataclass(frozen=True, slots=True)
class RaceEntry:
    """One human player taking part: display label plus sprite palette."""

    label: str
    palette: str


class Race:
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

    def snapshot(self) -> dict[str, object]:
        """Compact authoritative state for one SNAPSHOT datagram.

        Car rows are positional to keep packets small: every byte is per-car,
        per-snapshot, and snapshots go out 20 times a second.
        """
        return {
            "phase": self.phase.state,
            "phase_time": round(self.phase_time, 4),
            "elapsed": round(self.elapsed, 3),
            "powerups": self.powerups.snapshot(),
            "cars": [
                (
                    round(car.position.x, 1),
                    round(car.position.y, 1),
                    round(car.body.heading, 3),
                    round(car.body.velocity.x, 1),
                    round(car.body.velocity.y, 1),
                    car.laps,
                    car.lives,
                    round(car.progress, 1),
                    car.state,
                    car.finished_at,
                    round(car.boost_timer, 2),
                    round(car.slow_timer, 2),
                    round(car.shield_timer, 2),
                    round(car.ghost_timer, 2),
                )
                for car in self.cars
            ],
        }

    def apply_snapshot(
        self, snapshot: Mapping[str, object], dt: float, smoothing: float = 20.0
    ) -> None:
        """Client replica: adopt the host's state, easing the visible motion.

        The host is authoritative; this object never simulates on the client.
        Positions are blended towards the latest snapshot so 20 Hz updates look
        continuous at 60 fps.
        """
        phase = snapshot.get("phase")
        if isinstance(phase, str) and phase in PHASES:
            self.phase.change(phase)
        self.phase_time = _float(snapshot.get("phase_time"), self.phase_time)
        self.elapsed = _float(snapshot.get("elapsed"), self.elapsed)
        rows = snapshot.get("cars")
        if not isinstance(rows, list):
            return
        blend = 1.0 - math.exp(-smoothing * dt)
        for car, row in zip(self.cars, rows, strict=False):
            if not isinstance(row, tuple | list) or len(row) != 14:
                continue
            try:
                (
                    x,
                    y,
                    heading,
                    vx,
                    vy,
                    laps,
                    lives,
                    progress,
                    state,
                    finished_at,
                    boost,
                    slow,
                    shield,
                    ghost,
                ) = row
                target = Vec2(float(x), float(y))
                car.body.position = car.body.position + (target - car.body.position) * blend
                car.body.heading += wrap_angle(float(heading) - car.body.heading) * blend
                car.body.velocity = Vec2(float(vx), float(vy))
                car.laps = int(laps)
                car.lives = int(lives)
                car.progress = float(progress)
                car.last_distance = car.progress % self.track.length
                car.finished_at = None if finished_at is None else float(finished_at)
                car.boost_timer = float(boost)
                car.slow_timer = float(slow)
                car.shield_timer = float(shield)
                car.ghost_timer = float(ghost)
                car.speed_factor = 1.0
                if isinstance(state, str):
                    car.restore_state(state)
            except (TypeError, ValueError):
                continue
        powerups = snapshot.get("powerups")
        if isinstance(powerups, dict):
            self.powerups.apply_snapshot(powerups)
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

    def _rescue_anchor(self) -> Car | None:
        """The car the camera is following: never one that is waiting to respawn."""
        driving = [car for car in self.cars if car.is_driving]
        if not driving:
            return self.leader()
        return max(driving, key=self.progress_of)

    def _simulate(self, dt: float, intents: Mapping[int, Intent]) -> None:
        steps = max(
            (substep_count(car.body.velocity, dt) for car in self.cars if car.is_driving),
            default=1,
        )
        sub_dt = dt / steps
        for _ in range(steps):
            for car in self.cars:
                car.drive(intents.get(car.car_id, Intent.neutral()), sub_dt)
            self._resolve_contacts()
            for car in self.cars:
                if not car.is_driving:
                    continue
                contact = (
                    resolve_solid_tiles(self.track.tiles, car.body, car.tuning.radius)
                    if car.ghost_timer <= 0.0
                    else False
                )
                if not self.track.is_on_road(
                    car.position, car.tuning.edge_grace, car.last_distance
                ):
                    self._lose_life(car)
                elif contact and self.hot_potato:
                    self._explode(car)

    def _resolve_contacts(self) -> None:
        driving = [car for car in self.cars if car.is_driving]
        for first, second in combinations(driving, 2):
            if first.ghost_timer > 0.0 or second.ghost_timer > 0.0:
                continue  # a ghost touches nothing
            radius = (first.tuning.radius + second.tuning.radius) / 2.0
            if not resolve_bodies(first.body, second.body, radius):
                continue
            if self.hot_potato:
                self._explode(first, by=second.car_id)
                self._explode(second, by=first.car_id)

    def _explode(self, car: Car, by: int | None = None) -> None:
        """Hot-potato contact: the car blows up instead of just bouncing."""
        if car.is_driving:
            self._lose_life(car, "hot-potato", by)

    def _update_laps(self) -> None:
        """Advance progress along the line and count start-line crossings."""
        length = self.track.length
        half = length / 2
        for car in self.cars:
            if not car.is_driving:
                continue
            distance = self.track.distance_at(car.position, near=car.last_distance)
            delta = (distance - car.last_distance + half) % length - half
            car.last_distance = distance
            car.progress += delta
            laps = max(0, math.floor(car.progress / length))
            if laps <= car.laps:
                continue
            car.laps = laps
            self.bus.publish(LapCompleted(car.car_id, laps, self.elapsed))
            if laps >= self.rules.laps_to_win:
                car.finish(self.elapsed)
                self._end_race()
                return

    def _update_offscreen(self, dt: float) -> None:
        for car in self.cars:
            if not car.is_driving:
                car.offscreen_timer = 0.0
                continue
            if self.camera.contains(car.position):
                car.offscreen_timer = 0.0
                continue
            car.offscreen_timer += dt
            if car.offscreen_timer >= self.rules.offscreen_grace:
                car.offscreen_timer = 0.0
                self._lose_life(car, reason="off-screen")

    def _update_respawns(self, dt: float) -> None:
        for car in self.cars:
            if car.state != RESPAWNING:
                continue
            car.tick_respawn(dt)
            if not car.respawn_ready:
                continue
            plan = self._plan_respawn(car)
            car.progress = plan.progress
            car.last_distance = plan.progress % self.track.length
            car.laps = max(car.laps, max(0, math.floor(car.progress / self.track.length)))
            car.respawn_at(plan.spawn)
            self.bus.publish(CarRespawned(car.car_id))

    def _plan_respawn(self, car: Car) -> Respawn:
        """Where a crashed car reappears.

        First choice: where it left the line, when that is on screen and the pack is
        close by. That keeps the car on its own stretch of road and gains nothing.

        Otherwise it rejoins just behind the leader — the point the camera is
        looking at, a fixed distance back so it is on screen and stays there once
        it has accelerated.
        """
        length = self.track.length
        view = self.camera.view
        anchor = self._rescue_anchor()
        anchor_progress = anchor.progress if anchor is not None else car.progress

        if abs(anchor_progress - car.progress) <= RESPAWN_SAFE_GAP:
            position, heading = self.track.point_at(car.progress % length)
            if view.contains(position, margin=-RESPAWN_SCREEN_MARGIN):
                return Respawn(Spawn(position, heading), car.progress)

        for lag in (RESPAWN_LAG, RESPAWN_LAG * 0.6, RESPAWN_LAG * 0.3):
            progress = anchor_progress - lag
            position, heading = self.track.point_at(progress % length)
            if view.contains(position, margin=-RESPAWN_SCREEN_MARGIN):
                return Respawn(Spawn(position, heading), progress)

        progress = anchor_progress - RESPAWN_LAG
        position, heading = self.track.point_at(progress % length)
        return Respawn(Spawn(position, heading), progress)

    def _lose_life(self, car: Car, reason: str = "off-table", by: int | None = None) -> None:
        if car.shield_timer > 0.0:
            car.shield_timer = 0.0
            self.bus.publish(ShieldBlocked(car.car_id))
            return
        car.lives -= 1
        if car.lives > 0:
            car.begin_respawn(self.rules.respawn_delay)
            self.bus.publish(CarCrashed(car.car_id, reason, by))
            return
        car.eliminate()
        self.bus.publish(CarEliminated(car.car_id, by))
        if not any(other.is_present for other in self.cars):
            self._end_race()

    def _end_race(self) -> None:
        if self.phase.state == FINISHED:
            return
        if not self.phase.handle("finish"):
            return  # not racing yet (countdown): no result to publish
        self.bus.publish(RaceFinished(tuple(self.ranking()), self.elapsed))

    def _rank_key(self, car: Car) -> tuple[bool, bool, float, float]:
        return (
            not car.is_present,
            car.finished_at is None,
            car.finished_at or 0.0,
            -car.progress,
        )


def _float(value: object, fallback: float) -> float:
    if isinstance(value, int | float) and not isinstance(value, bool):
        return float(value)
    return fallback
