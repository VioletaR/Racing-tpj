"""Particle data, constants and drawing helpers for the drift effects.

Particles only carry state; the draw routines paint a caller-supplied overlay
(ground or air), so alpha blending does not cost a surface allocation per
particle. :mod:`racing.render.effects` owns the emission logic.
"""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass

import pygame

from racing.core.vec2 import Vec2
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


def draw_marks(target: pygame.Surface, marks: Sequence[SkidMark], view: View) -> None:
    for mark in marks:
        if not view.contains(mark.position, margin=24.0):
            continue
        alpha = int(170 * min(1.0, mark.life / mark.max_life))
        forward = Vec2.from_angle(mark.heading)
        start = mark.position - forward * 4.0
        end = mark.position + forward * 4.0
        pygame.draw.line(
            target,
            (*MARK_COLOR, alpha),
            (start.x - view.x, start.y - view.y),
            (end.x - view.x, end.y - view.y),
            3,
        )


def draw_smoke(target: pygame.Surface, puffs: Sequence[SmokePuff], view: View) -> None:
    for puff in puffs:
        if not view.contains(puff.position, margin=40.0):
            continue
        fade = max(0.0, puff.life / puff.max_life)
        radius = puff.radius * (1.0 + 1.4 * (1.0 - fade))
        pygame.draw.circle(
            target,
            (*SMOKE_COLOR, int(110 * fade)),
            (int(puff.position.x - view.x), int(puff.position.y - view.y)),
            max(1, int(radius)),
        )


def draw_blasts(target: pygame.Surface, blasts: Sequence[Blast], view: View) -> None:
    for blast in blasts:
        if not view.contains(blast.position, margin=60.0):
            continue
        fade = max(0.0, blast.life / blast.max_life)
        centre = (round(blast.position.x - view.x), round(blast.position.y - view.y))
        for index, colour in enumerate(BLAST_COLORS):
            radius = round((14 + index * 12) * (1.6 - 0.6 * fade))
            pygame.draw.circle(target, colour, centre, max(2, radius), 0 if index == 0 else 3)
        ring = round(46 * (1.0 + (1.0 - fade)))
        pygame.draw.circle(target, (255, 214, 120), centre, ring, 2)
