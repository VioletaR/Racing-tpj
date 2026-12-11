# `entities/` — the car

`Car` is a **component composition**, not a class hierarchy
(GUIDELINES G-P7.1): physics body + rules state + a brain, never `PlayerCar` /
`AICar` subclasses.

- `car.py`:
  - `Body` (from `physics/`) owns position/velocity/heading; `Car` adds `tuning`,
    `label`, `palette`, `lives`, race counters (`progress`, `last_distance`,
    `finished_at`), effect timers (`boost_timer`, `slow_timer`,
    `shield_timer`, `ghost_timer`) and `speed_factor` (written only by the
    power-up director and read by physics).
  - Behaviour is a small FSM per car: `driving → respawning → driving`, and
    `eliminated` / `finished` are terminal. The FSM lives in `Car`; the rules
    decide *when* to fire events on it.
  - `Car.on_spawn(...)` builds a car from a track spawn; `is_driving` is the
    predicate every other layer uses; `respawn(...)` reuses the same instance.
- `brain.py`: the `Brain` protocol — `control() -> Intent`. `KeyboardBrain`,
  `NeuralDriver` and the test stubs all satisfy it, which is what keeps input,
  AI and physics independent.

Rules: entities never import `gameplay` (rules), `render`, `scenes` or pygame;
a car's state changes only through methods that the rules call. Keep new
behaviour in the rules layer, not in the car.
