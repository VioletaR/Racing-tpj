"""Networking half of the race screen: host authority and client follow."""

from __future__ import annotations

from typing import TYPE_CHECKING

from racing.core.intent import Intent
from racing.net.client_session import ClientSession
from racing.net.host_session import HostSession
from racing.net.match import host_race, read_series, read_start, series_payload
from racing.render.effects import Effects
from racing.render.renderer import Renderer

if TYPE_CHECKING:
    from racing.gameplay.race import Race

LOST_GRACE = 2.5  # seconds of silence before a client gives up on the host


class RaceNetworkMixin:
    """Host/client plumbing and match resets shared with the race scene."""

    @property
    def _is_host(self) -> bool:
        return isinstance(self._session, HostSession)

    @property
    def _is_client(self) -> bool:
        return isinstance(self._session, ClientSession)

    def _advance(self, dt: float, intents: dict[int, Intent]) -> bool:
        """Advance the race; return False when the scene changed underneath us."""
        if isinstance(self._session, HostSession):
            self._update_host(dt, intents)
        elif self._is_client:
            return self._update_client(dt, next(iter(intents.values()), None))
        else:
            self._race.update(dt, intents)
        return True

    def _update_host(self, dt: float, intents: dict[int, Intent]) -> None:
        intents.update(self._session.poll_inputs())
        self._race.update(dt, intents)
        # The series score changes when a round is won, not when the next one is
        # announced; carrying it in every snapshot keeps clients current.
        snapshot = self._race.snapshot()
        snapshot["series"] = series_payload(self._game.series)
        self._session.broadcast(snapshot, dt)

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

    def _leave(self) -> None:
        self._game.close_network()
        from racing.scenes.setup import SetupScene

        self._game.change_scene(SetupScene(self._game))
