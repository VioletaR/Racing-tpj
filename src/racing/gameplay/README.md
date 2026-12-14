# `gameplay/`: the rules

Part of the [racing package](../README.md); repository overview in the [root README](../../../README.md).

This package owns everything that can change race state, and it is pygame-free. It publishes facts on
the event bus in `core/events.py`; the race scene, HUD, effects, audio and the training loop react to
them. See also [world/](../world/README.md) for track geometry and [net/](../net/README.md) for how
this state is replicated.

## Race

`Race` owns the cars, the clock, the camera and the power-up director. It is assembled from mixins so
each file keeps one job:

| File | Responsibility |
| --- | --- |
| `race.py` | public `Race`, composition, camera focus, leader and ranking queries, `force_crash`, `is_over` |
| `race_types.py` | phases (`countdown → racing → finished`) and their transitions, respawn margins, `Respawn`, `RaceEntry` |
| `race_simulation.py` | the per-tick rules: substepped motion, car contacts, laps, off-screen loss, lives, respawn, elimination, finish |
| `race_snapshot.py` | compact replicated state: phase, elapsed, power-ups and one positional row per car |

Progress is the distance along the racing line, unwrapped across laps. That is continuous, comparable
between cars, and works on maps that cross over themselves, where checkpoint indices become
ambiguous.

Phases use `core.fsm.FiniteStateMachine` with the table `{(countdown, go): racing, (racing, finish):
finished}`. Unhandled events leave the state alone.

Two `RaceRules` flags decide what a crash costs:

| Flag | Default | Effect |
| --- | --- | --- |
| `life_loss` | on | a crash takes a life, and a car with none left is eliminated |
| `offscreen_life_loss` | on | a car outside the camera view for `offscreen_grace` seconds takes a life |

Training heats turn both off: the camera follows the leader, so the pack would otherwise die for
being behind it, and a population that gets eliminated in the first corner cannot learn the rest of
the track. Leaving the road still respawns the car behind the leader, so it costs time. A race publishes `LapCompleted`, `CarCrashed`
(reason `off-screen`, `bomb` or `hot-potato`), `CarEliminated`, `CarRespawned`, `PowerUpCollected`,
`ShieldBlocked`, `CarBombed` and `RaceFinished`.

Respawn placement uses two distances from `race_types.py`: `RESPAWN_SAFE_GAP` decides whether a
crashed car restarts near the pack, and `RESPAWN_LAG` places a car that had already fallen behind a
set distance behind the leader. Both keep the car inside the camera view.

## Power-ups

`powerups.py` is the director. It owns the zones, the live puddles, the global rush and the per-car
timers, and writes exactly one field of the car: `speed_factor`, which physics multiplies into the top
speed. `powerup_types.py` holds the plain records (`PowerUpKind`, `Zone`, `Puddle`).

One zone of each kind sits on the racing line. Driving into a zone fires it, sets the zone cooldown
and publishes `PowerUpCollected`. Timings and multipliers live in `PowerUpTuning`
(`src/racing/config/tuning.py`):

| Kind | Effect | Tuning |
| --- | --- | --- |
| speed | local boost | `boost_duration` 4 s, `boost_factor` 1.5 |
| global | everyone boosted | `global_duration` 4 s, `global_factor` 2.0 |
| sticky | drops a puddle behind the car | radius 70 px, lifetime 12 s, slow 0.45, 1 s owner grace |
| life | +1 life | up to `life_cap` 9 |
| bomb | crashes a random rival, publishes `CarBombed` | |
| shield | absorbs the next crash | `shield_duration` 6 s |
| ghost | passes through cars and obstacles | `ghost_duration` 3.5 s |
| lightning | rivals slowed | `lightning_duration` 3 s at 0.45 |

Zones are 8 by default (one per kind), used zones respawn after 10 s, and the pickup radius is 55 px.
Puddles keep at most `MAX_PUDDLES` live at a time, and the slow effect lingers for 0.6 s after a car
leaves a puddle. A car with an active ghost timer ignores puddles entirely.

Every piece of this state is serialised by `powerups.snapshot()` and restored with
`apply_snapshot()`: zone cooldowns, puddle positions and remaining lifetimes, the global timer, and
the per-car boost and slow timers.

## Hot potato

`Race.hot_potato` switches the contact rules. Instead of bouncing apart, two cars that touch (or a car
and a solid block) both explode and lose a life, through the same `force_crash` path as a bomb. The
mode is part of the race state and is set by the host in a network match, so every client sees the
same rule.

## Series and camera

- `series.py`: `Series(best_of=1|3|5)` tallies wins per player label, reports `champion()` once a
  player reaches the majority (`best_of // 2 + 1`) and draws the next map with `choose_map`, which
  never repeats the previous one.
- `focus.py`: `choose_focus` picks the car the camera follows. It prefers the leader but switches only
  when another car leads by `CameraTuning.switch_margin` (40 px), so two cars trading places do not
  wobble the view.

## Replicated state

`race_snapshot.py` writes one compact dictionary per snapshot: phase, phase time, elapsed race time,
the power-up state, the series score, and one positional tuple per car holding x, y, heading,
velocity, laps, lives, progress, state, finish time and the four effect timers. Clients adopt it with
`apply_snapshot`, which eases visible motion between snapshots instead of teleporting. `net/README.md`
describes when snapshots are sent.

The series score changes when a round is won, which happens after the next round has already been
announced, so it is carried in every snapshot rather than as a separate message.
