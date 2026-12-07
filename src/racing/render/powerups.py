"""World-space visuals for pickups, sticky puddles and speed boosts.

Presentation only: this module reads the power-up state and never changes it.
The pickup ring pulses, a used zone fades out for its cooldown, puddles shrink
as they expire, and boosted cars get a glow under the sprite.
"""

from __future__ import annotations

import math

import pygame

from racing.config.tuning import PowerUpTuning
from racing.core.vec2 import Vec2
from racing.gameplay.powerup_types import PowerUpKind
from racing.gameplay.powerups import PowerUps
from racing.world.camera import View

ZONE_COLORS: dict[PowerUpKind, tuple[int, int, int]] = {
    PowerUpKind.SPEED: (86, 196, 255),
    PowerUpKind.GLOBAL: (255, 206, 64),
    PowerUpKind.STICKY: (120, 220, 90),
    PowerUpKind.LIFE: (255, 110, 160),
    PowerUpKind.BOMB: (240, 90, 80),
    PowerUpKind.SHIELD: (120, 210, 255),
    PowerUpKind.GHOST: (170, 175, 255),
    PowerUpKind.LIGHTNING: (255, 240, 130),
}
ZONE_LABELS: dict[PowerUpKind, str] = {
    PowerUpKind.SPEED: "S",
    PowerUpKind.GLOBAL: "G",
    PowerUpKind.STICKY: "P",
    PowerUpKind.LIFE: "+",
    PowerUpKind.BOMB: "B",
    PowerUpKind.SHIELD: "D",
    PowerUpKind.GHOST: "F",
    PowerUpKind.LIGHTNING: "Z",
}
PUDDLE_FILL = (54, 92, 46)
PUDDLE_RIM = (92, 150, 70)
BOOST_GLOW = (255, 196, 84)
SLOW_GLOW = (120, 190, 90)
SHIELD_GLOW = (120, 210, 255)
GHOST_GLOW = (170, 175, 255)


class PowerUpView:
    def __init__(self, tuning: PowerUpTuning | None = None) -> None:
        self._tuning = tuning or PowerUpTuning()
        self._font = pygame.font.Font(None, 34)
        self._small = pygame.font.Font(None, 26)
        self._clock = 0.0

    def tick(self, dt: float) -> None:
        self._clock += dt

    def draw_ground(self, target: pygame.Surface, view: View, powerups: PowerUps) -> None:
        for puddle in powerups.puddles:
            center = (round(puddle.position.x - view.x), round(puddle.position.y - view.y))
            radius = round(self._tuning.puddle_radius)
            pygame.draw.circle(target, PUDDLE_FILL, center, radius)
            pygame.draw.circle(target, PUDDLE_RIM, center, radius, 3)
            for index in range(3):
                blob = (center[0] + (index - 1) * 22, center[1] + (index % 2) * 14 - 6)
                pygame.draw.circle(target, PUDDLE_FILL, blob, 18)
        self._draw_zones(target, view, powerups)

    def draw_boost(
        self, target: pygame.Surface, view: View, center: tuple[int, int], car: object
    ) -> None:
        if car.ghost_timer > 0.0:
            pygame.draw.circle(target, GHOST_GLOW, center, 28, 2)
        if car.shield_timer > 0.0:
            pygame.draw.circle(target, SHIELD_GLOW, center, 31, 3)
        if car.boost_timer > 0.0:
            pygame.draw.circle(target, BOOST_GLOW, center, 25, 3)
        elif car.slow_timer > 0.0:
            pygame.draw.circle(target, SLOW_GLOW, center, 23, 3)

    def draw_air(self, target: pygame.Surface, view: View, powerups: PowerUps) -> None:
        if powerups.global_timer <= 0.0:
            return
        hint = f"SUPER SPEED  {powerups.global_timer:.1f}"
        label = self._small.render(hint, True, ZONE_COLORS[PowerUpKind.GLOBAL])
        target.blit(label, label.get_rect(midbottom=(target.get_width() // 2, 96)))

    def _draw_zones(self, target: pygame.Surface, view: View, powerups: PowerUps) -> None:
        pulse = 1.0 + 0.08 * math.sin(self._clock * 4.0)
        for zone in powerups.zones:
            ready = zone.cooldown <= 0.0
            color = ZONE_COLORS[zone.kind]
            center = (round(zone.position.x - view.x), round(zone.position.y - view.y))
            radius = 22 if ready else 14
            radius = round(radius * pulse) if ready else radius
            if ready:
                # the pickup area, faintly, so the trigger radius is honest
                reach = round(self._tuning.pickup_radius)
                pygame.draw.circle(target, (70, 72, 84), center, reach, 1)
                pygame.draw.circle(target, (18, 18, 26), center, radius + 4)
                pygame.draw.circle(target, color, center, radius)
                pygame.draw.circle(target, (250, 250, 250), center, radius, 2)
            else:
                faded = tuple(channel // 3 for channel in color)
                pygame.draw.circle(target, faded, center, radius, 2)
            ink = (20, 20, 26) if ready else faded
            label = self._font.render(ZONE_LABELS[zone.kind], True, ink)
            target.blit(label, label.get_rect(center=center))

    @staticmethod
    def screen_point(view: View, position: Vec2) -> tuple[int, int]:
        return (round(position.x - view.x), round(position.y - view.y))
