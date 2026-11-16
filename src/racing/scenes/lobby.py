"""Network lobby: host a match or join one before the race starts.

The host accepts joins and decides when to begin; a client types the host
address, waits for the START message and then builds the same track locally.
"""

from __future__ import annotations

import dataclasses
from typing import TYPE_CHECKING

import pygame

from racing.config import settings
from racing.config.tuning import CarTuning, RaceRules
from racing.core.events import EventBus
from racing.gameplay.race import Race, RaceEntry
from racing.net.address import local_address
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
        self._host_address = local_address()
        self._session: HostSession | ClientSession | None = None
        if mode == "host":
            chosen = port if port is not None else settings.NETWORK_PORT
            try:
                self._session = HostSession(chosen)
            except OSError:
                self._error = f"port {chosen} is busy — is another game hosting?"

    def handle_event(self, event: pygame.event.Event) -> None:
        if event.type != pygame.KEYDOWN:
            return
        if event.key == pygame.K_ESCAPE:
            self._leave()
            return
        if self._mode == "host":
            if event.key in (pygame.K_RETURN, pygame.K_KP_ENTER) and self._session is not None:
                self._start_host_race()
            return
        if self._session is None:
            self._edit_address(event)
            return

    def update(self, dt: float) -> None:
        if self._mode == "host":
            if self._session is not None:
                self._session.poll_lobby()
            return
        if self._session is None:
            return
        client = self._session
        client.poll()
        client.keepalive(dt)
        if client.rejected:
            self._error = client.rejected
            client.close()
            self._session = None
        elif client.timed_out:
            self._error = "no answer from the host"
            client.close()
            self._session = None
        elif client.started and client.start_payload is not None:
            self._start_client_race(client)

    def draw(self, surface: pygame.Surface) -> None:
        surface.fill(settings.BACKGROUND)
        heading = "HOST GAME" if self._mode == "host" else "JOIN GAME"
        draw_centered(surface, heading, self._title, 80, TEXT)
        if self._mode == "host":
            self._draw_host(surface)
        else:
            self._draw_client(surface)
        if self._error:
            draw_centered(surface, self._error, self._row, 560, ERROR)
        draw_centered(
            surface,
            "ESC back",
            self._small,
            surface.get_height() - 60,
            MUTED,
        )

    def _draw_host(self, surface: pygame.Surface) -> None:
        if self._session is None:
            return
        address = self._host_address or "your machine's IP"
        draw_centered(surface, f"SHARE THIS ADDRESS   {address}", self._body, 150, ACCENT)
        draw_centered(surface, f"UDP PORT {self._session.port}", self._small, 190, MUTED)
        joined = len(self._session.players)
        draw_centered(
            surface,
            f"PLAYERS  {joined + 1}/{MAX_CLIENTS + 1}",
            self._body,
            240,
            MUTED,
        )
        self._draw_player_line(surface, "P1   HOST", 290, TEXT)
        for order, player in enumerate(self._session.players, start=2):
            host, port = player.address
            self._draw_player_line(
                surface, f"P{order}   {host}:{port}", 290 + (order - 1) * 40, TEXT
            )
        draw_centered(
            surface,
            "waiting for players — clients type that address under SETUP / NETWORK / JOIN",
            self._small,
            480,
            MUTED,
        )
        draw_centered(surface, "ENTER start the race", self._row, 525, TEXT)

    def _draw_client(self, surface: pygame.Surface) -> None:
        if self._session is None:
            draw_centered(surface, "HOST ADDRESS", self._body, 220, MUTED)
            shown = self._address + "|"
            draw_centered(surface, shown, self._title, 270, TEXT)
            draw_centered(surface, "type the address, ENTER to connect", self._small, 350, MUTED)
            return
        client = self._session
        if not client.connected:
            draw_centered(surface, "CONNECTING...", self._row, 260, ACCENT)
        else:
            draw_centered(
                surface,
                f"CONNECTED AS P{client.car_id + 1}",
                self._row,
                250,
                ACCENT,
            )
            draw_centered(surface, "waiting for the host to start", self._body, 310, MUTED)

    def _draw_player_line(
        self, surface: pygame.Surface, text: str, y: int, colour: tuple[int, int, int]
    ) -> None:
        rendered = self._row.render(text, True, colour)
        surface.blit(rendered, rendered.get_rect(center=(surface.get_width() // 2, y)))

    def _edit_address(self, event: pygame.event.Event) -> None:
        if event.key == pygame.K_BACKSPACE:
            self._address = self._address[:-1]
            return
        if event.key in (pygame.K_RETURN, pygame.K_KP_ENTER):
            self._connect()
            return
        name = event.unicode
        if name and len(self._address) < 39 and all(char.isdigit() or char == "." for char in name):
            self._address += name

    def _connect(self) -> None:
        try:
            self._session = ClientSession(self._address or "127.0.0.1", settings.NETWORK_PORT)
        except OSError as exc:
            self._error = f"could not connect: {exc}"

    def _start_host_race(self) -> None:
        session = self._session
        if session is None:
            return
        entries = self._host_entries(len(session.players))
        race = self._build_race(self._game.track, entries, RaceRules())
        if race is None:
            return
        race.networked = True
        session.announce_start(race.track.name, entries, race.rules)
        from racing.scenes.race import RaceScene

        self._game.change_scene(RaceScene(self._game, race=race, session=session))

    def _start_client_race(self, client: ClientSession) -> None:
        payload = client.start_payload or {}
        track_name = payload.get("track")
        track = next((item for item in self._game.tracks if item.name == track_name), None)
        if track is None:
            self._error = f"the host is playing {track_name!r}, which is not installed here"
            client.close()
            self._session = None
            return
        self._game.select_track(self._game.tracks.index(track))
        entries = _read_entries(payload)
        if not entries:
            self._error = "the host sent a malformed start message"
            client.close()
            self._session = None
            return
        rules = _read_rules(payload)
        race = self._build_race(track, entries, rules)
        if race is None:
            return
        race.networked = True
        from racing.scenes.race import RaceScene

        self._game.change_scene(RaceScene(self._game, race=race, session=client))

    def _host_entries(self, client_count: int) -> list[RaceEntry]:
        entries = [RaceEntry(label="P1", palette=PALETTES[0])]
        for order in range(client_count):
            entries.append(RaceEntry(label=f"P{order + 2}", palette=PALETTES[(order + 1) % 4]))
        return entries

    def _build_race(self, track: object, entries: list[RaceEntry], rules: RaceRules) -> Race | None:
        try:
            return Race(
                track,  # type: ignore[arg-type]
                rules,
                CarTuning(),
                EventBus(),
                self._game.screen.get_width(),
                self._game.screen.get_height(),
                entries,
            )
        except ValueError as exc:
            self._error = str(exc)
            return None

    def _leave(self) -> None:
        if self._session is not None:
            self._session.close()
            self._session = None
        from racing.scenes.setup import SetupScene

        self._game.change_scene(SetupScene(self._game))


def _read_entries(payload: dict[str, object]) -> list[RaceEntry]:
    raw = payload.get("entries")
    if not isinstance(raw, list) or not raw:
        return []
    entries: list[RaceEntry] = []
    for item in raw:
        if not isinstance(item, dict):
            return []
        label = item.get("label")
        palette = item.get("palette")
        if not isinstance(label, str) or not isinstance(palette, str):
            return []
        entries.append(RaceEntry(label=label[:8], palette=palette[:12]))
    return entries


def _read_rules(payload: dict[str, object]) -> RaceRules:
    raw = payload.get("rules")
    allowed = {field.name for field in dataclasses.fields(RaceRules)}
    values: dict[str, object] = {}
    if isinstance(raw, dict):
        for key, value in raw.items():
            if key in allowed and isinstance(value, int | float) and not isinstance(value, bool):
                values[key] = value
    return RaceRules(**values)  # type: ignore[arg-type]
