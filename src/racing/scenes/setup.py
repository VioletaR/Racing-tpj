"""Race setup: track, series length, network mode, players and their keys."""

from __future__ import annotations

from typing import TYPE_CHECKING

import pygame

from racing.config import settings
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
OFF = (96, 96, 108)

TRACK_ROW = 0
SERIES_ROW = 1
MODE_ROW = 2
NETWORK_ROW = 3
BOTS_ROW = 4
BOT_NET_ROW = 5
FIRST_PLAYER_ROW = 6

SERIES_LABELS = {1: "SINGLE RACE", 3: "BEST OF 3", 5: "BEST OF 5"}
MODE_LABELS = {False: "NORMAL", True: "HOT POTATO"}
NETWORK_LABELS = {"off": "OFF", "host": "HOST", "join": "JOIN"}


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
            from racing.scenes.training import TrainingSetupScene

            self._game.change_scene(TrainingSetupScene(self._game))
        elif event.key == pygame.K_g:
            self._random_map()
        elif event.key in (pygame.K_RETURN, pygame.K_KP_ENTER):
            self._start_race()

    def update(self, dt: float) -> None:
        return

    def draw(self, surface: pygame.Surface) -> None:
        surface.fill(settings.BACKGROUND)
        draw_centered(surface, "RACE SETUP", self._title, 66, TEXT)

        self._draw_choice_row(
            surface,
            TRACK_ROW,
            "TRACK",
            self._track_row_value(),
            130,
            note=None
            if self._series_mode or self._game.random_map
            else f"{self._game.track_index + 1}/{len(self._game.tracks)}",
        )
        self._draw_choice_row(
            surface, SERIES_ROW, "SERIES", SERIES_LABELS[self._game.series_best_of], 172
        )
        self._draw_choice_row(surface, MODE_ROW, "MODE", MODE_LABELS[self._game.hot_potato], 214)
        self._draw_choice_row(
            surface, NETWORK_ROW, "NETWORK", NETWORK_LABELS[self._game.network_mode], 256
        )
        bots_value = str(self._game.bots) if self._has_network and not self._networked else "OFF"
        self._draw_choice_row(surface, BOTS_ROW, "BOTS", bots_value, 298)
        self._draw_choice_row(
            surface,
            BOT_NET_ROW,
            "BOT BRAIN",
            self._game.bot_network_label(),
            340,
        )
        if not self._has_network:
            hint = self._small.render("train a driver first (T)", True, MUTED)
            surface.blit(hint, (surface.get_width() - 300, 346))

        if self._networked:
            self._draw_player_row(surface, self._local_slot, 392)
            self._draw_network_note(surface)
        else:
            for index in range(self._game.lineup.max_players):
                self._draw_player_row(surface, index, 392 + index * 42)

        draw_centered(
            surface,
            "UP/DOWN select    LEFT/RIGHT change    SPACE add/remove    C keys",
            self._small,
            surface.get_height() - 78,
            MUTED,
        )
        draw_centered(
            surface,
            "G random map    M edit map    T train    ENTER start    ESC back",
            self._small,
            surface.get_height() - 52,
            MUTED,
        )

    @property
    def _series_mode(self) -> bool:
        return self._game.series_best_of > 1

    @property
    def _local_slot(self) -> int:
        active = self._game.lineup.enabled_indices()
        return active[0] if active else 0

    def _draw_choice_row(
        self,
        surface: pygame.Surface,
        row: int,
        title: str,
        value: str,
        y: int,
        note: str | None = None,
    ) -> None:
        selected = self._selection == row
        self._draw_highlight(surface, y, selected)
        colour = ACCENT if selected else MUTED
        label = self._label.render(title, True, colour)
        surface.blit(label, (300, y))
        rendered = self._value.render(value, True, TEXT)
        surface.blit(rendered, (520, y + 2))
        if note is not None:
            counter = self._small.render(note, True, MUTED)
            surface.blit(counter, (surface.get_width() - 320, y + 8))

    def _draw_network_note(self, surface: pygame.Surface) -> None:
        draw_centered(
            surface,
            "NETWORK RACE — you are P1, C changes your keys",
            self._value,
            442,
            TEXT,
        )
        draw_centered(
            surface,
            "the other machines join as P2-P4 with their own controls",
            self._small,
            474,
            MUTED,
        )
        draw_centered(
            surface,
            "client machines: SETUP / NETWORK / JOIN",
            self._small,
            502,
            MUTED,
        )

    def _draw_player_row(self, surface: pygame.Surface, index: int, y: int) -> None:
        lineup = self._game.lineup
        slot = lineup.slots[index]
        selected = self._selection == FIRST_PLAYER_ROW + index
        self._draw_highlight(surface, y, selected)
        colour = TEXT if slot.enabled else OFF
        label = self._label.render(f"P{index + 1}", True, ACCENT if slot.enabled else OFF)
        surface.blit(label, (300, y))
        scheme_text = slot.scheme.describe() if slot.enabled else ""
        scheme = self._value.render(scheme_text, True, colour)
        surface.blit(scheme, (520, y + 2))
        state = "ON" if slot.enabled else "OFF"
        badge = self._value.render(state, True, (110, 230, 130) if slot.enabled else OFF)
        surface.blit(badge, (surface.get_width() - 300, y + 2))
        if not slot.enabled:
            hint = self._small.render("space to add", True, MUTED)
            surface.blit(hint, (surface.get_width() - 230, y + 10))

    def _draw_highlight(self, surface: pygame.Surface, y: int, selected: bool) -> None:
        if not selected:
            return
        rect = pygame.Rect(260, y - 10, surface.get_width() - 520, 44)
        pygame.draw.rect(surface, (30, 30, 44), rect, border_radius=8)
        pygame.draw.rect(surface, ACCENT, rect, width=2, border_radius=8)

    def _adjust(self, step: int) -> None:
        if self._selection == NETWORK_ROW:
            self._game.cycle_network()
        elif self._selection == MODE_ROW:
            self._game.cycle_mode()
        elif self._selection == BOTS_ROW and self._has_network and not self._networked:
            self._game.cycle_bots(step)
        elif self._selection == BOT_NET_ROW and self._has_network:
            self._game.select_bot_network(step)
        elif self._selection == SERIES_ROW:
            self._game.cycle_series(step)
        elif self._selection == TRACK_ROW and not self._series_mode:
            self._game.cycle_track(step)

    def _track_row_value(self) -> str:
        if self._series_mode:
            return "RANDOM EACH ROUND"
        if self._game.random_map:
            return "RANDOM EACH RACE"
        return self._game.track.name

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
        from racing.scenes.race import RaceScene

        self._game.change_scene(RaceScene(self._game))
