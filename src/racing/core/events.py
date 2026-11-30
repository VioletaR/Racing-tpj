"""Game facts published by the rules layer and consumed once per frame.

Commands (what a player asks for) are handled by the input layer; events here are
things that already happened. Payloads are frozen and carry values, never live
objects, so they are safe to log, queue and assert on.
"""

from collections import deque
from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class Event:
    """Base class for gameplay facts."""


@dataclass(frozen=True, slots=True)
class LapCompleted(Event):
    car_id: int
    lap: int
    race_time: float


@dataclass(frozen=True, slots=True)
class CarCrashed(Event):
    car_id: int
    reason: str = "off-table"
    by_car_id: int | None = None  # set when another car caused it


@dataclass(frozen=True, slots=True)
class CarEliminated(Event):
    car_id: int
    by_car_id: int | None = None


@dataclass(frozen=True, slots=True)
class CarRespawned(Event):
    car_id: int


@dataclass(frozen=True, slots=True)
class PowerUpCollected(Event):
    car_id: int
    kind: str


@dataclass(frozen=True, slots=True)
class ShieldBlocked(Event):
    car_id: int


@dataclass(frozen=True, slots=True)
class CarBombed(Event):
    car_id: int
    by_car_id: int


@dataclass(frozen=True, slots=True)
class RaceFinished(Event):
    ranking: tuple[int, ...]
    race_time: float


class EventBus:
    """FIFO queue: publishers never run handlers, so participants stay decoupled."""

    def __init__(self) -> None:
        self._queue: deque[Event] = deque()

    def publish(self, event: Event) -> None:
        self._queue.append(event)

    def drain(self) -> list[Event]:
        """Return and clear every pending event; the consumer decides the phase."""
        events = list(self._queue)
        self._queue.clear()
        return events

    def __len__(self) -> int:
        return len(self._queue)
