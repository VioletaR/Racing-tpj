"""Canvas, panel and prompt drawing for the in-game map editor."""

from __future__ import annotations

import math
from typing import TYPE_CHECKING

import pygame

from racing.config import settings
from racing.scenes.base import draw_centered
from racing.world.spline import TILE, sample_curve, tangent
from racing.world.track_builder import MIN_CONTROL_POINTS, TRACK_RADIUS_TILES

if TYPE_CHECKING:
    from racing.scenes.editor import EditorScene

TEXT = (238, 238, 238)
MUTED = (150, 150, 160)
ACCENT = (252, 152, 56)
ROAD = (98, 100, 106)
VOID = (24, 23, 31)
OBSTACLE = (198, 60, 64)
CANVAS = pygame.Rect(16, 76, 936, 628)
PANEL = pygame.Rect(968, 76, 296, 628)

TRACK_MODE = "track"
OBSTACLE_MODE = "obstacle"


def draw_editor(surface: pygame.Surface, scene: EditorScene) -> None:
    surface.fill(settings.BACKGROUND)
    draw_header(surface, scene)
    pygame.draw.rect(surface, VOID, CANVAS)
    pygame.draw.rect(surface, (48, 48, 62), CANVAS, width=2)
    if scene._draft.ready:
        draw_track(surface, scene)
    draw_obstacles(surface, scene)
    draw_waypoints(surface, scene)
    draw_panel(surface, scene)
    if scene._editing_name:
        draw_name_prompt(surface, scene)


def draw_header(surface: pygame.Surface, scene: EditorScene) -> None:
    surface.blit(scene._title.render("MAP EDITOR", True, TEXT), (20, 18))
    name = scene._name_buffer if scene._editing_name else scene._draft.name
    label = scene._heading.render(name, True, ACCENT)
    surface.blit(label, label.get_rect(midtop=(surface.get_width() // 2, 22)))
    mode = "OBSTACLES" if scene._mode == OBSTACLE_MODE else "TRACK"
    tag = scene._heading.render(mode, True, MUTED)
    surface.blit(tag, tag.get_rect(topright=(surface.get_width() - 20, 22)))


def draw_track(surface: pygame.Surface, scene: EditorScene) -> None:
    points = sample_curve(scene._draft.control_points)
    radius = max(4, round(TRACK_RADIUS_TILES * TILE * scene._scale))
    screen = [to_screen(scene, x * TILE, y * TILE) for x, y in points]
    for index, start in enumerate(screen):
        end = screen[(index + 1) % len(screen)]
        pygame.draw.line(surface, ROAD, start, end, radius * 2)
    for point in screen:
        pygame.draw.circle(surface, ROAD, point, radius)
    draw_start_line(surface, scene, points)


def draw_start_line(
    surface: pygame.Surface, scene: EditorScene, points: list[tuple[float, float]]
) -> None:
    angle = tangent(points, 0)
    centre = to_screen(scene, points[0][0] * TILE, points[0][1] * TILE)
    half = TRACK_RADIUS_TILES * TILE * scene._scale * 0.9
    normal = (-math.sin(angle), math.cos(angle))
    start = (centre[0] - normal[0] * half, centre[1] - normal[1] * half)
    end = (centre[0] + normal[0] * half, centre[1] + normal[1] * half)
    pygame.draw.line(surface, (24, 24, 30), start, end, 6)
    pygame.draw.line(surface, (244, 244, 238), start, end, 3)


def draw_obstacles(surface: pygame.Surface, scene: EditorScene) -> None:
    size = max(3, round(TILE * scene._scale))
    for tile_x, tile_y in scene._draft.obstacles:
        rect = pygame.Rect(0, 0, size, size)
        rect.center = to_screen(scene, (tile_x + 0.5) * TILE, (tile_y + 0.5) * TILE)
        pygame.draw.rect(surface, OBSTACLE, rect, border_radius=2)


def draw_waypoints(surface: pygame.Surface, scene: EditorScene) -> None:
    for index, (tile_x, tile_y) in enumerate(scene._draft.control_points):
        centre = to_screen(scene, tile_x * TILE, tile_y * TILE)
        active = index == scene._dragging
        outer = 8 if active else 7
        inner = 5 if active else 4
        pygame.draw.circle(surface, (20, 20, 26), centre, outer)
        pygame.draw.circle(surface, (255, 255, 255) if active else ACCENT, centre, inner)
    if not scene._draft.ready:
        draw_centered(
            surface,
            f"place {MIN_CONTROL_POINTS} waypoints to close the circuit",
            scene._heading,
            CANVAS.centery,
            MUTED,
        )


def draw_panel(surface: pygame.Surface, scene: EditorScene) -> None:
    pygame.draw.rect(surface, (20, 20, 28), PANEL, border_radius=6)
    y = PANEL.y + 16
    track_lines = [
        ("TRACK MODE" if scene._mode == TRACK_MODE else "track mode", ACCENT),
        ("click   add waypoint", MUTED),
        ("drag    move waypoint", MUTED),
        ("right   delete waypoint", MUTED),
        ("", MUTED),
    ]
    obstacle_lines = [
        ("OBSTACLE MODE" if scene._mode == OBSTACLE_MODE else "obstacle mode", ACCENT),
        ("click   place / remove block", MUTED),
        ("", MUTED),
    ]
    keys = [
        ("TAB   switch mode", TEXT),
        ("N     rename", TEXT),
        ("S     save and play", TEXT),
        ("G     random circuit", TEXT),
        ("C     clear", TEXT),
        ("ESC   back", TEXT),
    ]
    for text, color in track_lines + obstacle_lines + keys:
        if text:
            surface.blit(scene._body.render(text, True, color), (PANEL.x + 16, y))
        y += 22 if text else 10

    y += 12
    stats = [
        f"WAYPOINTS  {len(scene._draft.control_points)}",
        f"OBSTACLES  {len(scene._draft.obstacles)}",
        "READY TO SAVE" if scene._draft.ready else f"NEED {MIN_CONTROL_POINTS}+ WAYPOINTS",
    ]
    for line in stats:
        surface.blit(scene._small.render(line, True, TEXT), (PANEL.x + 16, y))
        y += 20
    y += 8
    for chunk in wrap(scene._message, 30):
        surface.blit(scene._small.render(chunk, True, ACCENT), (PANEL.x + 16, y))
        y += 18


def draw_name_prompt(surface: pygame.Surface, scene: EditorScene) -> None:
    box = pygame.Rect(0, 0, 620, 120)
    box.center = (surface.get_width() // 2, surface.get_height() // 2)
    pygame.draw.rect(surface, (18, 18, 26), box, border_radius=8)
    pygame.draw.rect(surface, ACCENT, box, width=2, border_radius=8)
    draw_centered(surface, "MAP NAME", scene._heading, box.y + 26, MUTED)
    draw_centered(surface, scene._name_buffer + "_", scene._title, box.y + 72, TEXT)
    draw_centered(surface, "ENTER accept    ESC cancel", scene._small, box.bottom + 22, MUTED)


def to_screen(scene: EditorScene, world_x: float, world_y: float) -> tuple[int, int]:
    return (
        round(scene._origin[0] + world_x * scene._scale),
        round(scene._origin[1] + world_y * scene._scale),
    )


def wrap(text: str, width: int) -> list[str]:
    words = text.split()
    lines: list[str] = []
    current = ""
    for word in words:
        candidate = f"{current} {word}".strip()
        if len(candidate) <= width:
            current = candidate
        else:
            lines.append(current)
            current = word
    if current:
        lines.append(current)
    return lines[:3]
