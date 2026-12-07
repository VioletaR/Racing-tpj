"""Snapshot codec: the compact replicated state of a race.

The host publishes this dictionary 20 times a second; a client replica adopts it
and eases the visible motion. Kept separate from the rules so the wire format
can be read and tested on its own.
"""

from __future__ import annotations

import math
from collections.abc import Mapping

from racing.core.vec2 import Vec2, wrap_angle
from racing.gameplay.race_types import PHASES


class RaceSnapshotMixin:
    """Snapshot serialisation and replication for :class:`~racing.gameplay.race.Race`."""

    def snapshot(self) -> dict[str, object]:
        """Compact authoritative state for one SNAPSHOT datagram.

        Car rows are positional to keep packets small: every byte is per-car,
        per-snapshot, and snapshots go out 20 times a second.
        """
        return {
            "phase": self.phase.state,
            "phase_time": round(self.phase_time, 4),
            "elapsed": round(self.elapsed, 3),
            "powerups": self.powerups.snapshot(),
            "cars": [
                (
                    round(car.position.x, 1),
                    round(car.position.y, 1),
                    round(car.body.heading, 3),
                    round(car.body.velocity.x, 1),
                    round(car.body.velocity.y, 1),
                    car.laps,
                    car.lives,
                    round(car.progress, 1),
                    car.state,
                    car.finished_at,
                    round(car.boost_timer, 2),
                    round(car.slow_timer, 2),
                    round(car.shield_timer, 2),
                    round(car.ghost_timer, 2),
                )
                for car in self.cars
            ],
        }

    def apply_snapshot(
        self, snapshot: Mapping[str, object], dt: float, smoothing: float = 20.0
    ) -> None:
        """Client replica: adopt the host's state, easing the visible motion.

        The host is authoritative; this object never simulates on the client.
        Positions are blended towards the latest snapshot so 20 Hz updates look
        continuous at 60 fps.
        """
        phase = snapshot.get("phase")
        if isinstance(phase, str) and phase in PHASES:
            self.phase.change(phase)
        self.phase_time = _float(snapshot.get("phase_time"), self.phase_time)
        self.elapsed = _float(snapshot.get("elapsed"), self.elapsed)
        rows = snapshot.get("cars")
        if not isinstance(rows, list):
            return
        blend = 1.0 - math.exp(-smoothing * dt)
        for car, row in zip(self.cars, rows, strict=False):
            if not isinstance(row, tuple | list) or len(row) != 14:
                continue
            try:
                (
                    x,
                    y,
                    heading,
                    vx,
                    vy,
                    laps,
                    lives,
                    progress,
                    state,
                    finished_at,
                    boost,
                    slow,
                    shield,
                    ghost,
                ) = row
                target = Vec2(float(x), float(y))
                car.body.position = car.body.position + (target - car.body.position) * blend
                car.body.heading += wrap_angle(float(heading) - car.body.heading) * blend
                car.body.velocity = Vec2(float(vx), float(vy))
                car.laps = int(laps)
                car.lives = int(lives)
                car.progress = float(progress)
                car.last_distance = car.progress % self.track.length
                car.finished_at = None if finished_at is None else float(finished_at)
                car.boost_timer = float(boost)
                car.slow_timer = float(slow)
                car.shield_timer = float(shield)
                car.ghost_timer = float(ghost)
                car.speed_factor = 1.0
                if isinstance(state, str):
                    car.restore_state(state)
            except (TypeError, ValueError):
                continue
        powerups = snapshot.get("powerups")
        if isinstance(powerups, dict):
            self.powerups.apply_snapshot(powerups)
        self._update_focus()
        self.camera.update(self.camera_focus(), self.track.width_px, self.track.height_px, dt)


def _float(value: object, fallback: float) -> float:
    if isinstance(value, int | float) and not isinstance(value, bool):
        return float(value)
    return fallback
