"""Client proposals: join, keepalive, input commands and snapshot adoption."""

from __future__ import annotations

import socket
import time
from typing import Any

from racing.core.intent import Intent
from racing.net import protocol
from racing.net.session_common import (
    CONNECT_TIMEOUT,
    INPUT_PERIOD,
    LOST_AFTER,
    MAX_DATAGRAMS_PER_FRAME,
    PING_PERIOD,
)


class ClientSession:
    """Client side: proposes inputs and follows the host's snapshots."""

    is_host = False

    def __init__(self, host: str, port: int, name: str = "CLIENT") -> None:
        self.name = name
        self.address = (host, port)
        self._sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        self._sock.setblocking(False)
        self._sock.connect(self.address)
        self.car_id: int | None = None
        self.started = False
        self.start_payload: dict[str, Any] | None = None
        self.snapshot: dict[str, Any] | None = None
        self.starts = 0  # how many races this client has been told to build
        self.rejected = ""
        self.rtt = 0.0
        self._seq = 0
        self._input_timer = 0.0
        self._ping_timer = 0.0
        self._hello_timer = 0.0
        self._opened = time.monotonic()
        self._last_packet = self._opened
        self._send(protocol.HELLO, {"name": name})

    @property
    def connected(self) -> bool:
        return self.car_id is not None

    @property
    def is_lost(self) -> bool:
        return time.monotonic() - self._last_packet > LOST_AFTER

    @property
    def timed_out(self) -> bool:
        return not self.connected and time.monotonic() - self._opened > CONNECT_TIMEOUT

    def poll(self) -> None:
        for _ in range(MAX_DATAGRAMS_PER_FRAME):
            try:
                data = self._sock.recv(protocol.MAX_PACKET + 1)
            except (BlockingIOError, OSError):
                return
            try:
                kind, body = protocol.decode(data)
            except protocol.ProtocolError:
                continue
            self._last_packet = time.monotonic()
            if kind == protocol.WELCOME:
                car_id = body.get("car_id")
                if isinstance(car_id, int):
                    self.car_id = car_id
            elif kind == protocol.START:
                self.start_payload = body
                self.starts += 1
                self.started = True
            elif kind == protocol.SNAPSHOT:
                self.snapshot = body
            elif kind == protocol.PONG:
                stamp = body.get("t")
                if isinstance(stamp, int | float):
                    self.rtt = max(0.0, time.monotonic() - float(stamp))
            elif kind == protocol.REJECT:
                self.rejected = str(body.get("reason", "rejected"))

    def take_start(self) -> dict[str, Any] | None:
        """Claim the pending START payload; the caller becomes responsible for it."""
        payload, self.start_payload = self.start_payload, None
        return payload

    def keepalive(self, dt: float) -> None:
        """Resend joins and pings so a lost datagram does not stall the session."""
        self._hello_timer += dt
        if not self.connected and self._hello_timer >= 1.0:
            self._hello_timer = 0.0
            self._send(protocol.HELLO, {"name": self.name})
        self._ping_timer += dt
        if self.connected and self._ping_timer >= PING_PERIOD:
            self._ping_timer = 0.0
            self._send(protocol.PING, {"t": time.monotonic()})

    def send_input(self, intent: Intent, dt: float) -> None:
        self._input_timer += dt
        if self._input_timer < INPUT_PERIOD:
            return
        self._input_timer = min(self._input_timer - INPUT_PERIOD, INPUT_PERIOD)
        if self.car_id is None:
            return
        self._seq += 1
        self._send(
            protocol.INPUT,
            {
                "seq": self._seq,
                "throttle": round(intent.throttle, 3),
                "steer": round(intent.steer, 3),
            },
        )

    def close(self) -> None:
        self._sock.close()

    def _send(self, kind: str, body: dict[str, Any]) -> None:
        try:
            self._sock.send(protocol.encode(kind, body))
        except OSError:
            return  # the host is gone; the lost-connection check reports it
