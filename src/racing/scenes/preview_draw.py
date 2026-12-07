"""Replay drawing, stats overlay and network panel for the champion preview."""

from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING, Any

import pygame

from racing.ai.preview import observe
from racing.config import settings
from racing.core.vec2 import Vec2
from racing.gameplay.powerup_types import Puddle
from racing.scenes.base import draw_centered

if TYPE_CHECKING:
    from racing.scenes.preview import ChampionPreviewScene

TEXT = (238, 238, 238)
MUTED = (150, 150, 165)
ACCENT = (252, 152, 56)


@dataclass(slots=True)
class _Fx:
    boost_timer: float = 0.0
    slow_timer: float = 0.0
    shield_timer: float = 0.0
    ghost_timer: float = 0.0


def draw_preview(surface: pygame.Surface, scene: ChampionPreviewScene) -> None:
    surface.fill(settings.BACKGROUND)
    frame = scene._frame()
    if scene._surface is None or scene._track is None or frame is None:
        draw_centered(surface, "this recording has no track installed", scene._row, 320, MUTED)
        draw_centered(surface, "ESC back", scene._small, surface.get_height() - 60, MUTED)
        return
    view = scene._camera.view
    surface.blit(scene._surface, (0, 0), pygame.Rect(*view.as_rect()))
    apply_powerups(scene, frame)
    if scene._powerups is not None:
        scene._powerup_view.draw_ground(surface, view, scene._powerups)
    draw_cars(surface, scene, view, frame)
    if scene._powerups is not None:
        scene._powerup_view.draw_air(surface, view, scene._powerups)
    draw_header(surface, scene)
    draw_stats(surface, scene, frame)
    if scene._show_panel and scene._network is not None:
        scene._panel.draw(surface, observe(scene._network, frame), scene._network)
    draw_centered(
        surface,
        "SPACE pause    R replay    V network    ESC back",
        scene._small,
        surface.get_height() - 42,
        MUTED,
    )


def apply_powerups(scene: ChampionPreviewScene, frame: dict[str, Any]) -> None:
    powerups = scene._powerups
    if powerups is None:
        return
    cooldowns = frame.get("zones")
    if isinstance(cooldowns, list):
        for zone, cooldown in zip(powerups.zones, cooldowns, strict=False):
            if isinstance(cooldown, int | float):
                zone.cooldown = float(cooldown)
    puddles = frame.get("puddles")
    if isinstance(puddles, list):
        powerups.puddles = [
            Puddle(Vec2(float(row[0]), float(row[1])), float(row[2]), -1, 0.0)
            for row in puddles
            if isinstance(row, list) and len(row) >= 3
        ]
    rush = frame.get("global")
    if isinstance(rush, int | float):
        powerups.global_timer = float(rush)


def draw_cars(
    surface: pygame.Surface, scene: ChampionPreviewScene, view: Any, frame: dict[str, Any]
) -> None:
    cars = frame.get("cars")
    effects = frame.get("fx")
    if not isinstance(cars, list):
        return
    for index, car in enumerate(cars):
        if not isinstance(car, list) or len(car) < 3:
            continue
        heading = float(car[2])
        atlas = scene._atlas if index == 0 else scene._rival_atlas
        palette = "blue" if index == 0 else "white"
        sprite = atlas.frame(palette, heading)
        centre = (round(float(car[0]) - view.x), round(float(car[1]) - view.y))
        if isinstance(effects, list) and index < len(effects):
            fx = effects[index]
            if isinstance(fx, list) and len(fx) >= 4:
                scene._powerup_view.draw_boost(
                    surface, view, centre, _Fx(*(float(value) for value in fx[:4]))
                )
        surface.blit(sprite, sprite.get_rect(center=centre))


def draw_header(surface: pygame.Surface, scene: ChampionPreviewScene) -> None:
    draw_centered(surface, scene._title_text, scene._title, 26, TEXT)
    draw_centered(
        surface,
        f"champion in blue   rivals in red   record score {scene._score:,.0f}",
        scene._small,
        62,
        ACCENT,
    )


def draw_stats(surface: pygame.Surface, scene: ChampionPreviewScene, frame: dict[str, Any]) -> None:
    speed = frame_speed(scene)
    kills = frame.get("kills", 0)
    lives = frame.get("lives", 0)
    progress = frame.get("progress", 0.0)
    laps = float(progress) / scene._track.length if scene._track is not None else 0.0
    box = pygame.Rect(16, surface.get_height() - 148, 330, 116)
    panel = pygame.Surface(box.size, pygame.SRCALPHA)
    panel.fill((8, 8, 14, 200))
    surface.blit(panel, box.topleft)
    pickups = frame.get("powerups", 0)
    lines = [
        f"SPEED    {speed:4.0f} px/s",
        f"PROGRESS {laps:5.2f} laps",
        f"KILLS    {kills:4}",
        f"POWER-UPS {pickups:3}",
        f"LIVES LOST {lives}",
    ]
    for index, line in enumerate(lines):
        rendered = scene._small.render(line, True, TEXT)
        surface.blit(rendered, (box.x + 12, box.y + 8 + index * 21))


def frame_speed(scene: ChampionPreviewScene) -> float:
    if not scene._frames:
        return 0.0
    index = scene._index()
    if index <= 0:
        return 0.0
    before = scene._frames[index - 1].get("cars")
    after = scene._frames[index].get("cars")
    if not isinstance(before, list) or not isinstance(after, list):
        return 0.0
    first, second = before[0], after[0]
    delta = Vec2(float(second[0]) - float(first[0]), float(second[1]) - float(first[1]))
    return delta.length() * scene._fps
