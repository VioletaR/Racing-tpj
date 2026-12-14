# `ai/`: neural drivers and neuroevolution

Part of the [racing package](../README.md); repository overview in the [root README](../../../README.md).

The AI package is a client of the rules, not part of them. It imports no pygame and no scenes, and the
only way a network affects a race is by returning an `Intent` through the `Brain` protocol in
[`entities/`](../entities/README.md). That keeps training headless, deterministic and fast: about
1100 simulation steps per second with eight cars on track.

```
perception -> Network.forward -> [accelerate, brake, left, right] -> Intent
              (tanh layers)         (tanh outputs, mapped by NeuralDriver)
```

## The network (`network.py`)

A plain feed-forward network: full connections, `tanh` on every layer, biases included, pure Python.
There is no gradient descent; the weights are evolved.

| Layout | Layers | Genome values | Used when |
| --- | --- | --- | --- |
| road-only | `(7, 12, 8, 4)` | 236 | `VISION = ROAD ONLY` |
| road + power-ups | `(14, 12, 8, 4)` | 320 | `VISION = ROAD + POWER-UPS` |

The genome is the flat list of every weight and bias, one layer pair at a time: for each pair, `target`
rows of `source` weights in row-major order, then `target` biases. For the road layout that is
`7·12+12 + 12·8+8 + 8·4+4 = 236`; the wide layout only replaces the input layer, giving `14·12+12 +
12·8+8 + 8·4+4 = 320`.

`Network.forward(inputs)` returns every layer's activations, input layer first and outputs last, which
is what the network panel and the champion preview draw. `activate()` returns only the output layer.
Outputs are tanh values in (-1, 1); `NeuralDriver` maps them to `Intent(throttle=accel-brake,
steer=right-left)`, clamped per axis.

### Perception (`driver.py`, `track_field.py`)

| # | Input | Meaning |
| --- | --- | --- |
| 1 | speed | forward speed divided by max speed, 0 to 1 |
| 2 | rotation | heading minus the racing line's tangent, wrapped and divided by pi |
| 3 to 7 | five rangefinders | clear road ahead at -51.6, -25.8, 0, +25.8 and +51.6 degrees, 0 to 1 of 216 px |
| 8, 9 | pickup angle and distance | nearest ready zone, angle divided by pi and distance over 420 px |
| 10, 11 | puddle angle and distance | nearest sticky puddle, same units |
| 12 to 14 | boost, shield, ghost | own remaining effect timers, 0 to 1 |

The last seven exist only in the wide layout. A seven-input network cannot see pickups or puddles at
all; it can only follow the racing line. Rangefinders are constant time because `RoadField` stamps a
12 px boolean occupancy grid along the racing line once per track, and each probe walks 18 px steps up
to 216 px.

## Evolution (`evolution.py`)

Each network is raced and scored, then the next population is bred from the best.

`EvolutionConfig` defaults: population 24, 8 cars per heat, 8 generations, 25 seconds per heat, elite
3, mutation rate 0.15 and scale 0.4.

- `first_population` starts from random genomes, or from a saved network plus mutations of it when
  resuming. A saved network bred for the other vision has the wrong genome length and is ignored
  instead of crashing the run.
- `next_generation` keeps the top `elite` genomes untouched and fills the rest with children: 60
  percent uniform crossover between tournament winners (tournament size 3), the rest copies, both
  then hit with Gaussian mutation.
- `check_genome` validates a genome's length before it is loaded.

## Training (`trainer.py`, `heat.py`, `fitness.py`, `recording.py`)

`Trainer` alternates populations and heats. A heat races `heat_size` cars on the generation's map
(optionally a different random map per generation), steps the race at 1/60 s, collects events and
proximity each tick, scores every car when the heat ends, and breeds the next generation once all
heats are done. `GUARD_FRAMES` guarantees a heat cannot hang if a race never finishes.

A training heat is a short race with its own rules, because a population that is eliminated in the
first corner never sees the rest of the track:

| Rule | Value | Why |
| --- | --- | --- |
| `laps_to_win` | 1 | a heat finishes while the drivers are still learning |
| `lives` | 5 | the population survives long enough to breed |
| `life_loss` | off | a crash respawns the car, so leaving the road costs time, not the run |
| `offscreen_life_loss` | off | the camera follows the leader, so the pack is always behind it |

The heat length is at least `laps_to_win * track.length / (max_speed * 0.15) + 5 s`, the pace a
learning driver averages, so random networks still cross the line before the heat ends. On the
5499 px Workbench Dumbbell that is about 92 s per heat, and the setup screen shows the effective
value next to the configured one. `heat_seconds` in `timing.py` computes it, so `SECONDS PER HEAT`
is a floor rather than a hard limit, and late generations finish sooner because the timer stops at
the first finisher.

The training setup screen exposes these options, which map onto `EvolutionConfig`:

| Option | Field | Default |
| --- | --- | --- |
| `CARS AT ONCE` | `heat_size` | 8 |
| `POPULATION` | `population` | 24 |
| `GENERATIONS` | `generations` | 10, clamped 1 to 50 |
| `SECONDS PER HEAT` | `seconds` | 60, clamped 20 to 180, raised when the lap needs longer |
| `VISION` | `layers` | `ROAD ONLY` |
| `GOAL` | `goal` | `NORMAL` |
| `RESUME FROM` | `seed_genome` | newest network, skipped if the vision differs |

### Scoring (`fitness.py`, `goals.py`)

Every term is expressed in lap fractions, so a short oval and a long circuit judge behaviour the same
way. `score_car` sums the terms below and the selected goal supplies the weights:

| Goal | distance | leading | kills | lives lost | survival | close | pickups | finisher bonus |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| `NORMAL` | 1.0 | 6 %/s | 15 % | -25 % | 0 | 0 | 5 % | yes |
| `KILLING` | 0.4 | 2 %/s | 80 % | -8 % | 0 | 0 | 10 % | no |
| `SAFE` | 0.5 | 10 %/s | 0 | -150 % | +35 % per life held | 0 | 8 % | no |
| `CLOSE` | 0.5 | 3 %/s | 0 | -50 % | 0 | 120 %/s within 450 px | 5 % | no |

`NORMAL` gives finishers a large time-based bonus (`FINISH_BONUS = 1e6`) so they outrank everyone; the
other goals score the race itself, so a clean lap can beat a risky win. A training heat does not take
lives, so the life penalty and the `SAFE` survival term only bite in a race where life loss is on,
and a crash costs time through the respawn instead. Kills, lives lost and pickups
come from race events, where the rules attribute damage to the car that caused it. Leading and
closeness are sampled every sixth frame and stored per car in `CarStats` (`heat.py`).

`CLOSE` exists so a trained bot stays in the fight instead of disappearing into the distance. It pays
for every second the car keeps another one within `CLOSE_RANGE` (450 px).

## Persistence (`store.py`)

- Network: `saved_networks/gen_NNN.json`, holding `{layers, perception, genome, meta}`. `meta`
  carries generation, score, map, population, heat size and goal. `load_network` returns
  `(genome, meta, layers)` and validates the layer list and genome length.
- Replay: `saved_recordings/gen_NNN.json`, holding `{track, fps, frames}`. Each frame is a dict with
  `cars` (x, y, heading per car), `fx` (boost, slow, shield, ghost), `zones`, `puddles`, `global`, the
  champion's `inputs`, and running `kills`, `lives`, `powerups` and `progress`. That is enough to
  redraw the race without simulating it. `recording.py` records the champion plus up to five rivals at
  30 fps.
- `list_networks` and `cycle_network` back the setup screen's `BOT BRAIN` row: `NEWEST` loads the most
  recent generation, and the older files can be stepped through in either direction.

## Preview (`preview.py`)

`Activation` holds one forward pass. `observe(network, frame)` feeds a recorded frame's inputs through
a network so the panel can show inputs, hidden activations and the four outputs. The champion preview
scene replays the file and draws that panel live, and the training run shows the same panel for the
leading car.

## Files

| File | Role |
| --- | --- |
| `network.py` | layouts, genome encoding, `Network.forward` |
| `driver.py` | `Brain` that turns perception into an `Intent` |
| `track_field.py` | road occupancy grid and rangefinders |
| `evolution.py` | configuration, selection, crossover, mutation |
| `goals.py` | goal presets and their weights |
| `fitness.py` | `score_car`, heat finishing, progress views |
| `heat.py` | `Heat`, `CarStats`, `GenerationSummary`, heat lifecycle |
| `timing.py` | training rules, the heat length floor, `heat_over` |
| `trainer.py` | generations and heats orchestration |
| `recording.py` | champion replay capture and generation saving |
| `store.py` | network and replay JSON, saved-network listing |
| `preview.py` | activations of one recorded frame |

