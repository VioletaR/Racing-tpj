"""Tuning values.

Every number that changes how the game *feels* lives here, with its unit, so the
physics, rules and effects layers stay free of magic constants.
"""

from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class CarTuning:
    """Arcade handling model. Distances in px, times in s, angles in rad."""

    acceleration: float = 980.0  # px/s^2
    reverse_acceleration: float = 520.0  # px/s^2
    brake_deceleration: float = 1500.0  # px/s^2
    max_speed: float = 420.0  # px/s
    max_reverse_speed: float = 210.0  # px/s
    steering_rate: float = 3.6  # rad/s at full steering authority
    steering_speed_ref: float = 170.0  # px/s needed for full steering authority
    lateral_grip: float = 7.5  # 1/s, lateral velocity damping
    forward_drag: float = 0.45  # 1/s, rolling resistance
    radius: float = 15.0  # px, collision footprint
    edge_grace: float = 12.0  # px the car may hang over the kerb before falling
    sprite_scale: int = 2


@dataclass(frozen=True, slots=True)
class RaceRules:
    laps_to_win: int = 3
    lives: int = 3
    countdown: float = 3.0  # s
    respawn_delay: float = 1.0  # s lost after crashing
    offscreen_grace: float = 2.5  # s off-screen before a life is lost
    offscreen_life_loss: bool = True  # a training heat turns this off
    life_loss: bool = True  # when off, a crash respawns the car and costs no life
    finish_freeze: float = 2.5  # s before the results screen


@dataclass(frozen=True, slots=True)
class PowerUpTuning:
    """Pickups: how many, how long they last, and how hard they hit."""

    zones: int = 8  # one of each kind spread around the racing line
    pickup_radius: float = 55.0  # px
    respawn: float = 10.0  # s before a used zone returns
    boost_duration: float = 4.0  # s of local speed-up
    boost_factor: float = 1.5  # multiplier on top speed
    global_duration: float = 4.0  # s of "everyone is really fast"
    global_factor: float = 2.0
    puddle_radius: float = 70.0  # px
    puddle_lifetime: float = 12.0  # s
    puddle_slow: float = 0.45  # speed multiplier while stuck
    puddle_owner_grace: float = 1.0  # s the dropper is immune to its own puddle
    puddle_slow_stick: float = 0.6  # s the slow lingers after leaving
    shield_duration: float = 6.0  # s one crash is absorbed
    ghost_duration: float = 3.5  # s spent passing through cars and blocks
    lightning_duration: float = 3.0  # s the others are stuck
    life_cap: int = 9


@dataclass(frozen=True, slots=True)
class CameraTuning:
    follow_speed: float = 9.0  # 1/s, exponential smoothing of the centre
    switch_margin: float = 40.0  # px of lead along the line needed to change car


@dataclass(frozen=True, slots=True)
class EffectsTuning:
    """Thresholds for drift marks and smoke."""

    min_speed: float = 170.0  # px/s before any effect appears
    drift_lateral: float = 90.0  # px/s of sideways slip -> skid marks
    smoke_lateral: float = 130.0  # px/s of sideways slip -> tyre smoke
    mark_interval: float = 0.025  # s between mark pairs while drifting
    smoke_interval: float = 0.06  # s between puffs
    mark_lifetime: float = 2.6  # s
    smoke_lifetime: float = 0.7  # s
    wheel_offset_back: float = 11.0  # px behind the centre
    wheel_offset_side: float = 8.0  # px either side of the centre
