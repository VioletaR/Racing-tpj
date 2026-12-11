# `gameplay/` — the rules

The only layer allowed to change race state. It publishes facts on the event
bus; scenes, HUD, effects and audio react to them. No pygame here.

## Race

`Race` owns the cars, the clock, the camera and the power-up director. It is
composed from mixins so each file stays single-purpose:

| File | Responsibility |
| --- | --- |
| `race.py` | public `Race`, composition, camera focus, leader/ranking queries, `force_crash`, `is_over` |
| `race_types.py` | phases (`countdown → racing → finished` and their legal transitions), respawn margins, `Respawn`, `RaceEntry` |
| `race_simulation.py` | the per-tick rules: substepped motion, car contacts, laps, off-screen loss, lives, respawn, elimination, finish |
| `race_snapshot.py` | compact replicated state (20 Hz): phase, elapsed, power-ups and one positional row per car with pose, velocity, laps, lives, progress, state, finish time and effect timers |

Progress is **distance along the racing line**, unwrapped across laps — not
checkpoint indices. That is continuous, comparable between cars, and works on
self-crossing maps.

Phases are a `FiniteStateMachine` keyed by `(state, event)`; unhandled events do
nothing. A race publishes `LapCompleted`, `CarCrashed` (reason: off-screen,
bomb, hot-potato), `CarEliminated`, `CarRespawned`, `PowerUpCollected`,
`ShieldBlocked`, `CarBombed` and `RaceFinished`.

## Power-ups

`powerups.py` is the director — it owns zones, live puddles, the global rush and
per-car timers, and writes only `Car.speed_factor`. One zone of each kind sits
on the racing line; a used zone respawns after `PowerUpTuning.respawn`.

| Kind | Effect (`_apply`) |
| --- | --- |
| speed | local boost ×`boost_factor` for `boost_duration` |
| global | everyone ×`global_factor` for a few seconds |
| sticky | drops a puddle behind the car; others slow on contact |
| life | +1 life up to `life_cap` |
| bomb | crashes a random rival and publishes `CarBombed` |
| shield | absorbs the next crash for `shield_duration` |
| ghost | passes through cars and obstacles for `ghost_duration` |
| lightning | all rivals slowed for `lightning_duration` |

`powerup_types.py` holds the pure records (`PowerUpKind`, `Zone`, `Puddle`);
`powerups.py` holds the behaviour. Both are snapshot/replicated by the host.

## Series and camera

- `series.py` — `Series(best_of=1|3|5)`, wins per label, `record_win`,
  `champion`, random next map that never repeats the last one.
- `focus.py` — which car the camera follows: the leader, with hysteresis so
  two cars trading places do not wobble the view.
