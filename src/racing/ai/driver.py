"""A Brain that drives from speed, rotation, five probes — and optionally power-ups.

"Rotation" is the car's heading relative to the racing line's tangent, which is
the part of its rotation that matters; the raw world heading would just make
the network memorise the map. The five probes are rangefinder distances at
-52°, -26°, 0°, +26° and +52° ahead.

A network with the wider layout also senses what the road alone cannot show:
the nearest ready pickup (angle, distance), the nearest sticky puddle (angle,
distance) and its own remaining boost/shield/ghost timers. Those extra senses
are what make "go hunting" or "play safe" coachable.
"""

from __future__ import annotations

import math

from racing.ai.network import INPUTS, INPUTS_POWERUPS, Network
from racing.ai.track_field import RoadField
from racing.core.intent import Intent
from racing.core.vec2 import Vec2, wrap_angle
from racing.entities.car import Car
from racing.gameplay.powerups import PowerUps
from racing.world.track import Track

POWERUP_RANGE = 420.0  # px a pickup or puddle is sensed from


class NeuralDriver:
    """One car's controller: inputs -> network -> four control outputs."""

    def __init__(
        self,
        network: Network,
        car: Car,
        track: Track,
        field: RoadField,
        powerups: PowerUps | None = None,
    ) -> None:
        self.network = network
        self.car = car
        self.track = track
        self.field = field
        self.powerups = powerups

    def control(self) -> Intent:
        accelerate, brake, left, right = self.network.activate(self.inputs())
        throttle = max(-1.0, min(1.0, accelerate - brake))
        steer = max(-1.0, min(1.0, right - left))
        return Intent(throttle=throttle, steer=steer)

    def inputs(self) -> list[float]:
        car = self.car
        speed = min(1.0, abs(car.body.forward_speed) / car.tuning.max_speed)
        _, tangent = self.track.point_at(car.last_distance)
        rotation = wrap_angle(car.body.heading - tangent) / math.pi
        senses = [speed, rotation, *self.field.probes(car.position, car.body.heading)]
        if self.network.layers[0] <= INPUTS:
            return senses
        return senses + self._powerup_senses()

    def _powerup_senses(self) -> list[float]:
        powerups = self.powerups
        if powerups is None:
            return [0.0] * (INPUTS_POWERUPS - INPUTS)
        car = self.car
        heading = car.body.heading
        ready = [zone.position for zone in powerups.zones if zone.cooldown <= 0.0]
        puddles = [puddle.position for puddle in powerups.puddles]
        tuning = powerups.tuning
        return [
            *self._nearest(car.position, heading, ready),
            *self._nearest(car.position, heading, puddles),
            min(1.0, car.boost_timer / max(0.01, tuning.boost_duration)),
            min(1.0, car.shield_timer / max(0.01, tuning.shield_duration)),
            min(1.0, car.ghost_timer / max(0.01, tuning.ghost_duration)),
        ]

    @staticmethod
    def _nearest(position: Vec2, heading: float, points: list[Vec2]) -> list[float]:
        """Signed angle and normalised distance to the closest point, if any."""
        best = None
        for point in points:
            delta = point - position
            distance = delta.length()
            if distance > POWERUP_RANGE or distance <= 1e-6:
                continue
            if best is None or distance < best[0]:
                best = (distance, delta)
        if best is None:
            return [0.0, 1.0]
        return [
            wrap_angle(best[1].angle() - heading) / math.pi,
            min(1.0, best[0] / POWERUP_RANGE),
        ]
