"""Training setup screen: the experiment's control panel."""

from __future__ import annotations

from typing import TYPE_CHECKING

import pygame

from racing.ai.evolution import EvolutionConfig
from racing.ai.goals import NORMAL
from racing.ai.network import layers_for
from racing.ai.store import load_network
from racing.ai.timing import heat_seconds, training_rules
from racing.ai.trainer import Trainer
from racing.config import settings
from racing.scenes.base import (
    MENU_BACK_KEYS,
    MENU_MOVE_KEYS,
    MENU_SELECT_KEYS,
    draw_centered,
)
from racing.scenes.training_common import (
    ACCENT,
    MUTED,
    ROWS,
    TEXT,
    _add_random_maps,
    _adjust_row,
    _newest_network,
    _score_formula,
)
from racing.scenes.training_run import TrainingRunScene

if TYPE_CHECKING:
    from racing.app import Game


class TrainingSetupScene:
    def __init__(self, game: Game) -> None:
        self._game = game
        self._selection = 0
        self._title = pygame.font.Font(None, 84)
        self._row = pygame.font.Font(None, 34)
        self._small = pygame.font.Font(None, 24)
        self._map_index = game.track_index
        self._heat = 8
        self._population = 24
        self._generations = 10
        self._seconds = 60.0
        self._powerups = True
        self._hot_potato = False
        self._perception = "road"
        self._goal = NORMAL
        self._resume, self._resume_layers = _newest_network()

    def handle_event(self, event: pygame.event.Event) -> None:
        if event.type == pygame.KEYDOWN:
            audio = getattr(self._game, "audio", None)
            if audio is not None:
                if event.key in MENU_MOVE_KEYS:
                    audio.ui_move()
                elif event.key in MENU_SELECT_KEYS:
                    audio.ui_select()
                elif event.key in MENU_BACK_KEYS:
                    audio.ui_back()

        if event.type != pygame.KEYDOWN:
            return
        if event.key == pygame.K_ESCAPE:
            from racing.scenes.setup import SetupScene

            self._game.change_scene(SetupScene(self._game))
        elif event.key in (pygame.K_UP, pygame.K_w):
            self._selection = (self._selection - 1) % len(ROWS)
        elif event.key in (pygame.K_DOWN, pygame.K_s):
            self._selection = (self._selection + 1) % len(ROWS)
        elif event.key in (pygame.K_LEFT, pygame.K_a):
            _adjust_row(self, -1)
        elif event.key in (pygame.K_RIGHT, pygame.K_d):
            _adjust_row(self, 1)
        elif event.key == pygame.K_g:
            _add_random_maps(self._game)
        elif event.key in (pygame.K_RETURN, pygame.K_KP_ENTER):
            self._start()

    def update(self, dt: float) -> None:
        return

    def draw(self, surface: pygame.Surface) -> None:
        surface.fill(settings.BACKGROUND)
        draw_centered(surface, "TRAIN A DRIVER", self._title, 54, TEXT)
        inputs = layers_for(self._perception)[0]
        draw_centered(
            surface,
            f"{inputs} inputs -> 12/8 hidden -> 4 outputs, bred over generations",
            self._small,
            112,
            MUTED,
        )
        map_name = (
            "RANDOM EACH GENERATION"
            if self._map_index >= len(self._game.tracks)
            else self._game.tracks[self._map_index].name
        )
        vision = "ROAD + POWER-UPS (14)" if self._perception == "powerups" else "ROAD ONLY (7)"
        resume_name, resume_ink = "OFF", TEXT
        if self._resume is not None and self._resume_layers == layers_for(self._perception):
            resume_name = self._resume.name
        elif self._resume is not None:
            resume_name, resume_ink = "SKIPPED (other vision)", MUTED
        values = [
            ("MAP", map_name),
            ("CARS AT ONCE", str(self._heat)),
            ("POPULATION", str(self._population)),
            ("GENERATIONS", str(self._generations)),
            ("SECONDS PER HEAT", self._seconds_label()),
            ("POWER-UPS", "ON" if self._powerups else "OFF"),
            ("MODE", "HOT POTATO" if self._hot_potato else "NORMAL"),
            ("VISION", vision),
            ("GOAL", self._goal.name.upper()),
            ("RESUME FROM", resume_name),
        ]
        top = 148
        for index, (label, value) in enumerate(values):
            y = top + index * 34
            if index == self._selection:
                box = pygame.Rect(250, y - 6, surface.get_width() - 500, 32)
                pygame.draw.rect(surface, (30, 30, 44), box, border_radius=8)
                pygame.draw.rect(surface, ACCENT, box, width=2, border_radius=8)
            colour = ACCENT if index == self._selection else MUTED
            surface.blit(self._row.render(label, True, colour), (280, y))
            ink = resume_ink if ROWS[index] == "resume" else TEXT
            surface.blit(self._row.render(value, True, ink), (620, y))
        draw_centered(surface, self._goal.summary, self._small, 505, TEXT)
        draw_centered(surface, "score = " + _score_formula(self._goal), self._small, 532, MUTED)
        draw_centered(
            surface,
            "UP/DOWN select    LEFT/RIGHT change    G add random maps    ENTER train    ESC back",
            self._small,
            surface.get_height() - 60,
            MUTED,
        )

    def _seconds_label(self) -> str:
        """The configured time, and the longer heat the current map needs."""
        base = f"{self._seconds:.0f}"
        track = self._game.track
        effective = heat_seconds(track, training_rules(), self._seconds)
        if effective <= self._seconds + 0.5:
            return base
        return f"{base}  ({effective:.0f} on this map)"

    def _start(self) -> None:
        random_maps = self._map_index >= len(self._game.tracks)
        if not random_maps:
            self._game.select_track(self._map_index)
        else:
            self._game.select_track(0)
        layers = layers_for(self._perception)
        seed = None
        if self._resume is not None and self._resume_layers == layers:
            loaded = load_network(self._resume)
            seed = loaded[0] if loaded else None
        config = EvolutionConfig(
            population=self._population,
            heat_size=self._heat,
            generations=self._generations,
            seconds=self._seconds,
            seed=None,
            layers=layers,
        )
        trainer = Trainer(
            self._game.track,
            config,
            tracks=list(self._game.tracks) if random_maps else None,
            goal=self._goal,
            powerups=self._powerups,
            hot_potato=self._hot_potato,
            view=(self._game.screen.get_width(), self._game.screen.get_height()),
            seed_genome=seed,
            network_dir=settings.networks_dir(),
            recording_dir=settings.recordings_dir(),
        )
        self._game.change_scene(TrainingRunScene(self._game, trainer))
