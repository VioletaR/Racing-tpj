# `entities/`: the car

Part of the [racing package](../README.md); repository overview in the [root README](../../../README.md).

`Car` is a composition, not a class hierarchy: a physics body, the race state, the effect timers and a
brain. There are no `PlayerCar` or `AICar` subclasses; anything that implements `Brain.control()` can
drive a car.

- `car.py`:
  - `Body` from [physics/](../physics/README.md) owns position, velocity and heading. `Car` adds the
    tuning, label, palette and sprite index, lives, race counters (`progress`, `last_distance`,
    `finished_at`), effect timers (`boost_timer`, `slow_timer`, `shield_timer`, `ghost_timer`) and
    `speed_factor`, which the power-up director writes and physics reads.
  - Behaviour is a per-car FSM: `driving` to `respawning` to `driving`, with `eliminated` and
    `finished` terminal. The transition table lives in `car.py`; the rules decide when to fire the
    events.
  - `Car.on_spawn(...)` builds a car from a track spawn, `is_driving` is the predicate the rest of the
    game uses, and `respawn(...)` reuses the same instance.
- `brain.py`: the `Brain` protocol, one method returning an `Intent`. `KeyboardBrain`, `NeuralDriver`
  and the bot brains all satisfy it, which is why input, AI and physics stay independent.

`Car.update(intent, dt)` steps the body through `physics.step_body` and advances the FSM. A car never
looks at the track, the camera or the other cars; the rules layer owns all of that.
