"""Watch the generation champion race its rivals, with its brain on screen.

The trainer records a real heat — the champion plus up to five rivals, live
power-ups and the champion's inputs — so this screen plays back a race rather
than a solo lap: the champion in blue, the rivals in red, sticky puddles and
pickup zones exactly as they were, and a live view of the network steering it.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING, Any

import pygame

from racing.ai.network import LAYERS, Network
from racing.ai.preview import normalise_frames, observe
from racing.config import settings
from racing.config.tuning import CameraTuning, PowerUpTuning
from racing.core.events import EventBus
from racing.core.vec2 import Vec2
from racing.gameplay.powerups import PowerUps, Puddle
from racing.render.network_panel import NetworkPanel
from racing.render.powerups import PowerUpView
from racing.render.sprites import CarAtlas
from racing.scenes.base import (
    MENU_BACK_KEYS,
    MENU_MOVE_KEYS,
    MENU_SELECT_KEYS,
    draw_centered,
)
from racing.world.camera import Camera

if TYPE_CHECKING:
    from racing.app import Game

TEXT = (238, 238, 238)
MUTED = (150, 150, 165)
ACCENT = (252, 152, 56)
RIVAL_TINT = (255, 96, 96)


@dataclass(slots=True)
class _Fx:
    boost_timer: float = 0.0
    slow_timer: float = 0.0
    shield_timer: float = 0.0
    ghost_timer: float = 0.0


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
        self._frames = normalise_frames(recording.get("frames") or [])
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
        surface.fill(settings.BACKGROUND)
        frame = self._frame()
        if self._surface is None or self._track is None or frame is None:
            draw_centered(surface, "this recording has no track installed", self._row, 320, MUTED)
            draw_centered(surface, "ESC back", self._small, surface.get_height() - 60, MUTED)
            return
        view = self._camera.view
        surface.blit(self._surface, (0, 0), pygame.Rect(*view.as_rect()))
        self._apply_powerups(frame)
        if self._powerups is not None:
            self._powerup_view.draw_ground(surface, view, self._powerups)
        self._draw_cars(surface, view, frame)
        if self._powerups is not None:
            self._powerup_view.draw_air(surface, view, self._powerups)
        self._draw_header(surface)
        self._draw_stats(surface, frame)
        if self._show_panel and self._network is not None:
            self._panel.draw(surface, observe(self._network, frame), self._network)
        draw_centered(
            surface,
            "SPACE pause    R replay    V network    ESC back",
            self._small,
            surface.get_height() - 42,
            MUTED,
        )

    def _apply_powerups(self, frame: dict[str, Any]) -> None:
        powerups = self._powerups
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

    def _draw_cars(self, surface: pygame.Surface, view: Any, frame: dict[str, Any]) -> None:
        cars = frame.get("cars")
        effects = frame.get("fx")
        if not isinstance(cars, list):
            return
        for index, car in enumerate(cars):
            if not isinstance(car, list) or len(car) < 3:
                continue
            heading = float(car[2])
            atlas = self._atlas if index == 0 else self._rival_atlas
            palette = "blue" if index == 0 else "white"
            sprite = atlas.frame(palette, heading)
            centre = (round(float(car[0]) - view.x), round(float(car[1]) - view.y))
            if isinstance(effects, list) and index < len(effects):
                fx = effects[index]
                if isinstance(fx, list) and len(fx) >= 4:
                    self._powerup_view.draw_boost(
                        surface, view, centre, _Fx(*(float(value) for value in fx[:4]))
                    )
            surface.blit(sprite, sprite.get_rect(center=centre))

    def _draw_header(self, surface: pygame.Surface) -> None:
        draw_centered(surface, self._title_text, self._title, 26, TEXT)
        draw_centered(
            surface,
            f"champion in blue   rivals in red   record score {self._score:,.0f}",
            self._small,
            62,
            ACCENT,
        )

    def _draw_stats(self, surface: pygame.Surface, frame: dict[str, Any]) -> None:
        speed = self._speed()
        kills = frame.get("kills", 0)
        lives = frame.get("lives", 0)
        progress = frame.get("progress", 0.0)
        laps = float(progress) / self._track.length if self._track is not None else 0.0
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
            rendered = self._small.render(line, True, TEXT)
            surface.blit(rendered, (box.x + 12, box.y + 8 + index * 21))

    def _speed(self) -> float:
        if not self._frames:
            return 0.0
        index = self._index()
        if index <= 0:
            return 0.0
        before = self._frames[index - 1].get("cars")
        after = self._frames[index].get("cars")
        if not isinstance(before, list) or not isinstance(after, list):
            return 0.0
        first, second = before[0], after[0]
        delta = Vec2(float(second[0]) - float(first[0]), float(second[1]) - float(first[1]))
        return delta.length() * self._fps

    def _back(self) -> None:
        from racing.scenes.training import TrainingResultsScene, TrainingSetupScene

        trainer = self._game.last_trainer
        if trainer is None:
            self._game.change_scene(TrainingSetupScene(self._game))
        else:
            self._game.change_scene(TrainingResultsScene(self._game, trainer))
