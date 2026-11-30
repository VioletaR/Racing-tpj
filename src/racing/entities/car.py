"""A car: physics body + lives + progress counters + a small behaviour FSM.

The car knows how to move, how to lose a life and how to finish. It does *not*
know about checkpoint order, the camera or the other cars: that is race rules.
"""

from __future__ import annotations

from dataclasses import dataclass, field

from racing.config.tuning import CarTuning
from racing.core.fsm import FiniteStateMachine, StateHooks
from racing.core.intent import Intent
from racing.core.vec2 import Vec2
from racing.physics.body import Body, step_body
from racing.world.track import Spawn

DRIVING = "driving"
RESPAWNING = "respawning"
ELIMINATED = "eliminated"
FINISHED = "finished"

CAR_STATES = frozenset({DRIVING, RESPAWNING, ELIMINATED, FINISHED})

CAR_TRANSITIONS: dict[tuple[str, str], str] = {
    (DRIVING, "crash"): RESPAWNING,
    (RESPAWNING, "respawn"): DRIVING,
    (DRIVING, "eliminate"): ELIMINATED,
    (RESPAWNING, "eliminate"): ELIMINATED,
    (DRIVING, "finish"): FINISHED,
    (RESPAWNING, "finish"): FINISHED,
}


@dataclass(slots=True)
class Car:
    car_id: int
    label: str
    palette: str
    body: Body
    tuning: CarTuning
    lives: int
    laps: int = 0
    progress: float = 0.0  # px along the racing line, unwrapped, 0 = start line
    last_distance: float = 0.0  # arc length at the previous step, for lap deltas
    respawn_timer: float = 0.0
    offscreen_timer: float = 0.0
    finished_at: float | None = None
    speed_factor: float = 1.0  # power-ups: >1 boosted, <1 stuck
    boost_timer: float = 0.0
    slow_timer: float = 0.0
    shield_timer: float = 0.0
    ghost_timer: float = 0.0
    _fsm: FiniteStateMachine = field(init=False, repr=False)

    def __post_init__(self) -> None:
        self._fsm = FiniteStateMachine(DRIVING, CAR_TRANSITIONS, _CarHooks(self))

    @classmethod
    def on_spawn(
        cls,
        car_id: int,
        label: str,
        palette: str,
        spawn: Spawn,
        tuning: CarTuning,
        lives: int,
    ) -> Car:
        body = Body(position=spawn.position, heading=spawn.heading)
        return cls(
            car_id=car_id, label=label, palette=palette, body=body, tuning=tuning, lives=lives
        )

    @property
    def state(self) -> str:
        return self._fsm.state

    @property
    def position(self) -> Vec2:
        return self.body.position

    @property
    def is_driving(self) -> bool:
        return self._fsm.state == DRIVING

    @property
    def is_present(self) -> bool:
        """Still part of the picture (eliminated cars are gone)."""
        return self._fsm.state != ELIMINATED

    def drive(self, intent: Intent, dt: float) -> None:
        if self._fsm.state == DRIVING:
            step_body(self.body, intent, dt, self.tuning, self.speed_factor)

    def begin_respawn(self, delay: float) -> None:
        self.respawn_timer = delay
        self._fsm.handle("crash")

    def tick_respawn(self, dt: float) -> None:
        if self._fsm.state == RESPAWNING:
            self.respawn_timer = max(0.0, self.respawn_timer - dt)

    @property
    def respawn_ready(self) -> bool:
        return self._fsm.state == RESPAWNING and self.respawn_timer <= 0.0

    def respawn_at(self, spawn: Spawn) -> None:
        self.body.position = spawn.position
        self.body.heading = spawn.heading
        self.body.velocity = Vec2()
        self.respawn_timer = 0.0
        self.offscreen_timer = 0.0
        self._fsm.handle("respawn")

    def restore_state(self, state: str) -> None:
        """Replica only: adopt the host's state without replaying transitions."""
        if state in CAR_STATES:
            self._fsm.change(state)

    def eliminate(self) -> None:
        self._fsm.handle("eliminate")

    def finish(self, race_time: float) -> None:
        self.finished_at = race_time
        self._fsm.handle("finish")


class _CarHooks(StateHooks):
    """Lifecycle side effects: a respawn always cancels remaining momentum."""

    def __init__(self, car: Car) -> None:
        self._car = car

    def enter(self, state: str) -> None:
        if state == RESPAWNING:
            self._car.body.velocity = Vec2()

    def update(self, state: str, dt: float) -> None:
        return

    def exit(self, state: str) -> None:
        return
