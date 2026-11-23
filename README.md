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

In race: `P` pause · `R` restart · `F1` debug overlay · `ESC` back to setup.

## Series

Pick `BEST OF 3` or `BEST OF 5` in the setup screen and a single race becomes a series: every round
is raced on a random map (never the same as the previous one), wins are tallied, and the first player
to the majority — 2 of 3, or 3 of 5 — takes the series. The round screen shows the score; `ENTER`
starts the next round, `R` starts a fresh series, `ESC` goes back to setup.

![Series result](docs/series.png)

## Power-ups

Five pickups sit on the racing line, each drawn as a coloured ring with its letter. Drive through
one and it fires automatically, then the spot goes dark for ten seconds:

| Ring | Pickup | Effect |
| ---- | ------ | ------ |
| `S` blue | speed | the collector only, ×1.5 top speed for 4 s |
| `G` gold | global rush | **everyone** ×2 top speed for 4 s — really fast |
| `P` green | sticky | drops a puddle behind you; rivals who drive into it are slowed to ×0.45 |
| `+` pink | life | one extra life, up to 9 |
| `B` red | bomb | crashes one random other car |

Boosted cars get a gold glow and a triangle in the standings; a green dot means a car is stuck. A
yellow `SUPER SPEED` banner counts down the global rush. Online, power-ups are part of the host's
simulation and arrive in snapshots, so clients see the same pickups, puddles and timers.

![Power-ups in play](docs/powerups.png)

All the feel numbers — zone count, pickup radius, respawn, durations, factors, puddle size and
lifetime — live in `PowerUpTuning` in `src/racing/config/tuning.py`.

### Hot potato mode

`MODE  HOT POTATO` in setup turns every car into a hot potato: **touching another car or a block
explodes both cars** instead of bouncing off, and the crash costs a life as usual. The mode travels
with the match — online the host decides it and clients follow — and the HUD shows `HOT POTATO` for
the whole race so nobody is surprised by the first bump.

![Hot potato explosion](docs/hot_potato.png)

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

## Layout

```
src/racing/
  app.py          window, fixed-step loop, scene switching, shared assets
  scenes/         title / setup / controls / editor / race / results screens
  config/         settings (window, paths) and tuning (car feel, rules, camera, effects)
  core/           Vec2, FSM, event bus, Intent
  entities/       Car (body + lives + behaviour FSM), Brain protocol
  physics/        arcade integration, collision detection and resolution
  world/          tilemap, track (racing line + arc lengths), JSON loader, track builder, camera
  gameplay/       race rules (laps, lives, elimination, finish), power-ups, best-of-N series
  controls/       key bindings and player schemes, lineup, keyboard driver
  render/         renderer, baked track surface, sprite atlas, HUD, effects
assets/
  sprites/        NES car atlas (4 palettes, 9 rotations per quadrant)
  tracks/         bundled tracks (ring, oval, dumbbell) — shipped data
saved_tracks/     maps created in the editor (your data, never overwritten by tooling)
controls.json     your key bindings, written by the controls screen
```

The dependency direction is one-way (`core` → `world`/`physics` → `entities` → `gameplay` →
`controls`/`render` → `scenes` → `app`); nothing below `scenes` imports pygame. See
[GUIDELINES.md](GUIDELINES.md) for the rules this code is held to.

## Regenerating the tracks

```bash
uv run python scripts/gen_track.py   # rewrites assets/tracks/*.json
```

Track shapes are Catmull-Rom control points in the script; obstacles are single tiles stamped beside
the racing line.

## Assets

Car sprites are ripped from the NES version of the game and are used for coursework only:
<https://www.spriters-resource.com/nes/micromachines/>
