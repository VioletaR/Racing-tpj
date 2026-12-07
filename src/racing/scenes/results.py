"""Final standings, and the series score when playing best of N.

In a network match the host decides what happens next — the next round of a
series, a rematch, or back to setup — while clients wait for the START message
that announces the next race.
"""

from __future__ import annotations

from typing import TYPE_CHECKING

import pygame

from racing.controls.commands import MENU, Command, event_command
from racing.net.client_session import ClientSession
from racing.net.host_session import HostSession
from racing.net.match import host_race, read_start
from racing.scenes.base import MENU_BACK_KEYS, MENU_MOVE_KEYS, MENU_SELECT_KEYS
from racing.scenes.results_draw import draw_results

if TYPE_CHECKING:
    from racing.app import Game
    from racing.gameplay.race import Race


class ResultsScene:
    def __init__(self, game: Game, race: Race) -> None:
        self._game = game
        self._race = race
        self._host = isinstance(game.net_session, HostSession)
        self._client = isinstance(game.net_session, ClientSession)
        self._title = pygame.font.Font(None, 84)
        self._row = pygame.font.Font(None, 38)
        self._body = pygame.font.Font(None, 30)
        self._small = pygame.font.Font(None, 24)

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

        command = event_command(event, MENU)
        if self._host:
            if command is Command.CONFIRM:
                self._host_continue()
            elif command is Command.RESTART:
                self._host_rematch()
            elif command is Command.QUIT:
                self._back_to_setup()
            return
        if self._client:
            if command is Command.QUIT:
                self._back_to_setup()
            return
        series = self._game.series
        if series is not None:
            if command is Command.CONFIRM:
                if series.decided:
                    self._back_to_setup()
                else:
                    self._next_round()
            elif command is Command.RESTART:
                self._game.start_series(series.best_of)
                self._open_race(self._build_local_race())
            elif command is Command.QUIT:
                self._back_to_setup()
            return
        if command is Command.RESTART and not self._race.networked:
            self._open_race(self._build_local_race())
        elif command is Command.QUIT:
            self._back_to_setup()

    def update(self, dt: float) -> None:
        if not self._client:
            return
        client = self._game.net_session
        assert isinstance(client, ClientSession)
        client.poll()
        client.keepalive(dt)
        payload = client.take_start()
        if payload is None:
            return
        race = read_start(self._game, payload)
        if race is not None:
            self._open_race(race)

    def draw(self, surface: pygame.Surface) -> None:
        draw_results(surface, self)

    def _host_continue(self) -> None:
        series = self._game.series
        if series is not None and series.decided:
            self._back_to_setup()
            return
        if series is not None:
            self._game.next_round()
        self._host_start_race()

    def _host_rematch(self) -> None:
        series = self._game.series
        if series is not None:
            self._game.start_series(series.best_of)
        self._host_start_race()

    def _host_start_race(self) -> None:
        entries = list(self._race.entries)
        race = host_race(self._game, self._game.track, entries, self._race.rules)
        self._open_race(race)

    def _next_round(self) -> None:
        self._game.next_round()
        self._open_race(self._build_local_race())

    def _build_local_race(self) -> Race:
        from racing.config.tuning import CarTuning
        from racing.core.events import EventBus
        from racing.gameplay.race import Race

        race = Race(
            self._game.track,
            self._race.rules,
            CarTuning(),
            EventBus(),
            self._game.screen.get_width(),
            self._game.screen.get_height(),
            list(self._race.entries),
        )
        race.hot_potato = self._game.hot_potato
        return race

    def _open_race(self, race: Race) -> None:
        from racing.scenes.race_scene import RaceScene

        self._game.change_scene(RaceScene(self._game, race=race))

    def _back_to_setup(self) -> None:
        self._game.close_network()
        from racing.scenes.setup import SetupScene

        self._game.change_scene(SetupScene(self._game))
