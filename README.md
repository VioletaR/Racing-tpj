# Memory lane

A top-down arcade racer in the spirit of *Micro Machines*: tiny cars on a table-top circuit, no
walls, fall off the tarmac and lose a life.

- Rui Padinha, 102936
- Violeta Ramos, 113170

Built with Python, [pygame](https://www.pygame.org/) and [uv](https://docs.astral.sh/uv/).

![Race](docs/screenshot.png)

## Features

- **Three generated tracks** with a chequered start/finish line and obstacles to dodge, chosen in the
  setup screen.
- **1–4 players on one keyboard**, each with their own control scheme.
- **Lives**: three each. Drive off the table, or fall far enough behind, and you lose one; at zero
  you are out.
- **Standings** in the top-left corner: position, lap and lives for every player.
- **Drift effects**: skid marks and tyre smoke whenever the car slides.
- **Crash recovery**: you rejoin at the checkpoint you last passed when the pack is close. If you
  crashed while already well behind, you are put back on the road just behind the leader instead, so
  you are never left driving blind off-camera.
- **In-game map editor**: draw a circuit with waypoints, drop obstacles in, name it and race it.

![Setup](docs/setup.png)

## Quickstart

```bash
uv sync          # create the environment from uv.lock
uv run racing    # start the game
uv run pytest    # run the test suite (headless, no window needed)
```

Requires [uv](https://docs.astral.sh/uv/). The interpreter is pinned in `.python-version` (3.13 —
see [GUIDELINES.md](GUIDELINES.md) §1 about the pygame 2.6.1 wheel for 3.14).

New to the code? Start with the [repository map](#repository-map), then read
[`src/racing/README.md`](src/racing/README.md) and the package READMEs it links to. The neural
network architecture and training loop are documented in
[`src/racing/ai/README.md`](src/racing/ai/README.md).

## Controls

Setup screen: `UP`/`DOWN` select a row · `LEFT`/`RIGHT` choose the track · `SPACE` add/remove a
player · `C` edit that player's keys · `M` new map · `ENTER` start · `ESC` back.

Every player has four keys — accelerate, brake/reverse, steer left, steer right — and they can be
anything on the keyboard. Press `C` on a player row, pick an action with `UP`/`DOWN`, press `ENTER`
and then the key you want. `R` restores that player's defaults.

| Player | Default accelerate | brake | left | right |
| ------ | ------------------ | ----- | ---- | ----- |
| P1     | `W` | `S` | `A` | `D` |
| P2     | `↑` | `↓` | `←` | `→` |
| P3     | `I` | `K` | `J` | `L` |
| P4     | `8` | `5` | `4` | `6` |

A key can only belong to one active player, keys used by the menus (`ESC`, `ENTER`, `SPACE`, `P`,
`R`) are reserved, and conflicts are refused with a message naming the owner. Bindings are saved to
`controls.json` and reloaded next launch, so you only set them up once.

In race: `P` pause · `R` restart · `M` mute · `F1` debug overlay · `ESC` back to setup. `F2` mutes
from any screen.

## Series

Pick `BEST OF 3` or `BEST OF 5` in the setup screen and a single race becomes a series: every round
is raced on a random map (never the same as the previous one), wins are tallied, and the first player
to the majority — 2 of 3, or 3 of 5 — takes the series. The round screen shows the score; `ENTER`
starts the next round, `R` starts a fresh series, `ESC` goes back to setup.

![Series result](docs/series.png)

## Racing against bots

Once a driver has been trained, the race setup's `BOTS` row lets you race against it: `0` to `3`
neural drivers fill the remaining grid slots (`BOT1`, `BOT2`, …). Bots get the same rules as
everyone — power-ups, lives, hot-potato mode — and appear in the standings like any car. `BOTS`
shows `OFF` until a network exists; press `T` to train one. This is a local-play feature: in a
network match the grid is the players who joined.

**Which driver the bots use.** The `BOT BRAIN` row picks it from every network saved in
`saved_networks/`: `NEWEST` (the default) always loads the most recent generation, and `LEFT`/`RIGHT`
step through the older ones, wrapping around. The selection is remembered for the session, not
written to disk, so each launch starts on the newest driver — save the one you like by noting its
generation number in the filename (`gen_004.json`, …). The row also tells you when the folder is
empty (`OFF (no trained drivers)`).

![Racing two trained bots](docs/bots.png)

## Power-ups

Eight pickups sit on the racing line — one of each kind per lap — drawn as a coloured ring with its
letter. Drive through one and it fires automatically, then the spot goes dark for ten seconds:

| Ring | Pickup | Effect |
| ---- | ------ | ------ |
| `S` blue | speed | the collector only, ×1.5 top speed for 4 s |
| `G` gold | global rush | **everyone** ×2 top speed for 4 s — really fast |
| `P` green | sticky | drops a puddle behind you; rivals who drive into it are slowed to ×0.45 |
| `+` pink | life | one extra life, up to 9 |
| `B` red | bomb | crashes one random other car |
| `D` cyan | shield | absorbs the next crash (6 s) — the life is not spent |
| `F` periwinkle | ghost | pass through cars and blocks for 3.5 s |
| `Z` pale yellow | lightning | everyone else stuck at ×0.45 for 3 s |

Cars wear their state: gold ring and triangle for a boost, green for stuck, cyan for a shield,
violet for a ghost. A silver `SUPER SPEED` banner counts down the global rush. Online, power-ups are part of the host's
simulation and arrive in snapshots, so clients see the same pickups, puddles and timers.

![Power-ups in play](docs/powerups.png)

![Shield, ghost, boost and slow](docs/powerups_effects.png)

All the feel numbers — zone count, pickup radius, respawn, durations, factors, puddle size and
lifetime — live in `PowerUpTuning` in `src/racing/config/tuning.py`.

### Hot potato mode

`MODE  HOT POTATO` in setup turns every car into a hot potato: **touching another car or a block
explodes both cars** instead of bouncing off, and the crash costs a life as usual. The mode travels
with the match — online the host decides it and clients follow — and the HUD shows `HOT POTATO` for
the whole race so nobody is surprised by the first bump.

![Hot potato explosion](docs/hot_potato.png)

## Neural drivers (training)

Press `T` in the race setup to open the training screens. A small feed-forward network drives a car:

- **inputs (7):** its speed, its rotation relative to the racing line, and five rangefinder points at
  −52°, −26°, 0°, +26°, +52° ahead (normalised to the probe length);
- **hidden layers:** 12 then 8, `tanh`;
- **outputs (4):** accelerate, brake, left, right.

Training is evolutionary rather than back-propagated: each generation races a population of
networks in heats (`CARS AT ONCE` at a time), scores each car, and breeds the survivors with
elitism, tournament selection, crossover and mutation. The setup screen chooses the map, heat size,
population, generations, seconds per heat, power-ups on/off, hot-potato mode, **vision**, **goal**,
and whether to resume from the newest saved network. `MAP` also has a **RANDOM EACH GENERATION** setting: every generation
draws a different circuit (never the same one twice in a row), which is how a network learns to
drive rather than to memorise one layout.

### Vision

`VISION` decides what the network can see, and therefore how big it is:

| Vision | Inputs | Senses |
| --- | --- | --- |
| `ROAD ONLY` | 7 | speed, rotation, five rangefinders |
| `ROAD + POWER-UPS` | 14 | the above, plus nearest ready pickup (angle, distance), nearest puddle (angle, distance), and its own boost / shield / ghost timers |

The wide layout is what makes power-ups *strategic*: a seven-input driver can only drive the line and
take whatever it happens to hit; a fourteen-input driver can steer for a pickup, avoid a puddle, or
hunt when it is shielded. Saved networks remember their layout, and `RESUME FROM` skips a network
bred with the other vision instead of failing.

### Goal

`GOAL` decides what the score rewards. Weights are fractions of a lap so every map judges behaviour
the same way:

| Goal | Score | Notes |
| --- | --- | --- |
| `NORMAL` | distance + 6 %/s in front + 15 %/kill + 5 %/pickup − 25 %/life lost | finishers rank by time above everyone |
| `KILLING` | distance ×0.4 + 2 %/s in front + 80 %/kill + 10 %/pickup − 8 %/life lost | hunt rivals: bombs and hot-potato contact pay, crashing is cheap |
| `SAFE` | distance ×0.5 + 10 %/s in front + 8 %/pickup − 150 %/life lost + 35 %/life held | surviving outranks winning; kills pay nothing |
| `CLOSE` | distance ×0.5 + 3 %/s in front + 120 %/s within 450 px of a rival + 5 %/pickup − 50 %/life lost | pack racing: keeps a rival in reach instead of running away |

**Every goal pays for power-ups actually used** — each pickup scores 5–10 % of a lap depending on the
goal — so driving through a zone is worth points in itself, not only through what the pickup does.
With the wide vision the network can aim for a zone; with the narrow one it still gets paid for
happening to take it. The champion's pickup count shows in the preview stats, and the run's total
appears on the results screen.

`NORMAL` and `KILLING`/`SAFE` also differ in what "winning" means: only `NORMAL` gives the huge
time-based finisher bonus — the others score the race itself, so a clean surviving lap can beat a
risky win. The formula for the selected goal is printed on the setup screen.

`CLOSE` exists for a different reason: a bot bred to win drifts off into the distance and the race
stops being a race. Trained with `CLOSE`, the champion is paid for every second it keeps another car
inside 450 px, so the driver you meet on track stays in the fight and gives you a chance instead of
disappearing over the horizon. Reach for it when training bots to play *against* people.

A car is scored as

**distance + 6 % of a lap per second spent in front + 15 % of a lap per kill − 25 % of a lap per life lost**

and finishers rank above everyone by time. The bonuses are what make it *race* rather than just
drive: leading pays, taking a rival out pays, and losing your own life (there are three) costs
about a quarter of a lap, so a network that wins by crashing out usually ends up behind one that
stays clean. Kills are attributed to the car that caused the crash — a bomb names its thrower, and a
hot-potato contact names both cars. Every term is scaled by that map's lap length, so a short oval
and a long circuit weigh the same.

Heats default to 25 seconds, which on a typical circuit is three to four laps: the population sees a
large stretch of track per generation instead of just the first corner. With random maps, `best` and
`mean` are scores on that generation's own circuit (shown next to it), so compare generations on the
same map rather than across maps of different lengths.

The best network of every generation is written to `saved_networks/`, and its solo run is recorded to
`saved_recordings/` as a replay: `ENTER` on the results screen plays it back with the camera
following the champion. Training runs inside the game at roughly **1100 simulation steps per second
with eight cars** (about 18× real time), because the rangefinders sample a precomputed road grid
instead of asking the track for the nearest point on every probe.

A trained network can be *watched thinking*. `ENTER` on the training results screen replays the
champion **racing its rivals** — the champion in blue, the other cars in red — with the live
power-ups exactly as they were: pickup zones, sticky puddles, boost/shield/ghost glows and the
global rush banner. A compact horizontal view of the network sits in the top-right corner: the
seven inputs (`S`, `T`, five `RAY`s), every connection coloured by weight (blue positive, red
negative), nodes shaded by activation, the four outputs as bars, and the throttle/steer being
produced at that instant. Bottom-left tracks the champion's numbers — **speed, progress in laps,
kills, lives lost** — and `V` hides or shows the network panel.

The live training view is the same thing: the actual heat rendered with cars, power-ups and the
network of whichever car is leading, so you can watch the population learn in the same picture you
use to judge the champion.

![Watching the network activate](docs/network_preview.png)

![Training](docs/training.png)

![Training setup](docs/training_setup.png)

![Training results](docs/training_results.png)

![Random maps, generation by generation](docs/training_random.png)

## Sound

Most cues are synthesised from scratch (`scripts/gen_sounds.py` writes them); the engine loops are
cut from a recorded take. Everything the game ships in `assets/sounds/` is reachable from a trigger in
the code — the mapping is deliberately explicit:

| Cue | When |
| --- | --- |
| `countdown`, `go` | the 3-2-1 before a race |
| `lap`, `finish` | crossing the line, winning |
| `crash`, `explosion` | hitting a wall, off-screen, bombs, hot-potato |
| `pickup`, `pickup_power`, `pickup_shield`, `pickup_ghost`, `life` | the eight power-up kinds (speed/global/lightning → `pickup_power`, sticky/bomb → `pickup`) |
| `engine_0` … `engine_2` | the car engine: three pitch variants (idle / mid / top) of one recorded engine loop, picked in steps by the leader's smoothed RPM and crossfaded between bands |
| `ui_move`, `ui_select`, `ui_back` | menu navigation |

`tests/test_audio.py::test_every_shipped_sound_has_a_trigger` parses the scenes plus the pickup,
crash and engine maps and fails if any file in `assets/sounds/` stops being playable, so an asset
cannot quietly become dead weight.

The engine is the one part that is not synthesised: it comes from **“Car Accelerating2”** by
**enric592** on [Freesound](https://freesound.org/people/enric592/sounds/185726/) — a car motor
accelerating in a car park — licensed **CC-BY 4.0**. The steadiest second of the take is
pitch-shifted into three bands. The note follows the wheels through a 0.6 s lag, so a car that
reaches top speed in half a second still sweeps audibly through all three bands instead of jumping
straight to the top one; each loop's seam is crossfaded so it repeats without a click. If you redistribute the game, the attribution
line is *“Car Accelerating2 by enric592, freesound.org/s/185726/, licensed CC BY 4.0”* — it is also
recorded in [assets/sounds/CREDITS.md](assets/sounds/CREDITS.md).

The mixer is asked for a small mono format before `pygame.init()`, and if no audio device exists the
game starts silently — audio is presentation only, so no rule ever reads it.

`M` mutes during a race (the HUD shows `MUTED`), `F2` toggles from any screen. To change a non-engine cue, edit
`src/racing/audio/synth.py` and rerun `uv run python scripts/gen_sounds.py`. To rebuild the engine
loops from the recorded source, run `uv run python scripts/make_engine_loops.py`.

## Multiplayer (LAN)

Setup has a `NETWORK` row. A host chooses `HOST`; its lobby announces the game on the local network
and shows the address to share. Clients choose `JOIN` and pick the game from the list that appears
by itself (`UP`/`DOWN`, then `ENTER`), with `M` to type a host address if the network blocks
broadcast. The host presses `ENTER` to start.

The host simulates the race and publishes snapshots 20 times a second; each client sends its input
30 times a second and draws the host's state. The host is P1 and up to three clients join as P2-P4.
The host owns the match settings: the map, a single race or a best-of-3/5 series, and `C` still
edits its own keys (every client edits its own on its machine). In a race the host can press `R` to
restart the round and both sides line up again; on the results screen `ENTER` starts the next series
round on a new random map and `R` starts a new match, with clients following automatically. Announcements ride on UDP port 7778, the game session on 7777;
both machines must be on the same network and the host's firewall must allow incoming connections
for Python. The wire format, sequencing, stale-data policy, discovery and validation rules live in
`src/racing/net/` and are documented in `GUIDELINES.md` §10.

![Finding a game](docs/discovery.png)

![Multiplayer client](docs/net.png)

## Quality gates

```bash
uv run ruff check . && uv run ruff format --check .
uv run pytest -q
uv run pytest --cov=racing --cov-report=term
```

`tests/test_architecture.py` is part of the suite and enforces the structure rather than trusting it:
every module is **under 200 lines**, imports only point at equal or lower layers, pygame stays out of
the rules packages, and the required patterns from the design deck (Game Loop, FSM, Command,
Observer/Event Queue, Flyweight, Type Object, Component) are still wired in.

## Repository map

Where everything lives, and what each part contains. Every package under `src/racing/` has its own
`README.md` with the details of the files and the invariants it keeps.

```
repo root
├── src/racing/            the game package — packages listed in the table below
│   ├── app.py             Game: window, fixed-step loop, scene switching, shared services
│   ├── track_select.py    live map list, RANDOM entry, baked-map cache (a Game mixin)
│   └── __main__.py        entry point for `uv run racing`
├── tests/                 pytest suite, one file per module; runs headless
├── scripts/               asset generators (tracks, sound cues, engine loops)
├── assets/                shipped data: sprites/, tracks/, sounds/ (+ CREDITS.md)
├── docs/                  screenshots referenced by this README
├── pdf/                   course presentation decks this design follows
├── saved_tracks/          user data: maps created in the editor
├── saved_networks/        user data: evolved drivers (training output)
├── saved_recordings/      user data: champion replays (training output)
├── controls.json          user data: per-player key bindings
├── GUIDELINES.md          the design/coding contract, patterns and quality gates
├── PATTERNS.md            pattern-by-pattern walkthrough: where each one lives and how it works
├── pyproject.toml         dependencies, entry point, ruff/pytest configuration
└── .python-version        3.13 (see GUIDELINES §1 about the pygame wheel)
```

| Package | Contains | Details |
| --- | --- | --- |
| [`core/`](src/racing/core/README.md) | `Vec2`, `FiniteStateMachine`, `EventBus`, `Intent` | shared vocabulary, pygame-free |
| [`config/`](src/racing/config/README.md) | `settings.py` (window, paths, ports), `tuning.py` (feel numbers with units) | every constant lives here |
| [`world/`](src/racing/world/README.md) | tile maps, track/racing line, JSON loader, spline builder, random circuits, camera | how maps are made and stored |
| [`physics/`](src/racing/physics/README.md) | arcade car body, substepped integration, collision detect/resolve | pure maths, no rules |
| [`entities/`](src/racing/entities/README.md) | `Car` (body + lives + behaviour FSM), `Brain` protocol | composition over inheritance |
| [`gameplay/`](src/racing/gameplay/README.md) | race rules, power-up director, best-of-N series, camera focus | the only rules owner |
| [`controls/`](src/racing/controls/README.md) | command schemes, keyboard driver, player lineup + persistence | remappable input |
| [`render/`](src/racing/render/README.md) | renderer, baked map surface, sprite atlas (flyweight), HUD, effects, network panel | presentation only |
| [`audio/`](src/racing/audio/README.md) | synthesized cues, recorded engine loops, mixer + mute | optional, never read by rules |
| [`ai/`](src/racing/ai/README.md) | neural networks, neuroevolution, training loop, replay data | **network architecture, perception, goals** |
| [`net/`](src/racing/net/README.md) | UDP protocol, host/client sessions, LAN discovery | the only code with sockets |
| [`scenes/`](src/racing/scenes/README.md) | one module per screen + drawing helpers | screen flow and keys |

### Where the data lives

| Path | Contents | Written by |
| --- | --- | --- |
| `assets/tracks/*.json` | bundled circuits (ring, oval, dumbbell) | `scripts/gen_track.py` |
| `assets/sprites/` | car atlas (`sportscar_4colors.json` + `.png`, 4 palettes × 36 rotations) | derived from the NES sheet |
| `assets/sounds/` | 14 synthesized cues + 3 engine loops | `scripts/gen_sounds.py`, `scripts/make_engine_loops.py` |
| `saved_tracks/` | maps made in the editor | the game (never by tests) |
| `saved_networks/` | evolved drivers, `gen_NNN.json` | training screens |
| `saved_recordings/` | champion replays, `gen_NNN.json` | training screens |
| `controls.json` | per-player key bindings | controls screen |
| `docs/` | screenshots used by this README | manual |
| `.venv/`, `.uvcache/`, `__pycache__/` | generated, safe to delete | uv / Python |

The game's own code never deletes or rewrites your `saved_*` files or `controls.json`; treat them as
user data. The only way a generated map reaches disk is the editor's explicit **S = save and play**.

### Entry points and scripts

| Command | Does |
| --- | --- |
| `uv run racing` (or `python -m racing`) | start the game |
| `uv run pytest` | headless test suite |
| `uv run python scripts/gen_track.py` | rewrite the three bundled tracks |
| `uv run python scripts/gen_sounds.py` | rewrite the synthesized sound cues |
| `uv run python scripts/make_engine_loops.py --source <recording>` | rebuild the engine loops from the recorded take |

### Tests and structure

`tests/` mirrors the packages (`test_<module>.py`), builds synthetic tracks in `tests/helpers.py`, and
runs entirely headless (`SDL_VIDEODRIVER=dummy`). `tests/test_architecture.py` enforces the structure
instead of trusting it: module size (< 200 lines), import direction, the pygame boundary, and the
presence of the required design patterns.

The dependency direction is one-way (`core` → `world`/`physics` → `entities` → `gameplay` →
`controls`/`render` → `scenes` → `app`); pygame is confined to the app shell, input, rendering,
scenes and the audio mixer, and the rules packages import plain Python only. See
[GUIDELINES.md](GUIDELINES.md) for the rules this code is held to.

### Documentation map

| Document | For |
| --- | --- |
| this README | playing the game, features, controls, where things are |
| `src/racing/README.md` + per-package READMEs | what each package owns, its files and invariants |
| `assets/sounds/CREDITS.md` | sound provenance and licences |
| [GUIDELINES.md](GUIDELINES.md) | architecture rules, pattern verdicts, FSM/collision/event/networking decisions, gates |
| [PATTERNS.md](PATTERNS.md) | for every pattern: the code locations, the mechanics (with snippets) and the tests that enforce it |

## Random maps

Generated circuits are available in three places:

- **Race setup** — press `G`: a fresh circuit is built and selected immediately. Generated maps are
  **session-only**: they are never written to `saved_tracks/`, and there is only ever one generated
  slot — pressing `G` again replaces it rather than piling up `Random Circuit 1, 2, 3…`.
- **Map editor** — press `G`: the current draft is replaced with a generated circuit you can reshape
  and then keep with `S`, which saves it to `saved_tracks/` like any hand-drawn map. Saving is the
  only way a generated circuit reaches the disk.
- **Training setup** — press `G`: four generated circuits join the pool, so `MAP: RANDOM EACH
  GENERATION` keeps drawing fresh tracks instead of the same bundled ones.

A generated circuit is a polar spline loop, `r(θ) = base · (1 + Σ aₖ·cos(kθ + φₖ))` with a couple of
random harmonics, sampled into 12–18 waypoints and pushed through the same builder the editor uses.
Because `r(θ) > 0` the loop never crosses itself; layouts shorter than 2.2 kpx or with a waypoint too
close to the wall are rejected and regenerated. Blocks are placed along the lap, off the racing line.

![Four generated circuits](docs/random_circuits.png)

Each map is a smooth loop with one to three blocks. If you want hairpins or crossings, generate one
and edit it — the waypoints are ordinary editor points.

The race setup's `TRACK` row also ends with a **`RANDOM`** entry: pick it and every race draws a
different map (never the same one twice in a row), including the session's generated circuit. When a
series is selected the row shows `RANDOM EACH ROUND` instead, which is the same idea per round.

## Regenerating the tracks

```bash
uv run python scripts/gen_track.py   # rewrites assets/tracks/*.json
```

Track shapes are Catmull-Rom control points in the script; obstacles are single tiles stamped beside
the racing line.

## Assets and credits

| Asset | Where | Provenance / licence |
| --- | --- | --- |
| Car sprites | `assets/sprites/sportscar_4colors.json` + `.png` | Ripped from the NES *Micro Machines* sprite sheet for coursework only: <https://www.spriters-resource.com/nes/micromachines/> — the atlas is derived from it (4 palettes × 36 rotations) |
| Synthesized cues | `assets/sounds/*.wav` (14) | Generated by `src/racing/audio/synth.py`; no third-party licence |
| Engine loops | `assets/sounds/engine_0…2.wav` | Derived from **“Car Accelerating2”** by enric592 on Freesound, **CC-BY 4.0** — attribution required: *“Car Accelerating2 by enric592, freesound.org/s/185726/, licensed CC BY 4.0”* |
| Bundled tracks | `assets/tracks/*.json` | Generated by `scripts/gen_track.py` |

Full sound provenance and the attribution text are in
[`assets/sounds/CREDITS.md`](assets/sounds/CREDITS.md); the audio package is documented in
[`src/racing/audio/README.md`](src/racing/audio/README.md).
