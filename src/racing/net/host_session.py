"""Authoritative host: owns joins, input acceptance and snapshot publication."""

from __future__ import annotations

import socket
import time
from collections.abc import Iterator, Sequence
from typing import Any

from racing.config.tuning import RaceRules
from racing.core.intent import Intent
from racing.gameplay.race_types import RaceEntry
from racing.gameplay.series import Series
from racing.net import protocol, session_common
from racing.net.session_common import (
    MAX_DATAGRAMS_PER_FRAME,
    SNAPSHOT_PERIOD,
    Address,
    RemotePlayer,
)


class HostSession:
    """Authoritative server: owns joins, input acceptance and snapshots."""

    is_host = True

    def __init__(self, port: int, name: str = "HOST") -> None:
        self.name = name
        self._sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        self._sock.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        self._sock.bind(("", port))
        self._sock.setblocking(False)
        self.port = int(self._sock.getsockname()[1])
        self.players: list[RemotePlayer] = []
        self.started = False
        self._snapshot_seq = 0
        self._snapshot_timer = 0.0

    def poll_lobby(self) -> None:
        """Accept joins and answer pings while the host waits to start."""
        now = time.monotonic()
        for data, address in self._receive():
            try:
                kind, body = protocol.decode(data)
            except protocol.ProtocolError:
                continue
            if kind == protocol.PING:
                self._send(protocol.PONG, body, address)
            elif kind == protocol.HELLO:
                self._accept(address, now)
        self._drop_silent(now)

    def poll_inputs(self) -> dict[int, Intent]:
        """Drain datagrams; return the latest accepted intent per car."""
        now = time.monotonic()
        for data, address in self._receive():
            player = self._player_at(address)
            if player is None:
                continue  # unknown sender: no session, no action
            try:
                kind, body = protocol.decode(data)
            except protocol.ProtocolError:
                continue
            if kind == protocol.PING:
                self._send(protocol.PONG, body, address)
                player.last_heard = now
            elif kind == protocol.INPUT:
                try:
                    sequence, intent = protocol.read_input(body)
                except protocol.ProtocolError:
                    continue
                if sequence <= player.last_seq:
                    continue  # stale or reordered: the newer command already won
                player.last_seq = sequence
                player.intent = intent
                player.last_heard = now
        self._drop_silent(now)
        return {player.car_id: player.intent for player in self.players}

    def announce_start(
        self,
        track_name: str,
        entries: Sequence[RaceEntry],
        rules: RaceRules,
        series: Series | None = None,
        hot_potato: bool = False,
    ) -> None:
        self.started = True
        body = {
            "track": track_name,
            "entries": [{"label": entry.label, "palette": entry.palette} for entry in entries],
            "rules": {
                "laps_to_win": rules.laps_to_win,
                "lives": rules.lives,
                "countdown": rules.countdown,
                "respawn_delay": rules.respawn_delay,
                "offscreen_grace": rules.offscreen_grace,
                "finish_freeze": rules.finish_freeze,
            },
            "hot_potato": hot_potato,
            "series": None
            if series is None
            else {
                "best_of": series.best_of,
                "rounds": series.rounds,
                "wins": dict(series.wins),
            },
        }
        for player in self.players:
            self._send(protocol.START, body, player.address)

    def broadcast(self, snapshot: dict[str, Any], dt: float) -> None:
        self._snapshot_timer += dt
        if self._snapshot_timer < SNAPSHOT_PERIOD:
            return
        self._snapshot_timer = min(self._snapshot_timer - SNAPSHOT_PERIOD, SNAPSHOT_PERIOD)
        self._snapshot_seq += 1
        body = dict(snapshot)
        body["seq"] = self._snapshot_seq
        data = protocol.encode(protocol.SNAPSHOT, body)
        for player in list(self.players):
            self._send_bytes(data, player.address)

    def close(self) -> None:
        self._sock.close()

    def _accept(self, address: Address, now: float) -> None:
        if self.started:
            self._send(protocol.REJECT, {"reason": "race already started"}, address)
            return
        existing = self._player_at(address)
        if existing is not None:
            self._send(
                protocol.WELCOME,
                {"car_id": existing.car_id, "max_clients": protocol.MAX_CLIENTS},
                address,
            )
            existing.last_heard = now
            return
        car_id = self._free_car_id()
        if car_id is None:
            self._send(protocol.REJECT, {"reason": "server is full"}, address)
            return
        self.players.append(RemotePlayer(address=address, car_id=car_id, last_heard=now))
        self._send(
            protocol.WELCOME, {"car_id": car_id, "max_clients": protocol.MAX_CLIENTS}, address
        )

    def _free_car_id(self) -> int | None:
        used = {player.car_id for player in self.players}
        for car_id in range(1, protocol.MAX_CLIENTS + 1):
            if car_id not in used:
                return car_id
        return None

    def _player_at(self, address: Address) -> RemotePlayer | None:
        for player in self.players:
            if player.address == address:
                return player
        return None

    def _drop_silent(self, now: float) -> None:
        timeout = session_common.TIMEOUT
        self.players = [player for player in self.players if now - player.last_heard <= timeout]

    def _receive(self) -> Iterator[tuple[bytes, Address]]:
        for _ in range(MAX_DATAGRAMS_PER_FRAME):
            try:
                data, address = self._sock.recvfrom(protocol.MAX_PACKET + 1)
            except (BlockingIOError, OSError):
                return
            yield data, address

    def _send(self, kind: str, body: dict[str, Any], address: Address) -> None:
        self._send_bytes(protocol.encode(kind, body), address)

    def _send_bytes(self, data: bytes, address: Address) -> None:
        try:
            self._sock.sendto(data, address)
        except OSError:
            return  # a vanished peer must not break the host
