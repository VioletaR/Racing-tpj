"""Race simulation rules: driving, laps, lives, elimination and respawns.

These methods are mixed into :class:`~racing.gameplay.race.Race`; they only use
the state that class owns (cars, track, camera, bus and phase machine).
"""

from __future__ import annotations

import math
from collections.abc import Mapping
from itertools import combinations

from racing.core.events import (
    CarCrashed,
    CarEliminated,
    CarRespawned,
    LapCompleted,
    RaceFinished,
    ShieldBlocked,
)
from racing.core.intent import Intent
from racing.entities.car import RESPAWNING, Car
from racing.gameplay.race_types import (
    FINISHED,
    RESPAWN_LAG,
    RESPAWN_SAFE_GAP,
    RESPAWN_SCREEN_MARGIN,
    Respawn,
)
from racing.physics.body import substep_count
from racing.physics.collision import resolve_bodies, resolve_solid_tiles
from racing.world.track import Spawn


class RaceSimulationMixin:
    """Lap, damage and respawn rules for :class:`~racing.gameplay.race.Race`."""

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
        if not self.rules.offscreen_life_loss:
            return  # training: the camera follows the leader, so the pack is always behind it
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
        if self.rules.life_loss:
            car.lives -= 1
        if car.lives > 0:
            # Training never takes the life, so a crash only costs the respawn.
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
