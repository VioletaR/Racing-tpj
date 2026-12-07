"""In-game map editor: draw a circuit with waypoints, place blocks, save and play.

The editor manipulates a :class:`~racing.world.track_builder.TrackDraft` and
rasterises it through the same builder the bundled tracks use, so anything saved
here is a normal track: ordered checkpoints, four spawns, obstacles.
"""

from __future__ import annotations

from typing import TYPE_CHECKING

import pygame

from racing.config import settings
from racing.scenes.editor_draw import CANVAS, OBSTACLE_MODE, TRACK_MODE, draw_editor
from racing.world.loader import TrackFormatError, build_track, load_track, save_track
from racing.world.spline import COLUMNS, ROWS, TILE
from racing.world.track_builder import (
    MIN_CONTROL_POINTS,
    WORLD_HEIGHT,
    WORLD_WIDTH,
    TrackDraft,
    build_payload,
)

if TYPE_CHECKING:
    from racing.app import Game

HANDLE_RADIUS = 1.7  # tiles, how close a click must be to grab a waypoint
MAX_NAME_LENGTH = 26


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
        draw_editor(surface, self)

    # -- coordinates -----------------------------------------------------

    def _to_tile(self, screen: tuple[int, int]) -> tuple[float, float]:
        world_x = (screen[0] - self._origin[0]) / self._scale
        world_y = (screen[1] - self._origin[1]) / self._scale
        return (
            min(max(world_x / TILE, 0.5), COLUMNS - 0.5),
            min(max(world_y / TILE, 0.5), ROWS - 0.5),
        )
