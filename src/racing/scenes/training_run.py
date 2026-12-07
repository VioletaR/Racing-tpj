"""Training run screen: real cars, real power-ups, the network live."""

from __future__ import annotations

from typing import TYPE_CHECKING

import pygame

from racing.ai.preview import Activation
from racing.ai.trainer import Trainer
from racing.config import settings
from racing.render.effects import Effects
from racing.render.hud import Hud
from racing.render.network_panel import NetworkPanel
from racing.render.renderer import Renderer
from racing.scenes.training_common import ACCENT, MUTED, SPEEDS, TEXT
from racing.scenes.training_results import TrainingResultsScene

if TYPE_CHECKING:
    from racing.app import Game


class TrainingRunScene:
    """The training race itself: real cars, real power-ups, the network live."""

    def __init__(self, game: Game, trainer: Trainer) -> None:
        self._game = game
        self._trainer = trainer
        self._title = pygame.font.Font(None, 30)
        self._small = pygame.font.Font(None, 22)
        self._speed = 1
        self._skipping = False
        self._renderer: Renderer | None = None
        self._hud = Hud()
        self._effects = Effects()
        self._panel = NetworkPanel()
        self._rendered_race = None
        self._map_name = ""
        self._refresh_map()

    def _refresh_map(self) -> None:
        track = self._trainer.track
        if track.name == self._map_name:
            return
        self._map_name = track.name
        index = next(
            (
                position
                for position, item in enumerate(self._game.tracks)
                if item.name == track.name
            ),
            None,
        )
        if index is not None:
            self._game.select_track(index)

    def _ensure_view(self) -> None:
        race = self._trainer.current_race
        if race is None or race is self._rendered_race:
            return
        self._refresh_map()
        self._rendered_race = race
        self._renderer = Renderer(race, self._game.track_surface)
        self._hud = Hud()

    def handle_event(self, event: pygame.event.Event) -> None:
        if event.type != pygame.KEYDOWN:
            return
        audio = self._game.audio
        if event.key == pygame.K_ESCAPE:
            audio.ui_back()
            self._game.last_trainer = self._trainer
            self._game.change_scene(TrainingResultsScene(self._game, self._trainer))
        elif event.key in (pygame.K_LEFT, pygame.K_a):
            audio.ui_move()
            self._speed = max(0, self._speed - 1)
        elif event.key in (pygame.K_RIGHT, pygame.K_d):
            audio.ui_move()
            self._speed = min(len(SPEEDS) - 1, self._speed + 1)
        elif event.key in (pygame.K_RETURN, pygame.K_KP_ENTER):
            audio.ui_select()
            self._skipping = True

    def update(self, dt: float) -> None:
        steps = 2000 if self._skipping else SPEEDS[self._speed]
        self._trainer.advance(steps)
        self._ensure_view()
        if self._trainer.done:
            self._game.last_trainer = self._trainer
            self._game.change_scene(TrainingResultsScene(self._game, self._trainer))

    def draw(self, surface: pygame.Surface) -> None:
        surface.fill(settings.BACKGROUND)
        trainer = self._trainer
        race = trainer.current_race
        if race is not None and self._renderer is not None:
            self._renderer.draw(surface, race, self._effects)
        heading = (
            f"GENERATION {min(trainer.generation + 1, trainer.config.generations)}"
            f"/{trainer.config.generations}    "
            f"HEAT {min(trainer.heats_done + 1, trainer.heats_total)}/{trainer.heats_total}    "
            f"BEST {trainer.best_so_far:,.0f}"
        )
        surface.blit(self._title.render(heading, True, ACCENT), (18, 16))
        surface.blit(
            self._small.render(
                f"map {trainer.track.name}    sim {trainer.elapsed_seconds:.0f}s"
                f"    x{SPEEDS[self._speed]}{'    SKIPPING' if self._skipping else ''}",
                True,
                MUTED,
            ),
            (18, 48),
        )
        self._draw_network(surface)
        bar = pygame.Rect(18, surface.get_height() - 62, surface.get_width() - 470, 8)
        pygame.draw.rect(surface, (40, 40, 52), bar, border_radius=4)
        filled = pygame.Rect(bar.x, bar.y, int(bar.width * trainer.heat_fraction), bar.height)
        pygame.draw.rect(surface, ACCENT, filled, border_radius=4)
        surface.blit(
            self._small.render(
                "LEFT/RIGHT speed    ENTER skip to results    ESC stop and look",
                True,
                MUTED,
            ),
            (18, surface.get_height() - 44),
        )

    def _draw_network(self, surface: pygame.Surface) -> None:
        heat = self._trainer.heat
        race = self._trainer.current_race
        if heat is None or race is None:
            return
        leader = race.leader()
        if leader is None:
            return
        driver = heat.drivers.get(leader.car_id)
        if driver is None:
            return
        activation = Activation(layers=driver.network.forward(driver.inputs()))
        self._panel.draw(surface, activation, driver.network)
        label = self._small.render(f"{leader.label} THINKING", True, TEXT)
        surface.blit(
            label,
            label.get_rect(right=surface.get_width() - 14, top=NetworkPanel.height + 22),
        )
