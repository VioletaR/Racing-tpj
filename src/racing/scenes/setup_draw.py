"""Drawing helpers and row layout for the race setup screen."""

from __future__ import annotations

from typing import TYPE_CHECKING

import pygame

from racing.config import settings
from racing.scenes.base import draw_centered
from racing.scenes.setup_layout import (
    ACCENT,
    BOT_NET_ROW,
    BOTS_ROW,
    FIRST_PLAYER_ROW,
    MODE_LABELS,
    MODE_ROW,
    MUTED,
    NETWORK_LABELS,
    NETWORK_ROW,
    OFF,
    SERIES_LABELS,
    SERIES_ROW,
    TEXT,
    TRACK_ROW,
)

if TYPE_CHECKING:
    from racing.scenes.setup import SetupScene

TRACK_Y = 130
SERIES_Y = 172
MODE_Y = 214
NETWORK_Y = 256
BOTS_Y = 298
BOT_NET_Y = 340
FIRST_PLAYER_Y = 392
PLAYER_ROW_HEIGHT = 42


def draw_setup(surface: pygame.Surface, scene: SetupScene) -> None:
    surface.fill(settings.BACKGROUND)
    draw_centered(surface, "RACE SETUP", scene._title, 66, TEXT)

    track_note = (
        None
        if scene._series_mode or scene._game.random_map
        else f"{scene._game.track_index + 1}/{len(scene._game.tracks)}"
    )
    draw_choice_row(surface, scene, TRACK_ROW, "TRACK", track_row_value(scene), TRACK_Y, track_note)
    draw_choice_row(
        surface, scene, SERIES_ROW, "SERIES", SERIES_LABELS[scene._game.series_best_of], SERIES_Y
    )
    draw_choice_row(surface, scene, MODE_ROW, "MODE", MODE_LABELS[scene._game.hot_potato], MODE_Y)
    draw_choice_row(
        surface, scene, NETWORK_ROW, "NETWORK", NETWORK_LABELS[scene._game.network_mode], NETWORK_Y
    )
    bots = str(scene._game.bots) if scene._has_network and not scene._networked else "OFF"
    draw_choice_row(surface, scene, BOTS_ROW, "BOTS", bots, BOTS_Y)
    draw_choice_row(
        surface, scene, BOT_NET_ROW, "BOT BRAIN", scene._game.bot_network_label(), BOT_NET_Y
    )
    if not scene._has_network:
        hint = scene._small.render("train a driver first (T)", True, MUTED)
        surface.blit(hint, (surface.get_width() - 300, BOT_NET_Y + 6))

    if scene._networked:
        draw_player_row(surface, scene, scene._local_slot, FIRST_PLAYER_Y)
        draw_network_note(surface, scene)
    else:
        for index in range(scene._game.lineup.max_players):
            draw_player_row(surface, scene, index, FIRST_PLAYER_Y + index * PLAYER_ROW_HEIGHT)

    draw_centered(
        surface,
        "UP/DOWN select    LEFT/RIGHT change    SPACE add/remove    C keys",
        scene._small,
        surface.get_height() - 78,
        MUTED,
    )
    draw_centered(
        surface,
        "G random map    M edit map    T train    ENTER start    ESC back",
        scene._small,
        surface.get_height() - 52,
        MUTED,
    )


def track_row_value(scene: SetupScene) -> str:
    if scene._series_mode:
        return "RANDOM EACH ROUND"
    if scene._game.random_map:
        return "RANDOM EACH RACE"
    return scene._game.track.name


def draw_choice_row(
    surface: pygame.Surface,
    scene: SetupScene,
    row: int,
    title: str,
    value: str,
    y: int,
    note: str | None = None,
) -> None:
    selected = scene._selection == row
    draw_highlight(surface, scene, y, selected)
    colour = ACCENT if selected else MUTED
    label = scene._label.render(title, True, colour)
    surface.blit(label, (300, y))
    rendered = scene._value.render(value, True, TEXT)
    surface.blit(rendered, (520, y + 2))
    if note is not None:
        counter = scene._small.render(note, True, MUTED)
        surface.blit(counter, (surface.get_width() - 320, y + 8))


def draw_network_note(surface: pygame.Surface, scene: SetupScene) -> None:
    draw_centered(
        surface,
        "NETWORK RACE — you are P1, C changes your keys",
        scene._value,
        442,
        TEXT,
    )
    draw_centered(
        surface,
        "the other machines join as P2-P4 with their own controls",
        scene._small,
        474,
        MUTED,
    )
    draw_centered(
        surface,
        "client machines: SETUP / NETWORK / JOIN",
        scene._small,
        502,
        MUTED,
    )


def draw_player_row(surface: pygame.Surface, scene: SetupScene, index: int, y: int) -> None:
    lineup = scene._game.lineup
    slot = lineup.slots[index]
    selected = scene._selection == FIRST_PLAYER_ROW + index
    draw_highlight(surface, scene, y, selected)
    colour = TEXT if slot.enabled else OFF
    label = scene._label.render(f"P{index + 1}", True, ACCENT if slot.enabled else OFF)
    surface.blit(label, (300, y))
    scheme_text = slot.scheme.describe() if slot.enabled else ""
    scheme = scene._value.render(scheme_text, True, colour)
    surface.blit(scheme, (520, y + 2))
    state = "ON" if slot.enabled else "OFF"
    badge = scene._value.render(state, True, (110, 230, 130) if slot.enabled else OFF)
    surface.blit(badge, (surface.get_width() - 300, y + 2))
    if not slot.enabled:
        hint = scene._small.render("space to add", True, MUTED)
        surface.blit(hint, (surface.get_width() - 230, y + 10))


def draw_highlight(surface: pygame.Surface, scene: SetupScene, y: int, selected: bool) -> None:
    if not selected:
        return
    rect = pygame.Rect(260, y - 10, surface.get_width() - 520, 44)
    pygame.draw.rect(surface, (30, 30, 44), rect, border_radius=8)
    pygame.draw.rect(surface, ACCENT, rect, width=2, border_radius=8)
