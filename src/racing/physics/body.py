"""Arcade car model: integrate one body for one fixed substep.

No impulses, no torque, no rigid-body solver: forward force along the heading,
steering scaled by speed, and a lateral damping term that is the grip. Lowering
``lateral_grip`` is what produces drift.
"""

from __future__ import annotations

import math
from dataclasses import dataclass, field

from racing.config.tuning import CarTuning
from racing.core.intent import Intent
from racing.core.vec2 import Vec2, wrap_angle

MAX_SUBSTEPS = 8
MAX_STEP_PX = 9.0  # px of travel per substep, the anti-tunnelling cap


@dataclass(slots=True)
class Body:
    """Mutable transform + velocity. Owned by exactly one car."""

    position: Vec2 = field(default_factory=Vec2)
    velocity: Vec2 = field(default_factory=Vec2)
    heading: float = 0.0  # radians, 0 = +x

    @property
    def forward(self) -> Vec2:
        return Vec2.from_angle(self.heading)

    @property
    def speed(self) -> float:
        return self.velocity.length()

    @property
    def forward_speed(self) -> float:
        return self.velocity.dot(self.forward)


def substep_count(velocity: Vec2, dt: float) -> int:
    """Split a frame so a fast body never jumps further than ``MAX_STEP_PX``."""
    travelled = velocity.length() * dt
    return max(1, min(MAX_SUBSTEPS, math.ceil(travelled / MAX_STEP_PX)))


def step_body(
    body: Body,
    intent: Intent,
    dt: float,
    tuning: CarTuning,
    speed_factor: float = 1.0,
) -> None:
    """Advance ``body`` by ``dt`` seconds under ``intent``.

    ``speed_factor`` scales the drive (power-ups, sticky puddles); grip and drag
    stay the car's own so a boosted car still handles like itself.
    """
    command = intent.clamped()
    factor = max(0.05, speed_factor)
    acceleration = tuning.acceleration * factor
    reverse_acceleration = tuning.reverse_acceleration * factor

    forward_speed = body.forward_speed
    authority = min(abs(forward_speed) / tuning.steering_speed_ref, 1.0)
    if forward_speed < 0.0:
        authority = -authority
    body.heading = wrap_angle(body.heading + command.steer * tuning.steering_rate * authority * dt)

    forward = body.forward
    if command.throttle > 0.0:
        body.velocity += forward * (acceleration * command.throttle * dt)
    elif command.throttle < 0.0:
        if forward_speed > 30.0:
            body.velocity += forward * (tuning.brake_deceleration * command.throttle * dt)
        else:
            body.velocity += forward * (reverse_acceleration * command.throttle * dt)

    forward = body.forward
    along = forward * body.velocity.dot(forward)
    sideways = body.velocity - along
    along = along * math.exp(-tuning.forward_drag * dt)
    sideways = sideways * math.exp(-tuning.lateral_grip * dt)
    body.velocity = along + sideways

    capped = body.velocity.dot(forward)
    top_speed = tuning.max_speed * factor
    reverse_speed = tuning.max_reverse_speed * factor
    if capped > top_speed:
        body.velocity -= forward * (capped - top_speed)
    elif capped < -reverse_speed:
        body.velocity -= forward * (capped + reverse_speed)

    body.position += body.velocity * dt
