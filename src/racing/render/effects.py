"""Drift effects: skid marks on the surface and tyre smoke above it.

Presentation only: effects read car state, never write it. Both kinds are simple
particles with a lifetime, drawn through two reusable overlays (ground and air)
so alpha blending does not cost a surface allocation per particle.
"""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass

import pygame

from racing.config.tuning import EffectsTuning
from racing.core.vec2 import Vec2
from racing.entities.car import DRIVING, Car
from racing.world.camera import View

MAX_MARKS = 600
MAX_SMOKE = 140
MAX_BLASTS = 24
BLAST_LIFE = 0.55
BLAST_COLORS = ((255, 232, 140), (255, 170, 70), (226, 84, 46))

MARK_COLOR = (30, 21, 14)
SMOKE_COLOR = (214, 214, 214)


@dataclass(slots=True)
class SkidMark:
    position: Vec2
    heading: float
    life: float
    max_life: float


@dataclass(slots=True)
class Blast:
    position: Vec2
    life: float
    max_life: float


@dataclass(slots=True)
class SmokePuff:
    position: Vec2
    velocity: Vec2
    life: float
    max_life: float
    radius: float


def lateral_slip(car: Car) -> float:
    """Sideways speed in px/s: large values mean the car is sliding, not gripping."""
    forward = car.body.forward
    return abs(car.body.velocity.dot(forward.perpendicular()))


class Effects:
    def __init__(self, tuning: EffectsTuning | None = None) -> None:
        self.tuning = tuning or EffectsTuning()
        self._marks: list[SkidMark] = []
        self._smoke: list[SmokePuff] = []
        self._blasts: list[Blast] = []
        self._mark_cooldown: dict[int, float] = {}
        self._smoke_cooldown: dict[int, float] = {}
        self._ground: pygame.Surface | None = None
        self._air: pygame.Surface | None = None

    @property
    def mark_count(self) -> int:
        return len(self._marks)

    @property
    def smoke_count(self) -> int:
        return len(self._smoke)

    @property
    def blast_count(self) -> int:
        return len(self._blasts)

    def explode(self, position: Vec2) -> None:
        """A car blew up: one short-lived burst at ``position``."""
        self._blasts.append(Blast(position, BLAST_LIFE, BLAST_LIFE))
        del self._blasts[:-MAX_BLASTS]

    def update(self, dt: float, cars: Sequence[Car]) -> None:
        for mark in self._marks:
            mark.life -= dt
        self._marks = [mark for mark in self._marks if mark.life > 0.0]
        for puff in self._smoke:
            puff.life -= dt
            puff.position += puff.velocity * dt
        self._smoke = [puff for puff in self._smoke if puff.life > 0.0]
        for blast in self._blasts:
            blast.life -= dt
        self._blasts = [blast for blast in self._blasts if blast.life > 0.0]

        for car in cars:
            self._emit_for(car, dt)

    def draw_ground(self, target: pygame.Surface, view: View) -> None:
        if not self._marks:
            return
        overlay = self._overlay("ground", target.get_size())
        overlay.fill((0, 0, 0, 0))
        for mark in self._marks:
            if not view.contains(mark.position, margin=24.0):
                continue
            alpha = int(170 * min(1.0, mark.life / mark.max_life))
            forward = Vec2.from_angle(mark.heading)
            start = mark.position - forward * 4.0
            end = mark.position + forward * 4.0
            pygame.draw.line(
                overlay,
                (*MARK_COLOR, alpha),
                (start.x - view.x, start.y - view.y),
                (end.x - view.x, end.y - view.y),
                3,
            )
        target.blit(overlay, (0, 0))

    def draw_air(self, target: pygame.Surface, view: View) -> None:
        self._draw_blasts(target, view)
        if not self._smoke:
            return
        overlay = self._overlay("air", target.get_size())
        overlay.fill((0, 0, 0, 0))
        for puff in self._smoke:
            if not view.contains(puff.position, margin=40.0):
                continue
            fade = max(0.0, puff.life / puff.max_life)
            radius = puff.radius * (1.0 + 1.4 * (1.0 - fade))
            pygame.draw.circle(
                overlay,
                (*SMOKE_COLOR, int(110 * fade)),
                (int(puff.position.x - view.x), int(puff.position.y - view.y)),
                max(1, int(radius)),
            )
        target.blit(overlay, (0, 0))

    def _emit_for(self, car: Car, dt: float) -> None:
        if car.state != DRIVING:
            return
        tuning = self.tuning
        if car.body.speed < tuning.min_speed:
            return
        slip = lateral_slip(car)
        if slip >= tuning.drift_lateral and self._ready(
            self._mark_cooldown, car.car_id, tuning.mark_interval, dt
        ):
            self._emit_marks(car)
        if slip >= tuning.smoke_lateral and self._ready(
            self._smoke_cooldown, car.car_id, tuning.smoke_interval, dt
        ):
            self._emit_smoke(car)

    def _emit_marks(self, car: Car) -> None:
        tuning = self.tuning
        forward = car.body.forward
        side = forward.perpendicular()
        rear = car.position - forward * tuning.wheel_offset_back
        for direction in (-1.0, 1.0):
            position = rear + side * (tuning.wheel_offset_side * direction)
            self._marks.append(
                SkidMark(
                    position=position,
                    heading=car.body.heading,
                    life=tuning.mark_lifetime,
                    max_life=tuning.mark_lifetime,
                )
            )
        if len(self._marks) > MAX_MARKS:
            del self._marks[: len(self._marks) - MAX_MARKS]

    def _emit_smoke(self, car: Car) -> None:
        tuning = self.tuning
        forward = car.body.forward
        side = forward.perpendicular()
        jitter = self._jitter(car.car_id, len(self._smoke))
        self._smoke.append(
            SmokePuff(
                position=car.position - forward * tuning.wheel_offset_back,
                velocity=side * (55.0 * jitter) - forward * 30.0,
                life=tuning.smoke_lifetime,
                max_life=tuning.smoke_lifetime,
                radius=5.0,
            )
        )
        if len(self._smoke) > MAX_SMOKE:
            del self._smoke[: len(self._smoke) - MAX_SMOKE]

    @staticmethod
    def _ready(timers: dict[int, float], car_id: int, interval: float, dt: float) -> bool:
        remaining = timers.get(car_id, 0.0) - dt
        if remaining > 0.0:
            timers[car_id] = remaining
            return False
        timers[car_id] = interval
        return True

    def _overlay(self, layer: str, size: tuple[int, int]) -> pygame.Surface:
        surface = self._ground if layer == "ground" else self._air
        if surface is None or surface.get_size() != size:
            surface = pygame.Surface(size, pygame.SRCALPHA)
            if layer == "ground":
                self._ground = surface
            else:
                self._air = surface
        return surface

    @staticmethod
    def _jitter(first: int, second: int) -> float:
        value = (first * 374761393 + second * 668265263) & 0xFFFFFFFF
        value = ((value ^ (value >> 13)) * 1274126177) & 0xFFFFFFFF
        return ((value ^ (value >> 16)) & 0xFFFF) / 32767.5 - 1.0

    def _draw_blasts(self, target: pygame.Surface, view: View) -> None:
        for blast in self._blasts:
            if not view.contains(blast.position, margin=60.0):
                continue
            fade = max(0.0, blast.life / blast.max_life)
            centre = (round(blast.position.x - view.x), round(blast.position.y - view.y))
            for index, colour in enumerate(BLAST_COLORS):
                radius = round((14 + index * 12) * (1.6 - 0.6 * fade))
                pygame.draw.circle(target, colour, centre, max(2, radius), 0 if index == 0 else 3)
            ring = round(46 * (1.0 + (1.0 - fade)))
            pygame.draw.circle(target, (255, 214, 120), centre, ring, 2)
