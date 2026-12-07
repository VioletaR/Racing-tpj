"""Presentation half of the race screen: drawing, HUD notes and feedback."""

from __future__ import annotations

import pygame

from racing.core.events import (
    CarBombed,
    CarCrashed,
    CarEliminated,
    LapCompleted,
    PowerUpCollected,
    RaceFinished,
    ShieldBlocked,
)
from racing.entities.car import RESPAWNING
from racing.net.client_session import ClientSession
from racing.net.host_session import HostSession
from racing.scenes.base import draw_centered, draw_dim

MESSAGE_TTL = 2.2


class RacePresentationMixin:
    """Draws the race and its HUD, narrates events and owns the pause overlay."""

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

    def _spawn_explosions(self) -> None:
        """Clients have no events: a car switching to respawning is the explosion."""
        for car in self._race.cars:
            if car.state == RESPAWNING and self._last_states.get(car.car_id) != RESPAWNING:
                self._effects.explode(car.position)
            self._last_states[car.car_id] = car.state

    def _to_results(self) -> None:
        from racing.scenes.results import ResultsScene

        self._game.change_scene(ResultsScene(self._game, self._race))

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
