# `core/`: the shared vocabulary

Part of the [racing package](../README.md); repository overview in the [root README](../../../README.md).

Four small modules that every layer may import. Nothing here knows about cars, tracks or screens, and nothing imports pygame.

| File | Contents |
| --- | --- |
| `vec2.py` | immutable `Vec2` with add, subtract, scale, dot, length, normalise and angle, plus `wrap_angle`; the simulation keeps vectors as floats |
| `intent.py` | `Intent(throttle, steer)`, a normalised driver request in (-1, 1), with `neutral()` and `clamped()` |
| `fsm.py` | table-driven `FiniteStateMachine`: transitions as a `(state, event)` dict, optional `StateHooks` for enter, update and exit, and `handle` returning whether the state changed |
| `events.py` | the `Event` base, the frozen gameplay facts and the `EventBus` |

## Events

The rules publish facts and never run reactions. Each event carries values only, so it is safe to log
and assert on:

| Event | Fields |
| --- | --- |
| `LapCompleted` | car id, lap, race time |
| `CarCrashed` | car id, reason, the car that caused it when known |
| `CarEliminated` | car id, the car that caused it when known |
| `CarRespawned` | car id |
| `PowerUpCollected` | car id, kind |
| `ShieldBlocked` | car id |
| `CarBombed` | car id, by car |
| `RaceFinished` | ranking, race time |

`EventBus` is a FIFO queue with `publish` and `drain`. The race scene drains it once per tick and turns
events into HUD messages, effects and audio; the training loop drains the same queue to count kills,
losses and pickups for fitness. Because `CarCrashed` names the car that caused the crash, damage is
attributed where the rules know it rather than guessed by a consumer.

## Finite state machine

`FiniteStateMachine(initial, transitions, hooks)` applies one transition at a time. `handle(event)`
returns `False` when the event is not valid from the current state, so a caller can treat unhandled
events as a no-op without exceptions. `change(target)` runs `exit` on the old state, assigns the new
one and runs `enter`; nothing else may assign the state. Two machines use it today: the car behaviour
in `entities/car.py` and the race phase in `gameplay/race_types.py`.
