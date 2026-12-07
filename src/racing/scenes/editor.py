"""In-game map editor: draw a circuit with waypoints, place blocks, save and play.

The editor manipulates a :class:`~racing.world.track_builder.TrackDraft` and
rasterises it through the same builder the bundled tracks use, so anything saved
here is a normal track: ordered checkpoints, four spawns, obstacles.
"""

from __future__ import annotations

import math
from typing import TYPE_CHECKING

import pygame

from racing.config import settings
from racing.scenes.base import draw_centered
from racing.world.loader import TrackFormatError, build_track, load_track, save_track
from racing.world.track_builder import (
    COLUMNS,
    MIN_CONTROL_POINTS,
    ROWS,
    TILE,
    TRACK_RADIUS_TILES,
    WORLD_HEIGHT,
    WORLD_WIDTH,
    TrackDraft,
    build_payload,
    sample_curve,
    tangent,
)

if TYPE_CHECKING:
    from racing.app import Game

TEXT = (238, 238, 238)
MUTED = (150, 150, 160)
ACCENT = (252, 152, 56)
ROAD = (98, 100, 106)
VOID = (24, 23, 31)
OBSTACLE = (198, 60, 64)
CANVAS = pygame.Rect(16, 76, 936, 628)
PANEL = pygame.Rect(968, 76, 296, 628)
HANDLE_RADIUS = 1.7  # tiles, how close a click must be to grab a waypoint
MAX_NAME_LENGTH = 26

TRACK_MODE = "track"
OBSTACLE_MODE = "obstacle"


class EditorScene:
    def __init__(self, game: Game) -> None:
        self._game = game
        self._draft = TrackDraft()
        self._mode = TRACK_MODE
        self._dragging: int | None = None
        self._editing_name = False
        self._name_buffer = ""
        self._message = "click to place waypoints"
        self._title = pygame.font.Font(None, 44)
        self._heading = pygame.font.Font(None, 28)
        self._body = pygame.font.Font(None, 22)
        self._small = pygame.font.Font(None, 20)
        self._scale = min(CANVAS.width / WORLD_WIDTH, CANVAS.height / WORLD_HEIGHT)
        self._origin = (
            CANVAS.x + (CANVAS.width - WORLD_WIDTH * self._scale) / 2,
            CANVAS.y + (CANVAS.height - WORLD_HEIGHT * self._scale) / 2,
        )

    # -- input -----------------------------------------------------------

    def handle_event(self, event: pygame.event.Event) -> None:
        if event.type == pygame.KEYDOWN:
            audio = self._game.audio
            if event.key in (pygame.K_g, pygame.K_s):
                audio.ui_select()
            elif event.key in (pygame.K_c, pygame.K_ESCAPE):
                audio.ui_back()
            else:
                audio.ui_move()
            self._handle_key(event)
        elif event.type == pygame.MOUSEBUTTONDOWN:
            self._handle_click(event)
        elif event.type == pygame.MOUSEMOTION:
            self._handle_motion(event)
        elif event.type == pygame.MOUSEBUTTONUP and event.button == 1:
            self._dragging = None

    def update(self, dt: float) -> None:
        return

    def _handle_key(self, event: pygame.event.Event) -> None:
        if self._editing_name:
            self._handle_name_key(event)
            return
        if event.key == pygame.K_ESCAPE:
            from racing.scenes.setup import SetupScene

            self._game.change_scene(SetupScene(self._game))
        elif event.key == pygame.K_TAB:
            self._mode = OBSTACLE_MODE if self._mode == TRACK_MODE else TRACK_MODE
        elif event.key == pygame.K_s:
            self._save()
        elif event.key == pygame.K_n:
            self._editing_name = True
            self._name_buffer = self._draft.name
        elif event.key == pygame.K_c:
            self._draft.clear()
            self._message = "cleared"
        elif event.key == pygame.K_g:
            self._generate()
            self._message = "generated a random circuit — S saves it"
        elif event.key == pygame.K_BACKSPACE:
            self._undo_last()

    def _generate(self) -> None:
        from racing.world.generator import random_draft

        generated = random_draft(name=self._draft.name)
        self._draft.control_points = list(generated.control_points)
        self._draft.obstacles = set(generated.obstacles)

    def _handle_name_key(self, event: pygame.event.Event) -> None:
        if event.key == pygame.K_ESCAPE:
            self._editing_name = False
        elif event.key in (pygame.K_RETURN, pygame.K_KP_ENTER):
            name = self._name_buffer.strip()
            self._draft.name = name[:MAX_NAME_LENGTH] or "Custom Circuit"
            self._editing_name = False
        elif event.key == pygame.K_BACKSPACE:
            self._name_buffer = self._name_buffer[:-1]
        elif (
            event.unicode
            and event.unicode.isprintable()
            and len(self._name_buffer) < MAX_NAME_LENGTH
        ):
            self._name_buffer += event.unicode

    def _handle_click(self, event: pygame.event.Event) -> None:
        if not CANVAS.collidepoint(event.pos):
            return
        tile_x, tile_y = self._to_tile(event.pos)
        if self._mode == OBSTACLE_MODE:
            self._draft.toggle_obstacle(int(tile_x), int(tile_y))
            return
        if event.button == 1:
            grabbed = self._draft.nearest_point(tile_x, tile_y, HANDLE_RADIUS)
            if grabbed is None:
                grabbed = self._draft.add_point(tile_x, tile_y)
            self._dragging = grabbed
        elif event.button == 3:
            grabbed = self._draft.nearest_point(tile_x, tile_y, HANDLE_RADIUS)
            if grabbed is not None:
                self._draft.remove_point(grabbed)

    def _handle_motion(self, event: pygame.event.Event) -> None:
        if self._dragging is None:
            return
        tile_x, tile_y = self._to_tile(event.pos)
        self._draft.move_point(self._dragging, tile_x, tile_y)

    def _undo_last(self) -> None:
        if self._draft.control_points:
            self._draft.remove_point(len(self._draft.control_points) - 1)

    def _save(self) -> None:
        if not self._draft.ready:
            self._message = f"place at least {MIN_CONTROL_POINTS} waypoints"
            return
        try:
            payload = build_payload(self._draft)
            track = build_track(payload)
        except (TrackFormatError, ValueError) as error:
            self._message = str(error)
            return
        if not all(track.is_on_road(spawn.position) for spawn in track.spawns):
            self._message = "the start is off the road - move those waypoints inwards"
            return
        path = save_track(payload, settings.saved_tracks_dir())
        saved = load_track(path)
        self._game.reload_tracks(select=saved.name)
        from racing.scenes.setup import SetupScene

        self._game.change_scene(SetupScene(self._game))

    # -- drawing ---------------------------------------------------------

    def draw(self, surface: pygame.Surface) -> None:
        surface.fill(settings.BACKGROUND)
        self._draw_header(surface)
        pygame.draw.rect(surface, VOID, CANVAS)
        pygame.draw.rect(surface, (48, 48, 62), CANVAS, width=2)
        if self._draft.ready:
            self._draw_track(surface)
        self._draw_obstacles(surface)
        self._draw_waypoints(surface)
        self._draw_panel(surface)
        if self._editing_name:
            self._draw_name_prompt(surface)

    def _draw_header(self, surface: pygame.Surface) -> None:
        surface.blit(self._title.render("MAP EDITOR", True, TEXT), (20, 18))
        name = self._name_buffer if self._editing_name else self._draft.name
        label = self._heading.render(name, True, ACCENT)
        surface.blit(label, label.get_rect(midtop=(surface.get_width() // 2, 22)))
        mode = "OBSTACLES" if self._mode == OBSTACLE_MODE else "TRACK"
        tag = self._heading.render(mode, True, MUTED)
        surface.blit(tag, tag.get_rect(topright=(surface.get_width() - 20, 22)))

    def _draw_track(self, surface: pygame.Surface) -> None:
        points = sample_curve(self._draft.control_points)
        radius = max(4, round(TRACK_RADIUS_TILES * TILE * self._scale))
        screen = [self._to_screen(x * TILE, y * TILE) for x, y in points]
        for index, start in enumerate(screen):
            end = screen[(index + 1) % len(screen)]
            pygame.draw.line(surface, ROAD, start, end, radius * 2)
        for point in screen:
            pygame.draw.circle(surface, ROAD, point, radius)
        self._draw_start_line(surface, points)

    def _draw_start_line(self, surface: pygame.Surface, points: list[tuple[float, float]]) -> None:
        angle = tangent(points, 0)
        centre = self._to_screen(points[0][0] * TILE, points[0][1] * TILE)
        half = TRACK_RADIUS_TILES * TILE * self._scale * 0.9
        normal = (-math.sin(angle), math.cos(angle))
        start = (centre[0] - normal[0] * half, centre[1] - normal[1] * half)
        end = (centre[0] + normal[0] * half, centre[1] + normal[1] * half)
        pygame.draw.line(surface, (24, 24, 30), start, end, 6)
        pygame.draw.line(surface, (244, 244, 238), start, end, 3)

    def _draw_obstacles(self, surface: pygame.Surface) -> None:
        size = max(3, round(TILE * self._scale))
        for tile_x, tile_y in self._draft.obstacles:
            rect = pygame.Rect(0, 0, size, size)
            rect.center = self._to_screen((tile_x + 0.5) * TILE, (tile_y + 0.5) * TILE)
            pygame.draw.rect(surface, OBSTACLE, rect, border_radius=2)

    def _draw_waypoints(self, surface: pygame.Surface) -> None:
        for index, (tile_x, tile_y) in enumerate(self._draft.control_points):
            centre = self._to_screen(tile_x * TILE, tile_y * TILE)
            active = index == self._dragging
            outer = 8 if active else 7
            inner = 5 if active else 4
            pygame.draw.circle(surface, (20, 20, 26), centre, outer)
            pygame.draw.circle(surface, (255, 255, 255) if active else ACCENT, centre, inner)
        if not self._draft.ready:
            draw_centered(
                surface,
                f"place {MIN_CONTROL_POINTS} waypoints to close the circuit",
                self._heading,
                CANVAS.centery,
                MUTED,
            )

    def _draw_panel(self, surface: pygame.Surface) -> None:
        pygame.draw.rect(surface, (20, 20, 28), PANEL, border_radius=6)
        y = PANEL.y + 16
        track_lines = [
            ("TRACK MODE" if self._mode == TRACK_MODE else "track mode", ACCENT),
            ("click   add waypoint", MUTED),
            ("drag    move waypoint", MUTED),
            ("right   delete waypoint", MUTED),
            ("", MUTED),
        ]
        obstacle_lines = [
            ("OBSTACLE MODE" if self._mode == OBSTACLE_MODE else "obstacle mode", ACCENT),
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
                surface.blit(self._body.render(text, True, color), (PANEL.x + 16, y))
            y += 22 if text else 10

        y += 12
        stats = [
            f"WAYPOINTS  {len(self._draft.control_points)}",
            f"OBSTACLES  {len(self._draft.obstacles)}",
            "READY TO SAVE" if self._draft.ready else f"NEED {MIN_CONTROL_POINTS}+ WAYPOINTS",
        ]
        for line in stats:
            surface.blit(self._small.render(line, True, TEXT), (PANEL.x + 16, y))
            y += 20
        y += 8
        for chunk in _wrap(self._message, 30):
            surface.blit(self._small.render(chunk, True, ACCENT), (PANEL.x + 16, y))
            y += 18

    def _draw_name_prompt(self, surface: pygame.Surface) -> None:
        box = pygame.Rect(0, 0, 620, 120)
        box.center = (surface.get_width() // 2, surface.get_height() // 2)
        pygame.draw.rect(surface, (18, 18, 26), box, border_radius=8)
        pygame.draw.rect(surface, ACCENT, box, width=2, border_radius=8)
        draw_centered(surface, "MAP NAME", self._heading, box.y + 26, MUTED)
        draw_centered(surface, self._name_buffer + "_", self._title, box.y + 72, TEXT)
        draw_centered(surface, "ENTER accept    ESC cancel", self._small, box.bottom + 22, MUTED)

    # -- coordinates -----------------------------------------------------

    def _to_screen(self, world_x: float, world_y: float) -> tuple[int, int]:
        return (
            round(self._origin[0] + world_x * self._scale),
            round(self._origin[1] + world_y * self._scale),
        )

    def _to_tile(self, screen: tuple[int, int]) -> tuple[float, float]:
        world_x = (screen[0] - self._origin[0]) / self._scale
        world_y = (screen[1] - self._origin[1]) / self._scale
        return (
            min(max(world_x / TILE, 0.5), COLUMNS - 0.5),
            min(max(world_y / TILE, 0.5), ROWS - 0.5),
        )


def _wrap(text: str, width: int) -> list[str]:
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
