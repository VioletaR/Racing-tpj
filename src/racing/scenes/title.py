"""Title screen."""

from __future__ import annotations

from typing import TYPE_CHECKING

import pygame

from racing.controls.commands import MENU, Command, event_command
from racing.scenes.base import draw_centered, draw_dim

if TYPE_CHECKING:
    from racing.app import Game

TEXT = (238, 238, 238)
MUTED = (170, 170, 180)
ACCENT = (252, 152, 56)


class TitleScene:
    def __init__(self, game: Game) -> None:
        self._game = game
        self._title = pygame.font.Font(None, 132)
        self._subtitle = pygame.font.Font(None, 34)
        self._body = pygame.font.Font(None, 26)
        self._background = pygame.transform.smoothscale(
            game.track_surface, (game.screen.get_width(), game.screen.get_height())
        )

    def handle_event(self, event: pygame.event.Event) -> None:
        if event.type == pygame.KEYDOWN:
            if event.key == pygame.K_ESCAPE:
                self._game.audio.ui_back()
            else:
                self._game.audio.ui_select()
        command = event_command(event, MENU)
        if command is Command.CONFIRM:
            from racing.scenes.setup import SetupScene

            self._game.change_scene(SetupScene(self._game))
        elif command is Command.QUIT:
            self._game.quit()

    def update(self, dt: float) -> None:
        return

    def draw(self, surface: pygame.Surface) -> None:
        surface.blit(self._background, (0, 0))
        draw_dim(surface, 165)
        draw_centered(surface, "MEMORY LANE", self._title, 190, TEXT)
        draw_centered(surface, "a Micro Machines tribute", self._subtitle, 250, ACCENT)
        lines = [
            "up to 4 players on one keyboard",
            "WASD · ARROWS · IJKL · NUMPAD",
            "P pause      R restart      ESC back",
        ]
        for index, line in enumerate(lines):
            draw_centered(surface, line, self._body, 400 + index * 32, MUTED)
        draw_centered(surface, "PRESS ENTER TO SET UP A RACE", self._subtitle, 560, TEXT)
        draw_centered(
            surface, "stay on the table — fall behind and you lose a life", self._body, 640, MUTED
        )
