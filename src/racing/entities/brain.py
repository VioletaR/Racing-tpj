"""What produces an :class:`Intent` for a car.

Player input and (later) an AI driver implement the same protocol, so the rules
layer never branches on *who* is driving.
"""

from __future__ import annotations

from typing import Protocol, runtime_checkable

from racing.core.intent import Intent


@runtime_checkable
class Brain(Protocol):
    def control(self) -> Intent: ...
