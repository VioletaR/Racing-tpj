"""Best-of-N series: wins per player, champion, and which map comes next.

The series is plain data so the setup, race and results screens can share it
without knowing about each other. Maps are drawn at random but never twice in a
row, which keeps a short series varied without repeats.
"""

from __future__ import annotations

import random
from collections.abc import Sequence
from dataclasses import dataclass, field

SERIES_LENGTHS = (1, 3, 5)


@dataclass(slots=True)
class Series:
    best_of: int
    wins: dict[str, int] = field(default_factory=dict)
    rounds: int = 0
    last_map: str | None = None

    def __post_init__(self) -> None:
        if self.best_of not in SERIES_LENGTHS:
            raise ValueError(f"best_of must be one of {SERIES_LENGTHS}")

    @property
    def target(self) -> int:
        """Wins needed to take the series (2 for best of 3, 3 for best of 5)."""
        return self.best_of // 2 + 1

    def record_win(self, label: str) -> None:
        self.wins[label] = self.wins.get(label, 0) + 1
        self.rounds += 1

    def champion(self) -> str | None:
        for label, wins in self.wins.items():
            if wins >= self.target:
                return label
        return None

    @property
    def decided(self) -> bool:
        return self.champion() is not None

    def score(self, labels: Sequence[str]) -> list[tuple[str, int]]:
        return [(label, self.wins.get(label, 0)) for label in labels]


def cycle_length(current: int, step: int = 1) -> int:
    """Next series length in the single/best-of-3/best-of-5 cycle."""
    index = SERIES_LENGTHS.index(current) if current in SERIES_LENGTHS else 0
    return SERIES_LENGTHS[(index + step) % len(SERIES_LENGTHS)]


def choose_map(names: Sequence[str], last: str | None, rng: random.Random) -> int:
    """Index of the next map: random, but not the one just played."""
    if not names:
        raise ValueError("no maps to choose from")
    options = [index for index, name in enumerate(names) if name != last]
    return rng.choice(options or list(range(len(names))))
