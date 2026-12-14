"""Network lobby: host a match, find one on the LAN, or type an address.

The host announces itself on the discovery port; clients list what they hear
and pick a game, with manual address entry kept as a fallback for networks that
block broadcast (some phone hotspots do). The session lives on the game object
so the race and results screens can keep using it for restarts and series.
"""

from __future__ import annotations

import socket
from typing import TYPE_CHECKING

import pygame

from racing.config import settings
from racing.config.tuning import RaceRules
from racing.gameplay.race_types import RaceEntry
from racing.net.address import local_address
from racing.net.client_session import ClientSession
from racing.net.discovery import DiscoveryClient, HostBeacon, ServerInfo
from racing.net.host_session import HostSession
from racing.net.match import host_race
from racing.net.protocol import MAX_CLIENTS
from racing.scenes.lobby_ui import (
    connect_selected,
    draw_lobby,
    edit_address,
    refresh_servers,
    start_client_race,
)
from racing.scenes.race_entries import BOT_PREFIX

if TYPE_CHECKING:
    from racing.app import Game

PALETTES = ("blue", "green", "orange", "white")


class LobbyScene:
    def __init__(self, game: Game, mode: str, port: int | None = None) -> None:
        self._game = game
        self._mode = mode
        self._title = pygame.font.Font(None, 84)
        self._row = pygame.font.Font(None, 36)
        self._body = pygame.font.Font(None, 30)
        self._small = pygame.font.Font(None, 24)
        self._error = ""
        self._address = ""  # empty means the loopback default
        self._manual = False
        self._selected = 0
        self._servers: list[ServerInfo] = []
        self._beacon: HostBeacon | None = None
        self._discovery: DiscoveryClient | None = None
        self._host_address = local_address()
        if mode == "host":
            chosen = port if port is not None else settings.NETWORK_PORT
            try:
                game.net_session = HostSession(chosen)
            except OSError:
                self._error = f"port {chosen} is busy — is another game hosting?"
            host = game.net_session
            if isinstance(host, HostSession):
                self._beacon = HostBeacon(
                    host.port, socket.gethostname() or "HOST", MAX_CLIENTS + 1
                )
        else:
            try:
                self._discovery = DiscoveryClient()
            except OSError:
                self._error = "automatic discovery is unavailable — press M to type the address"

    def handle_event(self, event: pygame.event.Event) -> None:
        if event.type != pygame.KEYDOWN:
            return
        if event.key == pygame.K_ESCAPE:
            self._game.audio.ui_back()
        else:
            self._game.audio.ui_select()
        if event.key == pygame.K_ESCAPE:
            if self._mode == "join" and self._manual and self._client is None:
                self._manual = False
                return
            self._leave()
            return
        if isinstance(self._game.net_session, HostSession):
            if event.key in (pygame.K_RETURN, pygame.K_KP_ENTER):
                self._start_host_race()
            elif event.key in (pygame.K_LEFT, pygame.K_a):
                self._game.cycle_series(-1)
            elif event.key in (pygame.K_RIGHT, pygame.K_d):
                self._game.cycle_series(1)
            return
        if self._client is not None:
            return  # connected: waiting for the host to start
        if self._manual:
            edit_address(self, event)
            return
        if event.key in (pygame.K_UP, pygame.K_w):
            self._selected = max(0, self._selected - 1)
        elif event.key in (pygame.K_DOWN, pygame.K_s):
            self._selected = min(max(0, len(self._servers) - 1), self._selected + 1)
        elif event.key == pygame.K_m:
            self._manual = True
            self._error = ""
        elif event.key in (pygame.K_RETURN, pygame.K_KP_ENTER):
            connect_selected(self)

    def update(self, dt: float) -> None:
        host = self._game.net_session
        if isinstance(host, HostSession):
            if self._beacon is not None:
                self._beacon.update(dt, len(host.players) + 1)
            host.poll_lobby()
            return
        client = self._client
        if client is None:
            refresh_servers(self)
            return
        client.poll()
        client.keepalive(dt)
        payload = client.take_start()
        if payload is not None:
            start_client_race(self, payload)
        elif client.rejected:
            self._error = client.rejected
            self._game.close_network()
        elif client.timed_out:
            self._error = "no answer from the host"
            self._game.close_network()

    def draw(self, surface: pygame.Surface) -> None:
        draw_lobby(surface, self)

    @property
    def _client(self) -> ClientSession | None:
        session = self._game.net_session
        return session if isinstance(session, ClientSession) else None

    def _start_host_race(self) -> None:
        host = self._game.net_session
        if not isinstance(host, HostSession):
            return
        if self._game.series_best_of > 1:
            self._game.start_series(self._game.series_best_of)
        else:
            self._game.series = None
            if self._game.random_map:
                self._game.pick_random_map()
        entries = self._host_entries(len(host.players))
        race = host_race(self._game, self._game.track, entries, RaceRules())
        self._close_beacon()
        from racing.scenes.race_scene import RaceScene

        self._game.change_scene(RaceScene(self._game, race=race))

    def _host_entries(self, client_count: int) -> list[RaceEntry]:
        entries = [RaceEntry(label="P1", palette=PALETTES[0])]
        for order in range(client_count):
            entries.append(RaceEntry(label=f"P{order + 2}", palette=PALETTES[(order + 1) % 4]))
        # The host owns the grid, so its trained bots fill whatever spawns are left.
        if self._game.bots_network() is None:
            return entries
        room = max(0, len(self._game.track.spawns) - len(entries))
        for index in range(min(self._game.bots, room)):
            entries.append(
                RaceEntry(
                    label=f"{BOT_PREFIX}{index + 1}",
                    palette=PALETTES[len(entries) % len(PALETTES)],
                )
            )
        return entries

    def _close_beacon(self) -> None:
        if self._beacon is not None:
            self._beacon.close()
            self._beacon = None

    def _close_discovery(self) -> None:
        if self._discovery is not None:
            self._discovery.close()
            self._discovery = None

    def _leave(self) -> None:
        self._game.close_network()
        self._close_beacon()
        self._close_discovery()
        from racing.scenes.setup import SetupScene

        self._game.change_scene(SetupScene(self._game))
