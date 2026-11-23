"""Draws one race frame: baked map, ground effects, cars, air effects."""

from __future__ import annotations

import pygame

from racing.config import settings
from racing.entities.car import RESPAWNING
from racing.gameplay.race import Race
from racing.render.effects import Effects
from racing.render.powerups import PowerUpView
from racing.render.sprites import CarAtlas

DEBUG_TEXT = (240, 240, 240)


class Renderer:
    def __init__(self, race: Race, track_surface: pygame.Surface) -> None:
        self._map = track_surface
        self._atlas = CarAtlas.load(settings.car_atlas_path(), race.cars[0].tuning.sprite_scale)
        self._powerups = PowerUpView()
        self._debug_font = pygame.font.Font(None, 20)

    def tick(self, dt: float) -> None:
        self._powerups.tick(dt)

    def draw(
        self,
        target: pygame.Surface,
        race: Race,
        effects: Effects,
        debug: bool = False,
    ) -> None:
        view = race.camera.view
        target.blit(self._map, (0, 0), pygame.Rect(*view.as_rect()))
        self._powerups.draw_ground(target, view, race.powerups)
        effects.draw_ground(target, view)
        for car in race.cars:
            if car.state == RESPAWNING:
                continue
            sprite = self._atlas.frame(car.palette, car.body.heading)
            position = (round(car.position.x - view.x), round(car.position.y - view.y))
            self._powerups.draw_boost(target, view, position, car)
            target.blit(sprite, sprite.get_rect(center=position))
        effects.draw_air(target, view)
        self._powerups.draw_air(target, view, race.powerups)
        if debug:
            self._draw_debug(target, race)

    def _draw_debug(self, target: pygame.Surface, race: Race) -> None:
        view = race.camera.view
        for car in race.cars:
            center = (round(car.position.x - view.x), round(car.position.y - view.y))
            pygame.draw.circle(target, (255, 80, 80), center, round(car.tuning.radius), 1)
            label = self._debug_font.render(
                f"{car.label} {car.state} {car.body.speed:.0f}", True, DEBUG_TEXT
            )
            target.blit(label, (center[0] + 18, center[1] - 8))
        pygame.draw.rect(target, (120, 200, 255), pygame.Rect(0, 0, *view.as_rect()[2:]), 1)
