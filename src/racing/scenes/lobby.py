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
from racing.gameplay.race import RaceEntry
from racing.net.address import local_address
from racing.net.discovery import DiscoveryClient, HostBeacon, ServerInfo
from racing.net.match import host_race, read_start
from racing.net.protocol import MAX_CLIENTS
from racing.net.session import ClientSession, HostSession
from racing.scenes.base import draw_centered

if TYPE_CHECKING:
    from racing.app import Game

TEXT = (238, 238, 238)
MUTED = (150, 150, 160)
ACCENT = (252, 152, 56)
ERROR = (232, 96, 96)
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
            self._edit_address(event)
            return
        if event.key in (pygame.K_UP, pygame.K_w):
            self._selected = max(0, self._selected - 1)
        elif event.key in (pygame.K_DOWN, pygame.K_s):
            self._selected = min(max(0, len(self._servers) - 1), self._selected + 1)
        elif event.key == pygame.K_m:
            self._manual = True
            self._error = ""
        elif event.key in (pygame.K_RETURN, pygame.K_KP_ENTER):
            self._connect_selected()

    def update(self, dt: float) -> None:
        host = self._game.net_session
        if isinstance(host, HostSession):
            if self._beacon is not None:
                self._beacon.update(dt, len(host.players) + 1)
            host.poll_lobby()
            return
        client = self._client
        if client is None:
            self._refresh_servers()
            return
        client.poll()
        client.keepalive(dt)
        payload = client.take_start()
        if payload is not None:
            self._start_client_race(payload)
        elif client.rejected:
            self._error = client.rejected
            self._game.close_network()
        elif client.timed_out:
            self._error = "no answer from the host"
            self._game.close_network()

    def draw(self, surface: pygame.Surface) -> None:
        surface.fill(settings.BACKGROUND)
        heading = "HOST GAME" if self._mode == "host" else "FIND A GAME"
        draw_centered(surface, heading, self._title, 80, TEXT)
        if self._mode == "host":
            self._draw_host(surface)
        else:
            self._draw_client(surface)
        if self._error:
            draw_centered(surface, self._error, self._row, 560, ERROR)
        draw_centered(surface, "ESC back", self._small, surface.get_height() - 60, MUTED)

    @property
    def _client(self) -> ClientSession | None:
        session = self._game.net_session
        return session if isinstance(session, ClientSession) else None

    def _draw_host(self, surface: pygame.Surface) -> None:
        host = self._game.net_session
        if not isinstance(host, HostSession):
            return
        address = self._host_address or "your machine's IP"
        draw_centered(surface, f"SHARE THIS ADDRESS   {address}", self._body, 150, ACCENT)
        draw_centered(surface, f"UDP PORT {host.port}", self._small, 190, MUTED)
        draw_centered(
            surface, f"PLAYERS  {len(host.players) + 1}/{MAX_CLIENTS + 1}", self._body, 240, MUTED
        )
        self._draw_player_line(surface, "P1   HOST", 290, TEXT)
        for order, player in enumerate(host.players, start=2):
            where, port = player.address
            self._draw_player_line(
                surface, f"P{order}   {where}:{port}", 290 + (order - 1) * 40, TEXT
            )
        series = (
            "BEST OF 3"
            if self._game.series_best_of == 3
            else ("BEST OF 5" if self._game.series_best_of == 5 else "SINGLE RACE")
        )
        draw_centered(surface, f"SERIES   {series}", self._body, 470, TEXT)
        draw_centered(
            surface,
            "players on this network find this game automatically",
            self._small,
            510,
            MUTED,
        )
        draw_centered(
            surface,
            "LEFT/RIGHT change series      ENTER start the race",
            self._row,
            555,
            TEXT,
        )

    def _draw_client(self, surface: pygame.Surface) -> None:
        client = self._client
        if client is not None:
            if not client.connected:
                draw_centered(surface, "CONNECTING...", self._row, 300, ACCENT)
            else:
                draw_centered(surface, f"CONNECTED AS P{client.car_id + 1}", self._row, 280, ACCENT)
                draw_centered(surface, "waiting for the host to start", self._body, 340, MUTED)
            return
        if self._manual:
            draw_centered(surface, "HOST ADDRESS", self._body, 200, MUTED)
            typed = self._address or "127.0.0.1"
            colour = TEXT if self._address else MUTED
            draw_centered(surface, typed + "|", self._title, 250, colour)
            draw_centered(surface, "type the host IP, ENTER to connect", self._small, 330, MUTED)
            return
        if not self._servers:
            draw_centered(surface, "searching the local network...", self._body, 260, MUTED)
            draw_centered(surface, "M  type the host address manually", self._row, 330, MUTED)
            return
        for index, server in enumerate(self._servers[:6]):
            y = 210 + index * 48
            selected = index == self._selected
            if selected:
                box = pygame.Rect(260, y - 10, surface.get_width() - 520, 44)
                pygame.draw.rect(surface, (30, 30, 44), box, border_radius=8)
                pygame.draw.rect(surface, ACCENT, box, width=2, border_radius=8)
            colour = ACCENT if selected else TEXT
            name = self._row.render(server.name[:22], True, colour)
            surface.blit(name, (300, y))
            where = self._row.render(f"{server.address}:{server.port}", True, MUTED)
            surface.blit(where, (620, y))
            seats = self._row.render(server.seats, True, MUTED)
            surface.blit(seats, (surface.get_width() - 300, y))
        draw_centered(
            surface,
            "UP/DOWN select    ENTER join    M type an address",
            self._small,
            surface.get_height() - 110,
            MUTED,
        )

    def _draw_player_line(
        self, surface: pygame.Surface, text: str, y: int, colour: tuple[int, int, int]
    ) -> None:
        rendered = self._row.render(text, True, colour)
        surface.blit(rendered, rendered.get_rect(center=(surface.get_width() // 2, y)))

    def _refresh_servers(self) -> None:
        if self._discovery is None:
            return
        self._discovery.poll()
        self._servers = self._discovery.listing()
        self._selected = min(self._selected, max(0, len(self._servers) - 1))

    def _edit_address(self, event: pygame.event.Event) -> None:
        if event.key == pygame.K_BACKSPACE:
            self._address = self._address[:-1]
            return
        if event.key in (pygame.K_RETURN, pygame.K_KP_ENTER):
            self._connect("", settings.NETWORK_PORT)
            return
        name = event.unicode
        if name and len(self._address) < 39 and all(char.isdigit() or char == "." for char in name):
            self._address += name

    def _connect_selected(self) -> None:
        if not self._servers:
            return
        server = self._servers[self._selected]
        self._connect(server.address, server.port)

    def _connect(self, host: str, port: int) -> None:
        try:
            self._game.net_session = ClientSession(host or "127.0.0.1", port)
        except OSError as exc:
            self._error = f"could not connect: {exc}"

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
        from racing.scenes.race import RaceScene

        self._game.change_scene(RaceScene(self._game, race=race))

    def _start_client_race(self, payload: dict[str, object]) -> None:
        race = read_start(self._game, payload)
        if race is None:
            self._error = "the host announced a map that is not installed here"
            self._game.close_network()
            return
        self._close_discovery()
        from racing.scenes.race import RaceScene

        self._game.change_scene(RaceScene(self._game, race=race))

    def _host_entries(self, client_count: int) -> list[RaceEntry]:
        entries = [RaceEntry(label="P1", palette=PALETTES[0])]
        for order in range(client_count):
            entries.append(RaceEntry(label=f"P{order + 2}", palette=PALETTES[(order + 1) % 4]))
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
