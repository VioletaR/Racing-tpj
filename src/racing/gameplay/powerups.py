"""Power-ups: pickups on the racing line and the effects they trigger.

The director is the single owner of power-up state — zones, live puddles, the
per-car boost/slow timers and the global rush. Every tick it writes
``Car.speed_factor``, which the physics reads; it never moves a car itself.
Only the host (or a local race) simulates it; clients receive its state in
snapshots.
"""

from __future__ import annotations

import random
from dataclasses import dataclass, field
from enum import StrEnum
from typing import Any

from racing.config.tuning import PowerUpTuning
from racing.core.events import CarBombed, EventBus, PowerUpCollected
from racing.core.vec2 import Vec2
from racing.world.track import Track

BOMB_REASON = "bomb"
MAX_PUDDLES = 12  # bounds the replicated state (and the snapshot size)


class PowerUpKind(StrEnum):
    SPEED = "speed"  # local speed-up
    GLOBAL = "global"  # everyone, really fast
    STICKY = "sticky"  # a puddle left behind for the others
    LIFE = "life"
    BOMB = "bomb"
    SHIELD = "shield"  # absorb the next crash
    GHOST = "ghost"  # pass through cars and blocks
    LIGHTNING = "lightning"  # everyone else is stuck for a moment


ZONE_CYCLE: tuple[PowerUpKind, ...] = (
    PowerUpKind.SPEED,
    PowerUpKind.STICKY,
    PowerUpKind.GLOBAL,
    PowerUpKind.LIFE,
    PowerUpKind.BOMB,
    PowerUpKind.SHIELD,
    PowerUpKind.GHOST,
    PowerUpKind.LIGHTNING,
)


@dataclass(slots=True)
class Zone:
    """One pickup spot on the racing line."""

    position: Vec2
    kind: PowerUpKind
    cooldown: float = 0.0


@dataclass(slots=True)
class Puddle:
    """Sticky patch left by a player, slowing whoever drives into it."""

    position: Vec2
    remaining: float
    owner: int
    grace: float


@dataclass(slots=True)
class PowerUps:
    tuning: PowerUpTuning
    bus: EventBus
    track: Track
    rng: random.Random = field(default_factory=random.Random)
    zones: list[Zone] = field(default_factory=list)
    puddles: list[Puddle] = field(default_factory=list)
    global_timer: float = 0.0

    def __post_init__(self) -> None:
        if not self.zones:
            self.zones = self._place_zones()

    def _place_zones(self) -> list[Zone]:
        count = self.tuning.zones
        zones: list[Zone] = []
        for index in range(count):
            distance = self.track.length * (index + 0.5) / count
            position, _ = self.track.point_at(distance)
            zones.append(Zone(position=position, kind=ZONE_CYCLE[index % len(ZONE_CYCLE)]))
        return zones

    def update(self, dt: float, race: Any) -> None:
        self.global_timer = max(0.0, self.global_timer - dt)
        for zone in self.zones:
            zone.cooldown = max(0.0, zone.cooldown - dt)
        self._tick_puddles(dt)
        for car in race.cars:
            car.boost_timer = max(0.0, car.boost_timer - dt)
            car.slow_timer = max(0.0, car.slow_timer - dt)
            car.shield_timer = max(0.0, car.shield_timer - dt)
            car.ghost_timer = max(0.0, car.ghost_timer - dt)
        self._collect(race)
        self._apply_puddles(race)
        self._apply_factors(race)

    def _collect(self, race: Any) -> None:
        for car in race.cars:
            if not car.is_driving:
                continue
            for zone in self.zones:
                if zone.cooldown > 0.0:
                    continue
                if (car.position - zone.position).length() > self.tuning.pickup_radius:
                    continue
                zone.cooldown = self.tuning.respawn
                self._apply(car, zone.kind, race)
                self.bus.publish(PowerUpCollected(car_id=car.car_id, kind=str(zone.kind)))
                break

    def _apply(self, car: Any, kind: PowerUpKind, race: Any) -> None:
        if kind is PowerUpKind.SPEED:
            car.boost_timer = self.tuning.boost_duration
        elif kind is PowerUpKind.GLOBAL:
            self.global_timer = self.tuning.global_duration
        elif kind is PowerUpKind.STICKY:
            behind = car.position - car.body.forward * 40.0
            self.puddles.append(
                Puddle(
                    position=behind,
                    remaining=self.tuning.puddle_lifetime,
                    owner=car.car_id,
                    grace=self.tuning.puddle_owner_grace,
                )
            )
            del self.puddles[:-MAX_PUDDLES]
        elif kind is PowerUpKind.LIFE:
            car.lives = min(self.tuning.life_cap, car.lives + 1)
        elif kind is PowerUpKind.BOMB:
            self._bomb(car, race)
        elif kind is PowerUpKind.SHIELD:
            car.shield_timer = self.tuning.shield_duration
        elif kind is PowerUpKind.GHOST:
            car.ghost_timer = self.tuning.ghost_duration
        elif kind is PowerUpKind.LIGHTNING:
            for other in race.cars:
                if other.car_id != car.car_id and other.is_driving:
                    other.slow_timer = max(other.slow_timer, self.tuning.lightning_duration)

    def _bomb(self, car: Any, race: Any) -> None:
        victims = [other for other in race.cars if other.car_id != car.car_id and other.is_driving]
        if not victims:
            return
        victim = self.rng.choice(victims)
        race.force_crash(victim, BOMB_REASON, by=car.car_id)
        self.bus.publish(CarBombed(car_id=victim.car_id, by_car_id=car.car_id))

    def _tick_puddles(self, dt: float) -> None:
        for puddle in self.puddles:
            puddle.remaining -= dt
            puddle.grace = max(0.0, puddle.grace - dt)
        self.puddles = [puddle for puddle in self.puddles if puddle.remaining > 0.0]

    def _apply_puddles(self, race: Any) -> None:
        for puddle in self.puddles:
            for car in race.cars:
                if not car.is_driving:
                    continue
                if car.car_id == puddle.owner and puddle.grace > 0.0:
                    continue
                if car.ghost_timer > 0.0:
                    continue  # intangible: drives straight through
                if (car.position - puddle.position).length() > self.tuning.puddle_radius:
                    continue
                car.slow_timer = max(car.slow_timer, self.tuning.puddle_slow_stick)

    def _apply_factors(self, race: Any) -> None:
        rush = self.tuning.global_factor if self.global_timer > 0.0 else 1.0
        for car in race.cars:
            factor = rush
            if car.boost_timer > 0.0:
                factor *= self.tuning.boost_factor
            if car.slow_timer > 0.0:
                factor *= self.tuning.puddle_slow
            car.speed_factor = factor

    def snapshot(self) -> dict[str, Any]:
        return {
            "zones": [
                [
                    round(zone.position.x, 1),
                    round(zone.position.y, 1),
                    str(zone.kind),
                    round(zone.cooldown, 2),
                ]
                for zone in self.zones
            ],
            "puddles": [
                [
                    round(puddle.position.x, 1),
                    round(puddle.position.y, 1),
                    round(puddle.remaining, 2),
                ]
                for puddle in self.puddles
            ],
            "global": round(self.global_timer, 2),
        }

    def apply_snapshot(self, data: dict[str, Any]) -> None:
        """Replica: adopt the host's zones/puddles without simulating anything."""
        zones = data.get("zones")
        if isinstance(zones, list):
            for zone, row in zip(self.zones, zones, strict=False):
                if not isinstance(row, list) or len(row) < 4:
                    continue
                if isinstance(row[2], str) and row[2] in PowerUpKind._value2member_map_:
                    zone.kind = PowerUpKind(row[2])
                if isinstance(row[3], int | float):
                    zone.cooldown = float(row[3])
        puddles = data.get("puddles")
        if isinstance(puddles, list):
            adopted: list[Puddle] = []
            for row in puddles:
                if not isinstance(row, list) or len(row) < 3:
                    continue
                x, y, remaining = row[0], row[1], row[2]
                if not all(isinstance(value, int | float) for value in (x, y, remaining)):
                    continue
                adopted.append(Puddle(Vec2(float(x), float(y)), float(remaining), -1, 0.0))
            self.puddles = adopted
        rush = data.get("global")
        if isinstance(rush, int | float):
            self.global_timer = max(0.0, float(rush))
