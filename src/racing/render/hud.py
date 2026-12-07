"""Heads-up display: standings with lives, clock, countdown and messages."""

from __future__ import annotations

import math

import pygame

from racing.config.tuning import RaceRules
from racing.entities.car import Car
from racing.gameplay.race import Race
from racing.gameplay.race_types import COUNTDOWN

TEXT = (238, 238, 238)
MUTED = (150, 150, 160)
DANGER = (228, 84, 84)
PANEL_ACCENTS: dict[str, tuple[int, int, int]] = {
    "blue": (60, 188, 252),
    "green": (76, 220, 72),
    "orange": (252, 152, 56),
    "white": (238, 238, 238),
}
ROW_HEIGHT = 30
PANEL_WIDTH = 300
PANEL_PADDING = 12


class Hud:
    def __init__(self) -> None:
        self._row = pygame.font.Font(None, 26)
        self._small = pygame.font.Font(None, 20)
        self._clock = pygame.font.Font(None, 34)
        self._countdown = pygame.font.Font(None, 150)

    def draw(
        self,
        target: pygame.Surface,
        race: Race,
        rules: RaceRules,
        messages: list[tuple[str, float]],
        note: str | None = None,
    ) -> None:
        self._draw_standings(target, race, rules)
        self._draw_clock(target, race, rules, note)
        if race.phase_name == COUNTDOWN:
            self._draw_countdown(target, race.countdown_remaining)
        self._draw_messages(target, messages)

    def _draw_standings(self, target: pygame.Surface, race: Race, rules: RaceRules) -> None:
        order = race.ranking()
        height = PANEL_PADDING + ROW_HEIGHT * len(order)
        panel = pygame.Surface((PANEL_WIDTH, height), pygame.SRCALPHA)
        panel.fill((10, 10, 16, 150))
        for place, car_id in enumerate(order, start=1):
            origin = (0, PANEL_PADDING // 2 + (place - 1) * ROW_HEIGHT)
            self._draw_row(panel, race.car(car_id), place, rules, origin)
        target.blit(panel, (16, 16))

    def _draw_row(
        self,
        panel: pygame.Surface,
        car: Car,
        place: int,
        rules: RaceRules,
        origin: tuple[int, int],
    ) -> None:
        accent = PANEL_ACCENTS.get(car.palette, TEXT)
        pygame.draw.rect(
            panel, accent, pygame.Rect(origin[0] + 54, origin[1] + 4, 5, ROW_HEIGHT - 10)
        )
        ordinal = self._row.render(_ordinal(place), True, MUTED)
        panel.blit(ordinal, (origin[0] + 14, origin[1] + 3))
        label = self._row.render(car.label, True, accent if car.is_present else MUTED)
        panel.blit(label, (origin[0] + 68, origin[1] + 3))

        if not car.is_present:
            status = self._row.render("OUT", True, DANGER)
            panel.blit(status, (origin[0] + 150, origin[1] + 3))
            return
        lap = self._small.render(
            f"L{min(car.laps + 1, rules.laps_to_win)}/{rules.laps_to_win}", True, TEXT
        )
        panel.blit(lap, (origin[0] + 150, origin[1] + 7))
        self._draw_effect_marker(panel, car, (origin[0] + 130, origin[1] + ROW_HEIGHT // 2))
        self._draw_lives(
            panel, car.lives, rules.lives, (origin[0] + 212, origin[1] + ROW_HEIGHT // 2)
        )

    @staticmethod
    def _draw_effect_marker(panel: pygame.Surface, car: Car, centre: tuple[int, int]) -> None:
        if car.boost_timer > 0.0:
            pygame.draw.polygon(
                panel,
                (255, 206, 64),
                [
                    (centre[0], centre[1] - 7),
                    (centre[0] + 6, centre[1] + 5),
                    (centre[0] - 6, centre[1] + 5),
                ],
            )
        elif car.slow_timer > 0.0:
            pygame.draw.circle(panel, (120, 210, 100), centre, 5)
        elif car.shield_timer > 0.0 or car.ghost_timer > 0.0:
            pygame.draw.polygon(
                panel,
                (120, 210, 255) if car.shield_timer > 0.0 else (170, 175, 255),
                [
                    (centre[0], centre[1] - 7),
                    (centre[0] + 5, centre[1]),
                    (centre[0], centre[1] + 7),
                    (centre[0] - 5, centre[1]),
                ],
            )

    @staticmethod
    def _draw_lives(
        panel: pygame.Surface, lives: int, maximum: int, origin: tuple[int, int]
    ) -> None:
        for index in range(maximum):
            color = DANGER if index < lives else (62, 62, 72)
            pygame.draw.circle(panel, color, (origin[0] + index * 16, origin[1]), 5)

    def _draw_clock(
        self,
        target: pygame.Surface,
        race: Race,
        rules: RaceRules,
        note: str | None = None,
    ) -> None:
        minutes = int(race.elapsed) // 60
        seconds = race.elapsed - minutes * 60
        label = f"{minutes}:{seconds:05.2f}"
        surface = self._clock.render(label, True, TEXT)
        target.blit(surface, surface.get_rect(midtop=(target.get_width() // 2, 18)))
        lap = self._small.render(f"FIRST TO {rules.laps_to_win} LAPS", True, MUTED)
        target.blit(lap, lap.get_rect(midtop=(target.get_width() // 2, 48)))
        if note:
            series = self._small.render(note, True, (252, 152, 56))
            target.blit(series, series.get_rect(midtop=(target.get_width() // 2, 66)))

    def _draw_countdown(self, target: pygame.Surface, remaining: float) -> None:
        number = max(1, math.ceil(remaining))
        surface = self._countdown.render(str(number), True, TEXT)
        target.blit(surface, surface.get_rect(center=(target.get_width() // 2, 300)))

    def _draw_messages(self, target: pygame.Surface, messages: list[tuple[str, float]]) -> None:
        y = target.get_height() - 130
        for text, ttl in messages[-3:]:
            alpha = 255 if ttl > 0.6 else int(255 * max(ttl, 0.0) / 0.6)
            surface = self._row.render(text, True, TEXT)
            surface.set_alpha(alpha)
            target.blit(surface, surface.get_rect(center=(target.get_width() // 2, y)))
            y += 26


_SUFFIXES = {1: "st", 2: "nd", 3: "rd"}


def _ordinal(place: int) -> str:
    if 10 <= place % 100 <= 20:
        return f"{place}th"
    return f"{place}{_SUFFIXES.get(place % 10, 'th')}"
