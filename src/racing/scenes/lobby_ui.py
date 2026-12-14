"""Lobby drawing and client-side join flow: discovery, addresses and connection.

The host view shows the shareable address and joined players; the client view
lists discovered games or accepts a typed address. The join helpers keep that
client state out of the scene while the scene owns the session lifecycle.
"""

from __future__ import annotations

from typing import TYPE_CHECKING

import pygame

from racing.config import settings
from racing.net.client_session import ClientSession
from racing.net.host_session import HostSession
from racing.net.match import read_start
from racing.net.protocol import MAX_CLIENTS
from racing.scenes.base import draw_centered

if TYPE_CHECKING:
    from racing.scenes.lobby import LobbyScene

TEXT = (238, 238, 238)
MUTED = (150, 150, 160)
ACCENT = (252, 152, 56)
ERROR = (232, 96, 96)


def draw_lobby(surface: pygame.Surface, scene: LobbyScene) -> None:
    surface.fill(settings.BACKGROUND)
    heading = "HOST GAME" if scene._mode == "host" else "FIND A GAME"
    draw_centered(surface, heading, scene._title, 80, TEXT)
    if scene._mode == "host":
        draw_host(surface, scene)
    else:
        draw_client(surface, scene)
    if scene._error:
        draw_centered(surface, scene._error, scene._row, 560, ERROR)
    draw_centered(surface, "ESC back", scene._small, surface.get_height() - 60, MUTED)


def draw_host(surface: pygame.Surface, scene: LobbyScene) -> None:
    host = scene._game.net_session
    if not isinstance(host, HostSession):
        return
    address = scene._host_address or "your machine's IP"
    draw_centered(surface, f"SHARE THIS ADDRESS   {address}", scene._body, 150, ACCENT)
    draw_centered(surface, f"UDP PORT {host.port}", scene._small, 190, MUTED)
    draw_centered(
        surface,
        f"PLAYERS  {len(host.players) + 1}/{MAX_CLIENTS + 1}",
        scene._body,
        240,
        MUTED,
    )
    draw_player_line(surface, scene, "P1   HOST", 290, TEXT)
    for order, player in enumerate(host.players, start=2):
        where, port = player.address
        draw_player_line(surface, scene, f"P{order}   {where}:{port}", 290 + (order - 1) * 40, TEXT)
    series = (
        "BEST OF 3"
        if scene._game.series_best_of == 3
        else ("BEST OF 5" if scene._game.series_best_of == 5 else "SINGLE RACE")
    )
    bots = lobby_bots(scene)
    draw_centered(surface, f"SERIES   {series}{bots}", scene._body, 470, TEXT)
    draw_centered(
        surface,
        "players on this network find this game automatically",
        scene._small,
        510,
        MUTED,
    )
    draw_centered(
        surface,
        "LEFT/RIGHT change series      ENTER start the race",
        scene._row,
        555,
        TEXT,
    )


def lobby_bots(scene: LobbyScene) -> str:
    """How many trained bots the host will line up, for the lobby line."""
    game = scene._game
    if game.bots_network() is None or game.bots <= 0:
        return ""
    return f"      BOTS {game.bots}"


def draw_client(surface: pygame.Surface, scene: LobbyScene) -> None:
    client = scene._client
    if client is not None:
        if not client.connected:
            draw_centered(surface, "CONNECTING...", scene._row, 300, ACCENT)
        else:
            draw_centered(surface, f"CONNECTED AS P{client.car_id + 1}", scene._row, 280, ACCENT)
            draw_centered(surface, "waiting for the host to start", scene._body, 340, MUTED)
        return
    if scene._manual:
        draw_centered(surface, "HOST ADDRESS", scene._body, 200, MUTED)
        typed = scene._address or "127.0.0.1"
        colour = TEXT if scene._address else MUTED
        draw_centered(surface, typed + "|", scene._title, 250, colour)
        draw_centered(surface, "type the host IP, ENTER to connect", scene._small, 330, MUTED)
        return
    if not scene._servers:
        draw_centered(surface, "searching the local network...", scene._body, 260, MUTED)
        draw_centered(surface, "M  type the host address manually", scene._row, 330, MUTED)
        return
    for index, server in enumerate(scene._servers[:6]):
        y = 210 + index * 48
        selected = index == scene._selected
        if selected:
            box = pygame.Rect(260, y - 10, surface.get_width() - 520, 44)
            pygame.draw.rect(surface, (30, 30, 44), box, border_radius=8)
            pygame.draw.rect(surface, ACCENT, box, width=2, border_radius=8)
        colour = ACCENT if selected else TEXT
        name = scene._row.render(server.name[:22], True, colour)
        surface.blit(name, (300, y))
        where = scene._row.render(f"{server.address}:{server.port}", True, MUTED)
        surface.blit(where, (620, y))
        seats = scene._row.render(server.seats, True, MUTED)
        surface.blit(seats, (surface.get_width() - 300, y))
    draw_centered(
        surface,
        "UP/DOWN select    ENTER join    M type an address",
        scene._small,
        surface.get_height() - 110,
        MUTED,
    )


def draw_player_line(
    surface: pygame.Surface, scene: LobbyScene, text: str, y: int, colour: tuple[int, int, int]
) -> None:
    rendered = scene._row.render(text, True, colour)
    surface.blit(rendered, rendered.get_rect(center=(surface.get_width() // 2, y)))


def refresh_servers(scene: LobbyScene) -> None:
    if scene._discovery is None:
        return
    scene._discovery.poll()
    scene._servers = scene._discovery.listing()
    scene._selected = min(scene._selected, max(0, len(scene._servers) - 1))


def edit_address(scene: LobbyScene, event: pygame.event.Event) -> None:
    if event.key == pygame.K_BACKSPACE:
        scene._address = scene._address[:-1]
        return
    if event.key in (pygame.K_RETURN, pygame.K_KP_ENTER):
        connect(scene, "", settings.NETWORK_PORT)
        return
    name = event.unicode
    if name and len(scene._address) < 39 and all(char.isdigit() or char == "." for char in name):
        scene._address += name


def connect_selected(scene: LobbyScene) -> None:
    if not scene._servers:
        return
    server = scene._servers[scene._selected]
    connect(scene, server.address, server.port)


def connect(scene: LobbyScene, host: str, port: int) -> None:
    try:
        scene._game.net_session = ClientSession(host or "127.0.0.1", port)
    except OSError as exc:
        scene._error = f"could not connect: {exc}"


def start_client_race(scene: LobbyScene, payload: dict[str, object]) -> None:
    race = read_start(scene._game, payload)
    if race is None:
        scene._error = "the host announced a map that is not installed here"
        scene._game.close_network()
        return
    scene._close_discovery()
    from racing.scenes.race_scene import RaceScene

    scene._game.change_scene(RaceScene(scene._game, race=race))
