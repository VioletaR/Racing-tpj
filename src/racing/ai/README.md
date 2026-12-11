# `ai/` — neural drivers and neuroevolution

The AI package is a **client of the rules**, not part of them (GUIDELINES
G-AI1): it imports no pygame and no scenes, and the only way a network affects
the race is by returning an `Intent` through `entities.brain.Brain`. That keeps
training headless, deterministic and fast (≈1,100 simulations/second with eight
cars).

```
perception ──> Network.forward ──> [accel, brake, left, right] ──> Intent
           (tanh layers)                    (tanh outputs, mirrored into intents)
```

## The network (`network.py`)

A plain feed-forward network: full connections, `tanh` on every layer, biases
included, pure Python (no numpy). There is no gradient descent anywhere — the
weights are evolved.

| Layout | Layers | Genome values | Used when |
| --- | --- | --- | --- |
| road-only | `(7, 12, 8, 4)` | **236** | `VISION = ROAD ONLY` |
| road + power-ups | `(14, 12, 8, 4)` | **320** | `VISION = ROAD + POWER-UPS` |

The genome is the flat list of every weight and bias, layer pair by layer pair:
for each pair, `target` rows of `source` weights (row-major), then `target`
biases. `7·12+12 + 12·8+8 + 8·4+4 = 236`; the wide layout replaces the input
layer, so `14·12+12 + 12·8+8 + 8·4+4 = 320`.

`Network.forward(inputs)` returns **all layer activations** (input layer first,
outputs last) — that is what the in-game network panel and the champion preview
draw. `activate()` returns only the output layer. Outputs are tanh values in
(−1, 1); `NeuralDriver` maps them to `Intent(throttle=accel−brake,
steer=right−left)` with each axis clamped.

### Perception (`driver.py`, `track_field.py`)

| # | Input | Meaning |
| --- | --- | --- |
| 1 | speed | forward speed / max speed, 0–1 |
| 2 | rotation | heading minus racing-line tangent, wrapped, /π |
| 3–7 | five rangefinders | road distance at −51.6°, −25.8°, 0°, +25.8°, +51.6° ahead, 0–1 of 216 px |
| 8–9 | pickup angle, distance | nearest **ready** power-up zone, angle /π and distance / 420 px |
| 10–11 | puddle angle, distance | nearest sticky puddle, same units |
| 12–14 | boost, shield, ghost | own remaining effect timers, 0–1 |

The last seven exist only in the wide layout; the seven-input network cannot
see pickups or puddles at all (it only benefits from driving the racing line).
Rangefinders are O(1): `RoadField` pre-stamps a 12 px boolean occupancy grid
along the racing line and each probe walks 18 px steps up to 216 px.

## Evolution (`evolution.py`)

No gradients: each network is *raced* and scored, then the next population is
bred from the best.

- `EvolutionConfig` defaults: **population 24**, **heat 8 cars at once**,
  **8 generations**, **25 s per heat**, elite 3, mutation rate 0.15 / scale 0.4.
- `first_population`: random genomes, or a saved network plus mutations of it
  (resume). A saved network from the *other* vision has the wrong genome length
  and is ignored instead of crashing.
- `next_generation`: keep the top `elite` untouched; fill the rest by uniform
  crossover (60 % of children) of tournament winners (size 3) or copies, then
  Gaussian mutation.

## Scoring (`fitness.py`, `goals.py`)

Every term is expressed in **lap fractions**, so a short oval and a long
circuit judge behaviour the same way. The selected goal (training setup `GOAL`)
decides the weights:

| Goal | distance | leading | kills | lives lost | survival | close | pickups | finisher bonus |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| `NORMAL` | ×1.0 | 6 %/s | 15 % | −25 % | — | — | 5 % | yes |
| `KILLING` | ×0.4 | 2 %/s | 80 % | −8 % | — | — | 10 % | no |
| `SAFE` | ×0.5 | 10 %/s | 0 | −150 % | +35 %/life held | — | 8 % | no |
| `CLOSE` | ×0.5 | 3 %/s | 0 | −50 % | — | 120 %/s within 450 px | 5 % | no |

`NORMAL` gives finishers a huge time-based bonus (`FINISH_BONUS = 1e6`) so they
outrank everyone; the other goals score the race itself. Kills/lives/pickups
come from `core.events` events; leading and closeness are sampled every 6th
frame. `heat.py` keeps per-car `CarStats` (front/close seconds, kills, losses,
pickups) and the race lifecycle; `GUARD_FRAMES` guarantees a heat cannot hang.

## Training loop (`trainer.py`)

`Trainer` alternates populations and heats: start a heat of `heat_size` cars on
the generation's map (optionally a different random map each generation), step
the race at 1/60 s, collect events and closeness, score every car, then breed
the next generation. Each generation saves its champion and a replay.

## Persistence (`store.py`)

- Network: `saved_networks/gen_NNN.json` = `{layers, perception, genome, meta}`
  (`meta` carries generation, score, map, population, heat size, goal).
  `load_network` returns `(genome, meta, layers)` and validates the layer list
  and genome length.
- Replay: `saved_recordings/gen_NNN.json` = `{track, fps, frames}`. A frame is a
  dict with `cars` (x, y, heading per car), `fx` (boost/slow/shield/ghost),
  `zones`, `puddles`, `global`, the champion's `inputs`, `kills`, `lives`,
  `powerups` and `progress` — enough to redraw the race without simulating.
  `recording.py` records the champion plus up to five rivals at 30 fps.
- `list_networks` / `cycle_network` feed the setup screen's `BOT BRAIN` picker.

## Preview (`preview.py`)

`Activation` holds one forward pass; `observe(network, frame)` feeds a recorded
frame's inputs through a network so the panel can show inputs, hidden
activations and outputs (`OUTPUT_LABELS = accelerate, brake, left, right`).
The champion preview scene replays the file and draws that panel live.

## Files

| File | Role |
| --- | --- |
| `network.py` | layouts, genome encoding, `Network.forward` |
| `driver.py` | `Brain` that turns perception into an `Intent` |
| `track_field.py` | road occupancy grid and rangefinders |
| `evolution.py` | `EvolutionConfig`, selection, crossover, mutation |
| `goals.py` | `Goal` presets and their weights |
| `fitness.py` | `score_car`, heat finishing, progress views |
| `heat.py` | `Heat`, `CarStats`, `GenerationSummary`, heat lifecycle |
| `trainer.py` | generations, heats, orchestration |
| `recording.py` | champion replay capture and generation saving |
| `store.py` | network/replay JSON and the saved-network picker |
| `preview.py` | activations of one recorded frame |

Tests: `tests/test_ai_network.py` (forward pass, genome sizes),
`test_ai_evolution.py` (breeding), `test_ai_field.py` (rangefinders),
`test_ai_goals.py` (perception and goal scoring), `test_ai_trainer.py` +
`test_ai_training_io.py` (heats, generations, recording, persistence),
`test_ai_store.py` (loading/validation), `test_ai_preview.py` (activations).
