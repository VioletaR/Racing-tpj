# `core/` — the shared vocabulary

Four small, dependency-free modules that every layer is allowed to import.
Nothing here knows about cars, tracks or screens (and nothing here imports
pygame).

| File | Contents |
| --- | --- |
| `vec2.py` | immutable `Vec2` (add/sub/scale/dot/length/normalise/angle, `wrap_angle`); the simulation keeps vectors as floats |
| `intent.py` | `Intent(throttle, steer)` — normalised driver request in [-1, 1], with `neutral()` and `clamped()` |
| `fsm.py` | table-driven `FiniteStateMachine(initial, {(state, event): state}, hooks)`; unhandled events are ignored, `handle` returns whether the state changed (Presentation 5) |
| `events.py` | `Event` base plus the frozen gameplay facts: `LapCompleted`, `CarCrashed`, `CarEliminated`, `CarRespawned`, `PowerUpCollected`, `ShieldBlocked`, `CarBombed`, `RaceFinished`; `EventBus` is a FIFO queue with `publish` / `drain` (Presentation 7) |

Why the bus: producers (rules) never run reactions. The race scene drains once
per tick and turns events into HUD messages, effects and audio. Payloads are
frozen values, never live objects, so they are safe to log and assert on.

Rules: `core` may not import anything from `racing` except other `core`/`config`
modules; keep dataclasses frozen (`slots=True`) unless there is a reason not to.
