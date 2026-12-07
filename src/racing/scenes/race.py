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

from racing.ai.driver import NeuralDriver
from racing.ai.network import Network
from racing.ai.track_field import RoadField
from racing.config.tuning import CarTuning, RaceRules
from racing.controls.commands import MENU, Command, event_command
from racing.controls.keyboard import KeyboardBrain
from racing.core.events import (
    CarBombed,
    CarCrashed,
    CarEliminated,
    EventBus,
    LapCompleted,
    PowerUpCollected,
    RaceFinished,
    ShieldBlocked,
)
from racing.core.intent import Intent
from racing.entities.brain import Brain
from racing.entities.brain import Brain as DriverBrain
from racing.entities.car import RESPAWNING
from racing.gameplay.race import COUNTDOWN, RACING, Race, RaceEntry
from racing.net.match import host_race, read_series, read_start, series_payload
from racing.net.session import ClientSession, HostSession
from racing.render.effects import Effects
from racing.render.hud import Hud
from racing.render.renderer import Renderer
from racing.scenes.base import draw_centered, draw_dim

if TYPE_CHECKING:
    from racing.app import Game

MESSAGE_TTL = 2.2
PALETTES = ("blue", "green", "orange", "white")
BOT_PREFIX = "BOT"


def build_local_entries(game: Game) -> list[RaceEntry]:
    """Player slots plus however many trained bots fit on the grid."""
    active = game.lineup.enabled_indices()
    entries = [
        RaceEntry(label=f"P{slot + 1}", palette=PALETTES[order % len(PALETTES)])
        for order, slot in enumerate(active)
    ]
    trained = game.bots_network()
    if trained is None:
        return entries
    room = len(game.track.spawns) - len(entries)
    for index in range(min(game.bots, max(0, room))):
        entries.append(
            RaceEntry(
                label=f"{BOT_PREFIX}{index + 1}",
                palette=PALETTES[(len(active) + index) % len(PALETTES)],
            )
        )
    return entries


def bot_brains(race: Race, genome: list[float], layers: tuple[int, ...]) -> dict[int, NeuralDriver]:
    """One trained network driving every car labelled BOT."""
    field = RoadField(race.track)
    network = Network(genome, layers)
    return {
        car.car_id: NeuralDriver(network, car, race.track, field, race.powerups)
        for car in race.cars
        if car.label.startswith(BOT_PREFIX)
    }


LOST_GRACE = 2.5  # seconds of silence before a client gives up on the host


class RaceScene:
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

    @property
    def _is_host(self) -> bool:
        return isinstance(self._session, HostSession)

    @property
    def _is_client(self) -> bool:
        return isinstance(self._session, ClientSession)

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
        if isinstance(self._session, HostSession):
            intents.update(self._session.poll_inputs())
            self._race.update(dt, intents)
            # The series score changes when a round is won, not when the next one is
            # announced; carrying it in every snapshot keeps clients current.
            snapshot = self._race.snapshot()
            snapshot["series"] = series_payload(self._game.series)
            self._session.broadcast(snapshot, dt)
        elif self._is_client:
            if not self._update_client(dt, next(iter(intents.values()), None)):
                return
        else:
            self._race.update(dt, intents)

        self._effects.update(dt, self._race.cars)
        self._renderer.tick(dt)
        self._update_sound()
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

    def _update_sound(self) -> None:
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
        audio.engine(abs(leader.body.forward_speed) / leader.tuning.max_speed)

    def _update_client(self, dt: float, intent: Intent | None) -> bool:
        """Follow the host; return False when the scene changed underneath us."""
        client = self._session
        assert isinstance(client, ClientSession)
        client.keepalive(dt)
        client.poll()
        payload = client.take_start()
        if payload is not None:
            race = read_start(self._game, payload)
            if race is not None:
                self._reset_match(race)
        if client.snapshot is not None and "series" in client.snapshot:
            self._game.series = read_series(client.snapshot)
        if client.snapshot is not None:
            self._race.apply_snapshot(client.snapshot, dt)
            self._spawn_explosions()
        if intent is not None:
            client.send_input(intent, dt)
        if client.is_lost:
            self._lost_for += dt
            if self._lost_for >= LOST_GRACE:
                self._leave()
                return False
        return True

    def draw(self, surface: pygame.Surface) -> None:
        self._renderer.draw(surface, self._race, self._effects, self._game.debug)
        self._hud.draw(surface, self._race, self._rules, self._messages, self._hud_note())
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
        if isinstance(self._session, ClientSession) and self._session.is_lost:
            draw_dim(surface, 150)
            font = pygame.font.Font(None, 90)
            draw_centered(
                surface, "CONNECTION LOST", font, surface.get_height() // 2, (232, 96, 96)
            )

    def _hud_note(self) -> str | None:
        note = self._hud_mode_note()
        if self._game.audio.muted:
            return f"{note}   MUTED (F2)" if note else "MUTED (F2)"
        return note

    def _hud_mode_note(self) -> str | None:
        mode = "HOT POTATO" if self._race.hot_potato else None
        if self._is_host:
            host = self._session
            assert isinstance(host, HostSession)
            note = f"NETWORK  {len(host.players) + 1} PLAYERS"
            series = self._game.series
            if series is not None:
                note = f"{note}   BEST OF {series.best_of}"
            return f"{note}   {mode}" if mode else note
        if self._is_client:
            client = self._session
            assert isinstance(client, ClientSession)
            note = f"NETWORK  PING {client.rtt * 1000:.0f} ms"
            return f"{note}   {mode}" if mode else note
        series = self._game.series
        if series is None:
            return mode
        note = f"BEST OF {series.best_of}   ROUND {series.rounds + 1}"
        return f"{note}   {mode}" if mode else note

    def _restart_race(self) -> None:
        race = host_race(self._game, self._track, list(self._entries), self._rules)
        self._reset_match(race)

    def _reset_match(self, race: Race) -> None:
        """Adopt a freshly built race (host restart or client START)."""
        self._race = race
        self._rules = race.rules
        self._bus = race.bus
        self._entries = list(race.entries)
        self._track = race.track
        self._renderer = Renderer(race, self._game.track_surface)
        self._effects = Effects()
        self._messages = []
        self._finish_timer = 0.0
        self._awaiting_start = True
        self._recorded = False
        self._lost_for = 0.0
        self._last_states = {car.car_id: car.state for car in race.cars}
        if self._is_client:
            client = self._session
            assert isinstance(client, ClientSession)
            client.snapshot = None

    def _spawn_explosions(self) -> None:
        """Clients have no events: a car switching to respawning is the explosion."""
        for car in self._race.cars:
            if car.state == RESPAWNING and self._last_states.get(car.car_id) != RESPAWNING:
                self._effects.explode(car.position)
            self._last_states[car.car_id] = car.state

    def _to_results(self) -> None:
        from racing.scenes.results import ResultsScene

        self._game.change_scene(ResultsScene(self._game, self._race))

    def _leave(self) -> None:
        self._game.close_network()
        from racing.scenes.setup import SetupScene

        self._game.change_scene(SetupScene(self._game))

    def _consume_events(self) -> None:
        audio = self._game.audio
        for event in self._bus.drain():
            if isinstance(event, LapCompleted):
                audio.play("lap", 0.65)
                self._notify(f"{self._label(event.car_id)}  LAP {event.lap}")
            elif isinstance(event, CarCrashed):
                car = self._race.car(event.car_id)
                audio.crash(event.reason)
                if event.reason in ("bomb", "hot-potato"):
                    self._effects.explode(car.position)
                what = {
                    "off-screen": "LEFT THE SCREEN",
                    "bomb": "BOMBED",
                    "hot-potato": "EXPLODED",
                }.get(event.reason, "CRASHED")
                self._notify(f"{car.label}  {what}")
            elif isinstance(event, PowerUpCollected):
                audio.pickup(event.kind)
                self._notify(f"{self._label(event.car_id)}  {event.kind.upper()}")
            elif isinstance(event, ShieldBlocked):
                audio.play("pickup_shield", 0.7)
                self._notify(f"{self._label(event.car_id)}  SHIELD BLOCKED")
            elif isinstance(event, CarBombed):
                audio.play("explosion", 0.85)
                self._notify(f"{self._label(event.car_id)}  BOMBED")
            elif isinstance(event, CarEliminated):
                audio.play("explosion", 0.8)
                self._notify(f"{self._label(event.car_id)}  ELIMINATED")
            elif isinstance(event, RaceFinished) and event.ranking:
                audio.play("finish", 0.85)
                audio.stop_engine()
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
