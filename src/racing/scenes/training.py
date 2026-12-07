"""Training screens: configure a run, watch it, and read the results.

The setup screen is the experiment's control panel (map, heat size, population,
generations, power-ups, mode, resume). The run screen advances the trainer with
a per-frame budget so it stays responsive; the results screen lists what each
generation achieved and opens the champion's replay.
"""

from __future__ import annotations

from pathlib import Path
from typing import TYPE_CHECKING

import pygame

from racing.ai.evolution import EvolutionConfig
from racing.ai.goals import GOALS, NORMAL, Goal
from racing.ai.network import layers_for
from racing.ai.preview import Activation
from racing.ai.store import load_network
from racing.ai.trainer import Trainer
from racing.config import settings
from racing.render.effects import Effects
from racing.render.hud import Hud
from racing.render.network_panel import NetworkPanel
from racing.render.renderer import Renderer
from racing.scenes.base import (
    MENU_BACK_KEYS,
    MENU_MOVE_KEYS,
    MENU_SELECT_KEYS,
    draw_centered,
)
from racing.scenes.preview import ChampionPreviewScene

if TYPE_CHECKING:
    from racing.app import Game

TEXT = (238, 238, 238)
MUTED = (150, 150, 160)
ACCENT = (252, 152, 56)
OFF = (96, 96, 108)
PANEL = (18, 18, 26)

ROWS = (
    "map",
    "heat",
    "population",
    "generations",
    "seconds",
    "powerups",
    "mode",
    "vision",
    "goal",
    "resume",
)
SPEEDS = (2, 6, 18, 54)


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
        self._seconds = 25.0
        self._powerups = True
        self._hot_potato = False
        self._perception = "road"
        self._goal = NORMAL
        self._resume, self._resume_layers = self._newest_network()

    def _newest_network(self) -> tuple[Path | None, tuple[int, ...] | None]:
        folder = settings.networks_dir()
        if not folder.is_dir():
            return None, None
        files = sorted(folder.glob("gen_*.json"))
        if not files:
            return None, None
        loaded = load_network(files[-1])
        if loaded is None:
            return None, None
        return files[-1], loaded[2]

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
            self._adjust(-1)
        elif event.key in (pygame.K_RIGHT, pygame.K_d):
            self._adjust(1)
        elif event.key == pygame.K_g:
            self._add_random_maps()
        elif event.key in (pygame.K_RETURN, pygame.K_KP_ENTER):
            self._start()

    def _adjust(self, step: int) -> None:
        row = ROWS[self._selection]
        if row == "map":
            self._map_index = (self._map_index + step) % (len(self._game.tracks) + 1)
        elif row == "heat":
            self._heat = max(2, min(16, self._heat + step * 2))
            self._population = max(self._population, self._heat)
        elif row == "population":
            self._population = max(4, min(64, self._population + step * 8))
            self._heat = min(self._heat, self._population)
        elif row == "generations":
            self._generations = max(1, min(50, self._generations + step * 2))
        elif row == "seconds":
            self._seconds = max(10.0, min(60.0, self._seconds + step * 5.0))
        elif row == "powerups":
            self._powerups = not self._powerups
        elif row == "mode":
            self._hot_potato = not self._hot_potato
        elif row == "vision":
            self._perception = "powerups" if self._perception == "road" else "road"
        elif row == "goal":
            index = GOALS.index(self._goal)
            self._goal = GOALS[(index + step) % len(GOALS)]
        elif row == "resume":
            if self._resume is not None:
                self._resume, self._resume_layers = None, None
            else:
                self._resume, self._resume_layers = self._newest_network()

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
            ("SECONDS PER HEAT", f"{self._seconds:.0f}"),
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

    def _add_random_maps(self) -> None:
        from racing.world.generator import generate_track

        taken = sum(1 for track in self._game.tracks if track.name.startswith("Random Circuit"))
        for index in range(4):
            name = f"Random Circuit {taken + index + 1}"
            self._game.add_track(generate_track(name=name))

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
        if event.key == pygame.K_ESCAPE:
            self._game.last_trainer = self._trainer
            self._game.change_scene(TrainingResultsScene(self._game, self._trainer))
        elif event.key in (pygame.K_LEFT, pygame.K_a):
            self._speed = max(0, self._speed - 1)
        elif event.key in (pygame.K_RIGHT, pygame.K_d):
            self._speed = min(len(SPEEDS) - 1, self._speed + 1)
        elif event.key in (pygame.K_RETURN, pygame.K_KP_ENTER):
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


class TrainingResultsScene:
    def __init__(self, game: Game, trainer: Trainer) -> None:
        self._game = game
        self._trainer = trainer
        self._title = pygame.font.Font(None, 72)
        self._row = pygame.font.Font(None, 30)
        self._small = pygame.font.Font(None, 22)

    def handle_event(self, event: pygame.event.Event) -> None:
        if event.type != pygame.KEYDOWN:
            return
        if event.key == pygame.K_ESCAPE:
            from racing.scenes.setup import SetupScene

            self._game.change_scene(SetupScene(self._game))
        elif event.key == pygame.K_r:
            self._game.change_scene(TrainingSetupScene(self._game))
        elif event.key in (pygame.K_RETURN, pygame.K_KP_ENTER) and self._trainer.summaries:
            self._watch()

    def update(self, dt: float) -> None:
        return

    def draw(self, surface: pygame.Surface) -> None:
        surface.fill(settings.BACKGROUND)
        draw_centered(surface, "TRAINING DONE", self._title, 50, TEXT)
        best = self._trainer.summaries[-1] if self._trainer.summaries else None
        if best is None:
            draw_centered(surface, "no generations finished", self._row, 160, MUTED)
        else:
            draw_centered(
                surface,
                f"generation {best.number} on {best.track_name} ({best.goal})   "
                f"best {best.best_score:,.0f}   mean {best.mean_score:,.0f}",
                self._row,
                130,
                ACCENT,
            )
        top = 200
        for summary in self._trainer.summaries[-8:]:
            head = f"gen {summary.number:>2}  {summary.track_name[:18]:<18}"
            surface.blit(self._row.render(head, True, MUTED), (250, top))
            line = (
                f"best {summary.best_score:>9,.0f}   mean {summary.mean_score:>8,.0f}"
                f"   kills {summary.kills:>2}   lives lost {summary.lives_lost:>2}"
            )
            rendered = self._row.render(line, True, TEXT)
            surface.blit(rendered, (rendered.get_rect(right=1040, top=top)))
            top += 36
        totals = (
            f"this run: kills {sum(item.kills for item in self._trainer.summaries)}"
            f"   power-ups {sum(item.powerups for item in self._trainer.summaries)}"
            f"   lives lost {sum(item.lives_lost for item in self._trainer.summaries)}"
        )
        draw_centered(surface, totals, self._small, 168, MUTED)
        if self._trainer.saved_network_path is not None:
            draw_centered(
                surface,
                f"network saved to {self._trainer.saved_network_path.name}",
                self._small,
                surface.get_height() - 140,
                MUTED,
            )
        draw_centered(
            surface,
            "ENTER watch the champion and its network    R train again    ESC back",
            self._small,
            surface.get_height() - 70,
            MUTED,
        )

    def _watch(self) -> None:
        summary = self._trainer.summaries[-1]
        recording = {
            "track": summary.track_name,
            "fps": 30.0,
            "frames": summary.recording,
        }
        self._game.change_scene(
            ChampionPreviewScene(
                self._game,
                recording,
                title=f"GENERATION {summary.number}",
                score=summary.best_score,
                genome=summary.best_genome,
                layers=summary.layers,
            )
        )


def _score_formula(goal: Goal) -> str:
    parts = [f"distance x{goal.distance:g}"]
    if goal.front:
        parts.append(f"+ leading x{goal.front:g}/s")
    if goal.kill:
        parts.append(f"+ kills x{goal.kill:g}")
    if goal.life:
        parts.append(f"- lives lost x{goal.life:g}")
    if goal.survive:
        parts.append(f"+ lives held x{goal.survive:g}")
    if goal.close:
        parts.append(f"+ close x{goal.close:g}/s")
    if goal.powerup:
        parts.append(f"+ power-ups x{goal.powerup:g}")
    return "  ".join(parts)
