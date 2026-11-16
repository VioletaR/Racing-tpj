"""Race screen: turn input into intents, advance the rules, draw, repeat."""

from __future__ import annotations

from typing import TYPE_CHECKING

import pygame

from racing.config.tuning import CarTuning, RaceRules
from racing.controls.commands import MENU, Command, event_command
from racing.controls.keyboard import KeyboardBrain
from racing.core.events import (
    CarCrashed,
    CarEliminated,
    EventBus,
    LapCompleted,
    RaceFinished,
)
from racing.entities.brain import Brain
from racing.gameplay.race import RACING, Race, RaceEntry
from racing.render.effects import Effects
from racing.render.hud import Hud
from racing.render.renderer import Renderer
from racing.scenes.base import draw_centered, draw_dim

if TYPE_CHECKING:
    from racing.app import Game

MESSAGE_TTL = 2.2
PALETTES = ("blue", "green", "orange", "white")


class RaceScene:
    def __init__(self, game: Game) -> None:
        self._game = game
        self._rules = RaceRules()
        self._bus = EventBus()
        active = game.lineup.enabled_indices()
        self._entries = [
            RaceEntry(label=f"P{slot + 1}", palette=PALETTES[order % len(PALETTES)])
            for order, slot in enumerate(active)
        ]
        self._race = Race(
            game.track,
            self._rules,
            CarTuning(),
            self._bus,
            game.screen.get_width(),
            game.screen.get_height(),
            self._entries,
        )
        self._renderer = Renderer(self._race, game.track_surface)
        self._hud = Hud()
        self._effects = Effects()
        self._brains: dict[int, Brain] = {
            order: KeyboardBrain(game.lineup.slots[slot].scheme)
            for order, slot in enumerate(active)
        }
        self._messages: list[tuple[str, float]] = []
        self._paused = False
        self._finish_timer = 0.0
        self._awaiting_start = True
        self._recorded = False

    def handle_event(self, event: pygame.event.Event) -> None:
        command = event_command(event, MENU)
        if command is Command.QUIT:
            from racing.scenes.setup import SetupScene

            self._game.change_scene(SetupScene(self._game))
        elif command is Command.PAUSE:
            self._paused = not self._paused
        elif command is Command.RESTART:
            self._game.change_scene(RaceScene(self._game))

    def update(self, dt: float) -> None:
        if self._paused:
            return
        intents = {car_id: brain.control() for car_id, brain in self._brains.items()}
        self._race.update(dt, intents)
        self._effects.update(dt, self._race.cars)
        if self._awaiting_start and self._race.phase_name == RACING:
            self._awaiting_start = False
            self._notify("GO!")
        self._consume_events()
        self._expire_messages(dt)
        if self._race.is_over:
            self._finish_timer += dt
            if self._finish_timer >= self._rules.finish_freeze:
                from racing.scenes.results import ResultsScene

                self._game.change_scene(ResultsScene(self._game, self._race))

    def draw(self, surface: pygame.Surface) -> None:
        self._renderer.draw(surface, self._race, self._effects, self._game.debug)
        self._hud.draw(surface, self._race, self._rules, self._messages, self._series_note())
        if self._paused:
            draw_dim(surface, 170)
            font = pygame.font.Font(None, 110)
            draw_centered(surface, "PAUSED", font, surface.get_height() // 2 - 20, (238, 238, 238))
            hint = pygame.font.Font(None, 30)
            draw_centered(
                surface,
                "P to resume — R to restart",
                hint,
                surface.get_height() // 2 + 50,
                (180, 180, 190),
            )

    def _series_note(self) -> str | None:
        series = self._game.series
        if series is None:
            return None
        return f"BEST OF {series.best_of}   ROUND {series.rounds + 1}"

    def _consume_events(self) -> None:
        for event in self._bus.drain():
            if isinstance(event, LapCompleted):
                self._notify(f"{self._label(event.car_id)}  LAP {event.lap}")
            elif isinstance(event, CarCrashed):
                what = "LEFT THE SCREEN" if event.reason == "off-screen" else "CRASHED"
                self._notify(f"{self._label(event.car_id)}  {what}")
            elif isinstance(event, CarEliminated):
                self._notify(f"{self._label(event.car_id)}  ELIMINATED")
            elif isinstance(event, RaceFinished) and event.ranking:
                winner = self._race.entries[event.ranking[0]].label
                if self._game.series is not None and not self._recorded:
                    self._game.series.record_win(winner)
                    self._recorded = True
                self._notify(f"{winner}  WINS")

    def _label(self, car_id: int) -> str:
        return self._race.car(car_id).label

    def _notify(self, text: str) -> None:
        self._messages.append((text, MESSAGE_TTL))

    def _expire_messages(self, dt: float) -> None:
        self._messages = [(text, ttl - dt) for text, ttl in self._messages if ttl - dt > 0.0]
