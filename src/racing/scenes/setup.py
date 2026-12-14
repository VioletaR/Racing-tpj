"""Race setup: track, series length, network mode, players and their keys."""

from __future__ import annotations

from typing import TYPE_CHECKING

import pygame

from racing.scenes.base import MENU_BACK_KEYS, MENU_MOVE_KEYS, MENU_SELECT_KEYS
from racing.scenes.setup_draw import draw_setup
from racing.scenes.setup_layout import (
    BOT_NET_ROW,
    BOTS_ROW,
    FIRST_PLAYER_ROW,
    MODE_ROW,
    NETWORK_ROW,
    SERIES_ROW,
    TRACK_ROW,
)

if TYPE_CHECKING:
    from racing.app import Game


class SetupScene:
    def __init__(self, game: Game) -> None:
        self._game = game
        self._selection = FIRST_PLAYER_ROW
        self._has_network = game.newest_network() is not None
        self._title = pygame.font.Font(None, 96)
        self._label = pygame.font.Font(None, 34)
        self._value = pygame.font.Font(None, 32)
        self._small = pygame.font.Font(None, 24)

    @property
    def _row_count(self) -> int:
        if self._networked:
            return FIRST_PLAYER_ROW + 1  # only the local player's row is drawn
        return FIRST_PLAYER_ROW + self._game.lineup.max_players

    @property
    def _joining(self) -> bool:
        return self._game.network_mode == "join"

    @property
    def _networked(self) -> bool:
        return self._game.network_mode != "off"

    def handle_event(self, event: pygame.event.Event) -> None:
        if event.type == pygame.KEYDOWN:
            audio = getattr(self._game, "audio", None)
            if audio is not None:
                if event.key in MENU_MOVE_KEYS:
                    audio.ui_move()
                elif event.key in MENU_SELECT_KEYS:
                    audio.ui_select()
                elif event.key in MENU_BACK_KEYS:
                    audio.ui_back()

        if event.type != pygame.KEYDOWN:
            return
        if event.key in (pygame.K_ESCAPE, pygame.K_q):
            from racing.scenes.title import TitleScene

            self._game.change_scene(TitleScene(self._game))
        elif event.key in (pygame.K_UP, pygame.K_w):
            self._selection = (self._selection - 1) % self._row_count
        elif event.key in (pygame.K_DOWN, pygame.K_s):
            self._selection = (self._selection + 1) % self._row_count
        elif event.key in (pygame.K_LEFT, pygame.K_a):
            self._adjust(-1)
        elif event.key in (pygame.K_RIGHT, pygame.K_d):
            self._adjust(1)
        elif event.key == pygame.K_SPACE:
            self._toggle_player()
        elif event.key == pygame.K_m:
            from racing.scenes.editor import EditorScene

            self._game.change_scene(EditorScene(self._game))
        elif event.key == pygame.K_c:
            self._open_controls()
        elif event.key == pygame.K_t:
            from racing.scenes.training_setup import TrainingSetupScene

            self._game.change_scene(TrainingSetupScene(self._game))
        elif event.key == pygame.K_g:
            self._random_map()
        elif event.key in (pygame.K_RETURN, pygame.K_KP_ENTER):
            self._start_race()

    def update(self, dt: float) -> None:
        return

    def draw(self, surface: pygame.Surface) -> None:
        draw_setup(surface, self)

    @property
    def _series_mode(self) -> bool:
        return self._game.series_best_of > 1

    @property
    def _local_slot(self) -> int:
        active = self._game.lineup.enabled_indices()
        return active[0] if active else 0

    def _adjust(self, step: int) -> None:
        if self._selection == NETWORK_ROW:
            self._game.cycle_network()
        elif self._selection == MODE_ROW:
            self._game.cycle_mode()
        elif self._selection == BOTS_ROW and self._has_network and not self._joining:
            self._game.cycle_bots(step)
        elif self._selection == BOT_NET_ROW and self._has_network:
            self._game.select_bot_network(step)
        elif self._selection == SERIES_ROW:
            self._game.cycle_series(step)
        elif self._selection == TRACK_ROW and not self._series_mode:
            self._game.cycle_track(step)

    def _random_map(self) -> None:
        from racing.world.generator import generate_track

        track = generate_track(name="Random Circuit")
        self._game.select_track(self._game.add_generated_track(track))

    def _open_controls(self) -> None:
        if self._networked:
            slot = self._local_slot
        elif self._selection >= FIRST_PLAYER_ROW:
            slot = self._selection - FIRST_PLAYER_ROW
        else:
            return
        from racing.scenes.controls import ControlsScene

        self._game.change_scene(ControlsScene(self._game, slot))

    def _toggle_player(self) -> None:
        if self._networked or self._selection < FIRST_PLAYER_ROW:
            return
        self._game.lineup.toggle(self._selection - FIRST_PLAYER_ROW)
        self._game.save_lineup()

    def _start_race(self) -> None:
        if self._networked:
            from racing.scenes.lobby import LobbyScene

            self._game.change_scene(LobbyScene(self._game, self._game.network_mode))
            return
        if self._game.lineup.enabled_count() == 0:
            return
        if self._game.series_best_of > 1:
            self._game.start_series(self._game.series_best_of)
        else:
            self._game.series = None
            if self._game.random_map:
                self._game.pick_random_map()
        from racing.scenes.race_scene import RaceScene

        self._game.change_scene(RaceScene(self._game))
