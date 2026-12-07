"""Watch the generation champion race its rivals, with its brain on screen.

The trainer records a real heat — the champion plus up to five rivals, live
power-ups and the champion's inputs — so this screen plays back a race rather
than a solo lap: the champion in blue, the rivals in red, sticky puddles and
pickup zones exactly as they were, and a live view of the network steering it.
"""

from __future__ import annotations

from typing import TYPE_CHECKING, Any

import pygame

from racing.ai.network import LAYERS, Network
from racing.config import settings
from racing.config.tuning import CameraTuning, PowerUpTuning
from racing.core.events import EventBus
from racing.core.vec2 import Vec2
from racing.gameplay.powerups import PowerUps
from racing.render.network_panel import NetworkPanel
from racing.render.powerups import PowerUpView
from racing.render.sprites import CarAtlas
from racing.scenes.base import MENU_BACK_KEYS, MENU_MOVE_KEYS, MENU_SELECT_KEYS
from racing.scenes.preview_draw import draw_preview
from racing.world.camera import Camera

if TYPE_CHECKING:
    from racing.app import Game

RIVAL_TINT = (255, 96, 96)


class ChampionPreviewScene:
    def __init__(
        self,
        game: Game,
        recording: dict[str, Any],
        title: str = "CHAMPION",
        score: float = 0.0,
        genome: list[float] | None = None,
        layers: tuple[int, ...] = LAYERS,
    ) -> None:
        self._game = game
        self._frames = [frame for frame in recording.get("frames") or [] if isinstance(frame, dict)]
        self._fps = float(recording.get("fps") or 30.0)
        self._title_text = title
        self._score = score
        self._network = Network(genome, layers) if genome is not None else None
        self._title = pygame.font.Font(None, 56)
        self._row = pygame.font.Font(None, 26)
        self._small = pygame.font.Font(None, 21)
        self._clock = 0.0
        self._paused = False
        self._show_panel = True
        track_name = recording.get("track")
        self._track = next((item for item in game.tracks if item.name == track_name), None)
        self._surface = None
        if self._track is not None:
            self._game.select_track(game.tracks.index(self._track))
            self._surface = game.track_surface
        self._camera = Camera(game.screen.get_width(), game.screen.get_height(), CameraTuning())
        self._atlas = CarAtlas.load(settings.car_atlas_path(), 2)
        self._rival_atlas = self._atlas.tinted(RIVAL_TINT)
        self._powerups = (
            PowerUps(PowerUpTuning(), EventBus(), self._track) if self._track is not None else None
        )
        self._powerup_view = PowerUpView()
        self._panel = NetworkPanel()
        self._snap_camera()

    @property
    def duration(self) -> float:
        return len(self._frames) / self._fps if self._fps else 0.0

    def _index(self) -> int:
        if not self._frames:
            return 0
        return min(len(self._frames) - 1, max(0, int(self._clock * self._fps)))

    def _frame(self) -> dict[str, Any] | None:
        return self._frames[self._index()] if self._frames else None

    def _champion_position(self) -> Vec2 | None:
        frame = self._frame()
        if frame is None:
            return None
        cars = frame.get("cars")
        if not isinstance(cars, list) or not cars:
            return None
        first = cars[0]
        return Vec2(float(first[0]), float(first[1]))

    def _snap_camera(self) -> None:
        position = self._champion_position()
        if position is not None and self._track is not None:
            self._camera.snap(position, self._track.width_px, self._track.height_px)

    def handle_event(self, event: pygame.event.Event) -> None:
        if event.type != pygame.KEYDOWN:
            return
        audio = getattr(self._game, "audio", None)
        if audio is not None:
            if event.key in MENU_MOVE_KEYS:
                audio.ui_move()
            elif event.key in MENU_SELECT_KEYS:
                audio.ui_select()
            elif event.key in MENU_BACK_KEYS:
                audio.ui_back()

        if event.key == pygame.K_ESCAPE:
            self._back()
        elif event.key == pygame.K_SPACE:
            self._paused = not self._paused
        elif event.key == pygame.K_r:
            self._clock = 0.0
            self._snap_camera()
        elif event.key == pygame.K_v:
            self._show_panel = not self._show_panel

    def update(self, dt: float) -> None:
        if self._paused or not self._frames:
            return
        self._clock = min(self.duration, self._clock + dt)
        self._powerup_view.tick(dt)
        position = self._champion_position()
        if position is not None and self._track is not None:
            self._camera.update(position, self._track.width_px, self._track.height_px, dt)

    def draw(self, surface: pygame.Surface) -> None:
        draw_preview(surface, self)

    def _back(self) -> None:
        from racing.scenes.training_results import TrainingResultsScene
        from racing.scenes.training_setup import TrainingSetupScene

        trainer = self._game.last_trainer
        if trainer is None:
            self._game.change_scene(TrainingSetupScene(self._game))
        else:
            self._game.change_scene(TrainingResultsScene(self._game, trainer))
