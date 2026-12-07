"""Per-player key bindings: one key per driving action."""

from __future__ import annotations

from typing import TYPE_CHECKING

import pygame

from racing.config import settings
from racing.controls.commands import DRIVING_COMMANDS, Command
from racing.scenes.base import (
    MENU_BACK_KEYS,
    MENU_MOVE_KEYS,
    MENU_SELECT_KEYS,
    draw_centered,
)

if TYPE_CHECKING:
    from racing.app import Game

TEXT = (238, 238, 238)
MUTED = (150, 150, 160)
ACCENT = (252, 152, 56)
ERROR = (232, 96, 96)

ROW_HEIGHT = 56
LABELS: dict[Command, str] = {
    Command.ACCELERATE: "ACCELERATE",
    Command.BRAKE: "BRAKE",
    Command.LEFT: "STEER LEFT",
    Command.RIGHT: "STEER RIGHT",
}


class ControlsScene:
    def __init__(self, game: Game, player_index: int) -> None:
        self._game = game
        self._index = player_index
        self._selection = 0
        self._listening = False
        self._message = ""
        self._title = pygame.font.Font(None, 70)
        self._heading = pygame.font.Font(None, 30)
        self._row = pygame.font.Font(None, 40)
        self._small = pygame.font.Font(None, 24)

    def handle_event(self, event: pygame.event.Event) -> None:
        if event.type != pygame.KEYDOWN:
            return
        audio = getattr(self._game, "audio", None)
        if audio is not None:
            if event.key in MENU_MOVE_KEYS:
                audio.ui_move()
            elif event.key in MENU_SELECT_KEYS:
                audio.ui_select()
            elif event.key in MENU_BACK_KEYS:
                audio.ui_back()

        if self._listening:
            self._capture(event.key)
            return
        if event.key == pygame.K_ESCAPE:
            from racing.scenes.setup import SetupScene

            self._game.change_scene(SetupScene(self._game))
        elif event.key in (pygame.K_UP, pygame.K_w):
            self._selection = (self._selection - 1) % len(DRIVING_COMMANDS)
        elif event.key in (pygame.K_DOWN, pygame.K_s):
            self._selection = (self._selection + 1) % len(DRIVING_COMMANDS)
        elif event.key in (pygame.K_RETURN, pygame.K_KP_ENTER):
            self._listening = True
            self._message = ""
        elif event.key == pygame.K_r:
            self._game.lineup.reset(self._index)
            self._game.save_lineup()
            self._message = "default keys restored"

    def update(self, dt: float) -> None:
        return

    def _capture(self, key: int) -> None:
        if key == pygame.K_ESCAPE:
            self._listening = False
            return
        command = DRIVING_COMMANDS[self._selection]
        error = self._game.lineup.assign(self._index, command, key)
        self._listening = False
        if error is not None:
            self._message = error
            return
        self._message = ""
        self._game.save_lineup()

    def draw(self, surface: pygame.Surface) -> None:
        surface.fill(settings.BACKGROUND)
        draw_centered(surface, f"CONTROLS - P{self._index + 1}", self._title, 80, TEXT)

        top = 200
        slot = self._game.lineup.slots[self._index]
        for row, command in enumerate(DRIVING_COMMANDS):
            y = top + row * ROW_HEIGHT
            selected = row == self._selection
            if selected:
                box = pygame.Rect(300, y - 14, 680, 48)
                pygame.draw.rect(surface, (30, 30, 44), box, border_radius=8)
                pygame.draw.rect(surface, ACCENT, box, width=2, border_radius=8)
            label = self._row.render(LABELS[command], True, ACCENT if selected else TEXT)
            surface.blit(label, (330, y - 6))
            code = slot.scheme.key(command)
            name = pygame.key.name(code).upper() if code is not None else "-"
            key = self._row.render(name, True, TEXT)
            surface.blit(key, key.get_rect(topright=(950, y - 6)))

        if self._listening:
            draw_centered(surface, "PRESS A KEY   (ESC cancels)", self._heading, 480, ACCENT)
        elif self._message:
            draw_centered(surface, self._message, self._heading, 480, ERROR)

        draw_centered(
            surface,
            "ENTER rebind      R default keys      ESC back",
            self._small,
            surface.get_height() - 70,
            MUTED,
        )
