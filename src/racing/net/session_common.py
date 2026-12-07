"""Shared session state and timing budgets for the UDP host/client pair."""

from __future__ import annotations

from dataclasses import dataclass, field

from racing.core.intent import Intent

SNAPSHOT_PERIOD = 1 / 20  # 20 snapshots/s while the host simulates at 60 Hz
INPUT_PERIOD = 1 / 30  # send an input command 30 times per second
PING_PERIOD = 1.0
TIMEOUT = 8.0  # seconds of silence before the host drops a client
LOST_AFTER = 3.0  # seconds without a packet before a client calls it lost
CONNECT_TIMEOUT = 5.0
MAX_DATAGRAMS_PER_FRAME = 32

Address = tuple[str, int]


def _default_intent() -> Intent:
    return Intent(0.0, 0.0)


@dataclass(slots=True)
class RemotePlayer:
    address: Address
    car_id: int
    intent: Intent = field(default_factory=_default_intent)
    last_seq: int = -1
    last_heard: float = 0.0
