"""A duck-typed Game for entry-building tests (no pygame window needed)."""

from __future__ import annotations

from racing.ai.network import LAYERS
from racing.controls.lineup import Lineup


class StubGame:
    def __init__(self, track, bots: int = 0, network=None) -> None:
        self.track = track
        self.bots = bots
        self.lineup = Lineup()
        self.network = network

    def newest_network(self):
        if self.network is None:
            return None
        return self.network, LAYERS
