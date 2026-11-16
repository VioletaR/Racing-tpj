"""Final standings, and the series score when playing best of N."""

from __future__ import annotations

from typing import TYPE_CHECKING

import pygame

from racing.config import settings
from racing.controls.commands import MENU, Command, event_command
from racing.entities.car import Car
from racing.render.hud import PANEL_ACCENTS
from racing.scenes.base import draw_centered

if TYPE_CHECKING:
    from racing.app import Game
    from racing.gameplay.race import Race

TEXT = (238, 238, 238)
MUTED = (160, 160, 170)
ACCENT = (252, 152, 56)


class ResultsScene:
    def __init__(self, game: Game, race: Race) -> None:
        self._game = game
        self._race = race
        self._title = pygame.font.Font(None, 84)
        self._row = pygame.font.Font(None, 38)
        self._body = pygame.font.Font(None, 30)
        self._small = pygame.font.Font(None, 24)

    def handle_event(self, event: pygame.event.Event) -> None:
        command = event_command(event, MENU)
        series = self._game.series
        if series is not None:
            if command is Command.CONFIRM:
                if series.decided:
                    self._back_to_setup()
                else:
                    self._next_round()
            elif command is Command.RESTART:
                self._game.start_series(series.best_of)
                from racing.scenes.race import RaceScene

                self._game.change_scene(RaceScene(self._game))
            elif command is Command.QUIT:
                self._back_to_setup()
            return
        if command is Command.RESTART and not self._race.networked:
            from racing.scenes.race import RaceScene

            self._game.change_scene(RaceScene(self._game))
        elif command is Command.QUIT:
            self._back_to_setup()

    def update(self, dt: float) -> None:
        return

    def _back_to_setup(self) -> None:
        from racing.scenes.setup import SetupScene

        self._game.change_scene(SetupScene(self._game))

    def _next_round(self) -> None:
        self._game.next_round()
        from racing.scenes.race import RaceScene

        self._game.change_scene(RaceScene(self._game))

    def draw(self, surface: pygame.Surface) -> None:
        surface.fill(settings.BACKGROUND)
        series = self._game.series
        heading = "ROUND RESULT" if series is not None else "RESULTS"
        draw_centered(surface, heading, self._title, 80, TEXT)

        ranking = self._race.ranking()
        if ranking:
            winner = self._race.car(ranking[0])
            colour = PANEL_ACCENTS.get(winner.palette, TEXT)
            draw_centered(surface, f"{winner.label} WINS", self._row, 160, colour)

        top = 220
        for place, car_id in enumerate(ranking, start=1):
            car = self._race.car(car_id)
            colour = PANEL_ACCENTS.get(car.palette, TEXT)
            line = f"{place}.   {car.label}        {self._status(car)}"
            draw_centered(surface, line, self._row, top + (place - 1) * 46, colour)

        if series is None:
            hint = "ESC setup" if self._race.networked else "R restart      ESC setup"
            draw_centered(surface, hint, self._small, surface.get_height() - 70, MUTED)
            return

        labels = [entry.label for entry in self._race.entries]
        score = "      ".join(f"{label} {wins}" for label, wins in series.score(labels))
        draw_centered(surface, f"BEST OF {series.best_of}      {score}", self._body, 470, MUTED)

        champion = series.champion()
        if champion is not None:
            draw_centered(surface, f"{champion} WINS THE SERIES", self._row, 522, ACCENT)
            draw_centered(
                surface,
                "ENTER back to setup      R new series",
                self._small,
                surface.get_height() - 70,
                MUTED,
            )
        else:
            draw_centered(surface, "ENTER next round", self._body, 522, TEXT)
            draw_centered(
                surface,
                "random map      ESC setup",
                self._small,
                surface.get_height() - 70,
                MUTED,
            )

    @staticmethod
    def _status(car: Car) -> str:
        if not car.is_present:
            return "eliminated"
        if car.finished_at is not None:
            return f"{car.finished_at:.2f} s"
        return f"lap {car.laps + 1}"
