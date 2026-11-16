"""What a driver asks the car to do this tick.

Commands are requests, not facts: the physics layer may ignore or clamp them.
Kept in ``core`` so both the input layer and the physics layer can depend on it
without depending on each other.
"""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class Intent:
    """Normalised driver input; every value is in ``[-1, 1]``."""

    throttle: float = 0.0  # -1 brake/reverse .. +1 full throttle
    steer: float = 0.0  # -1 left .. +1 right

    @classmethod
    def neutral(cls) -> Intent:
        return cls()

    def clamped(self) -> Intent:
        return Intent(
            throttle=max(-1.0, min(1.0, self.throttle)),
            steer=max(-1.0, min(1.0, self.steer)),
        )
