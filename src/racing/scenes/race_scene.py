"""Race screen: turn input into intents, advance the rules, draw, repeat.

Three modes share the same presentation:

* local      — this process simulates everything;
* host       — it simulates, accepts remote input commands and broadcasts snapshots;
* client     — it sends input commands and adopts the host's snapshots instead of simulating.
"""

from __future__ import annotations

import math
from typing import TYPE_CHECKING

import pygame

from racing.config.tuning import CarTuning, RaceRules
from racing.controls.commands import MENU, Command, event_command
from racing.controls.keyboard import KeyboardBrain
from racing.core.events import EventBus
from racing.entities.brain import Brain
from racing.entities.brain import Brain as DriverBrain
from racing.gameplay.race import Race
from racing.gameplay.race_types import COUNTDOWN, RACING
from racing.render.effects import Effects
from racing.render.hud import Hud
from racing.render.renderer import Renderer
from racing.scenes.race_entries import bot_brains, build_local_entries
from racing.scenes.race_networking import RaceNetworkMixin
from racing.scenes.race_presentation import RacePresentationMixin

if TYPE_CHECKING:
    from racing.app import Game
    from racing.net.client_session import ClientSession
    from racing.net.host_session import HostSession


class RaceScene(RacePresentationMixin, RaceNetworkMixin):
    def __init__(
        self,
        game: Game,
        race: Race | None = None,
        session: HostSession | ClientSession | None = None,
    ) -> None:
        self._game = game
        self._race = race or self._build_race()
        self._session = session if session is not None else game.net_session
        self._rules = self._race.rules
        self._bus = self._race.bus
        self._entries = list(self._race.entries)
        self._track = self._race.track
        self._renderer = Renderer(self._race, game.track_surface)
        self._hud = Hud()
        self._effects = Effects()
        self._brains = self._make_brains()
        self._messages: list[tuple[str, float]] = []
        self._paused = False
        self._finish_timer = 0.0
        self._awaiting_start = True
        self._countdown_tick = 4
        self._recorded = False
        self._lost_for = 0.0
        self._last_states: dict[int, str] = {car.car_id: car.state for car in self._race.cars}

    def _build_race(self) -> Race:
        entries = build_local_entries(self._game)
        race = Race(
            self._game.track,
            RaceRules(),
            CarTuning(),
            EventBus(),
            self._game.screen.get_width(),
            self._game.screen.get_height(),
            entries,
        )
        race.hot_potato = self._game.hot_potato
        return race

    def _make_brains(self) -> dict[int, Brain]:
        active = self._game.lineup.enabled_indices()
        slot = active[0] if active else 0
        scheme = self._game.lineup.slots[slot].scheme
        if self._session is None:
            brains: dict[int, DriverBrain] = {
                order: KeyboardBrain(self._game.lineup.slots[active[order]].scheme)
                for order in range(len(active))
            }
        elif self._session.is_host:
            brains = {0: KeyboardBrain(scheme)}
        else:
            brains = {int(self._session.car_id or 0): KeyboardBrain(scheme)}
        trained = self._game.bots_network()
        if trained is not None:
            genome, layers = trained
            bots = bot_brains(self._race, genome, layers)
            for car_id, driver in bots.items():
                brains.setdefault(car_id, driver)
        return brains

    def handle_event(self, event: pygame.event.Event) -> None:
        if event.type == pygame.KEYDOWN and event.key == pygame.K_m:
            self._game.audio.toggle_mute()
            return
        command = event_command(event, MENU)
        if command is Command.QUIT:
            self._leave()
            return
        if self._is_host:
            # the host owns the race: R restarts it and the clients follow the START
            if command is Command.RESTART and not self._race.is_over:
                self._restart_race()
            return
        if self._is_client:
            return  # clients follow the host; ESC is the only local command
        if command is Command.PAUSE:
            self._paused = not self._paused
            if self._paused:
                self._game.audio.stop_engine()
            else:
                self._game.audio.play("ui_select", 0.5)
        elif command is Command.RESTART:
            self._game.change_scene(RaceScene(self._game))

    def update(self, dt: float) -> None:
        if self._paused:
            self._game.audio.stop_engine()
            return
        intents = {car_id: brain.control() for car_id, brain in self._brains.items()}
        if not self._advance(dt, intents):
            return

        self._effects.update(dt, self._race.cars)
        self._renderer.tick(dt)
        self._update_sound(dt)
        if self._awaiting_start and self._race.phase_name == RACING:
            self._awaiting_start = False
            self._game.audio.play("go", 0.8)
            self._notify("GO!")
        self._consume_events()
        self._expire_messages(dt)
        if self._race.is_over:
            self._finish_timer += dt
            if self._finish_timer >= self._rules.finish_freeze:
                self._to_results()

    def _update_sound(self, dt: float) -> None:
        audio = self._game.audio
        if self._race.is_over:
            audio.stop_engine()
            return
        if self._race.phase_name == COUNTDOWN:
            tick = math.ceil(self._race.countdown_remaining)
            if tick != self._countdown_tick and 0 < tick <= 3:
                self._countdown_tick = tick
                audio.play("countdown", 0.7)
        leader = self._race.leader()
        if leader is None:
            audio.stop_engine()
            return
        audio.engine(abs(leader.body.forward_speed) / leader.tuning.max_speed, dt)
