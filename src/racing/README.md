# `racing`: the game package

Part of the repository; the overview is in the [root README](../../README.md). For a one-page map from concept to file, see [SYSTEMS.md](../../SYSTEMS.md).

This directory holds the whole game. Dependencies point one way, so a package may only import the
ones below it. The order and the exact rules are in [GUIDELINES.md](../../GUIDELINES.md) §2, and
`tests/test_architecture.py` enforces them.

```
core and config            Vec2, FSM, event bus, Intent, tuning values
  world and physics        maps and splines, arcade body and collisions
    entities               Car (body, lives, behaviour FSM), Brain protocol
      gameplay             race rules, power-ups, series, camera focus
        controls, render, ai, audio, net   input, drawing, bots, sound, multiplayer
          scenes           one module per screen
            app            fixed-step loop and scene switching
```

| Package | What it owns | Read this for |
| --- | --- | --- |
| [`core/`](core/README.md) | `Vec2`, `FiniteStateMachine`, `EventBus`, `Intent` | the shared vocabulary and the events |
| [`config/`](config/README.md) | window, paths, ports, and every tunable number | changing how the game feels |
| [`world/`](world/README.md) | tile maps, racing line, loader, spline builder, random circuits, camera | maps and the track file format |
| [`physics/`](physics/README.md) | arcade car body and collisions | handling and the driving model |
| [`entities/`](entities/README.md) | the car and the driver protocol | car state and the behaviour FSM |
| [`gameplay/`](gameplay/README.md) | race rules, power-ups, series, camera focus | laps, lives, power-ups, replicated state |
| [`controls/`](controls/README.md) | key bindings and the player lineup | remapping keys |
| [`render/`](render/README.md) | renderer, sprite atlas, HUD, effects, network panel | how a frame is drawn |
| [`audio/`](audio/README.md) | sound cues, engine loops, mixer and mute | sound |
| [`ai/`](ai/README.md) | networks, evolution, training, replays | how the bots work |
| [`net/`](net/README.md) | UDP protocol, sessions, LAN discovery | multiplayer internals |
| [`scenes/`](scenes/README.md) | one module per screen | screen flow and transitions |

Two modules sit at the top level: `app.py` holds `Game`, the fixed-step loop and the shared services
(window, audio, tracks, lineup), and `track_select.py` holds the live map list, the `RANDOM` entry and
the baked map cache. `__main__.py` is the entry point for `uv run racing`.

## How a tick flows

1. `Game._frame` polls input, advances the accumulator in fixed 1/60 s steps and draws once.
2. The current scene turns events into commands or intents, then calls `Race.update(dt, intents)`.
3. `Race` steps physics, applies the rules, runs the power-up director, checks laps and lives, and
   publishes events.
4. The scene drains the event bus into messages, effects and audio, and the renderer draws the state.

## Repository layout

```
repo root
├── src/racing/       this package; each subpackage has its own README (table above)
├── tests/            pytest suite, one file per module, runs headless
├── assets/           sprites, tracks and sounds, plus CREDITS.md
├── screenshots/      images used by the root README
├── pdf/              the course decks the design follows
├── saved_tracks/     user data: maps made in the editor
├── saved_networks/   user data: evolved drivers, written by the training screens
├── saved_recordings/ user data: champion replays
├── controls.json     user data: per-player key bindings
├── GUIDELINES.md     the design and coding contract, with the quality gates
├── PATTERNS.md       where each design pattern lives and how it is used
└── pyproject.toml    dependencies, entry point, ruff and pytest configuration
```

The game never deletes or rewrites the `saved_*` folders or `controls.json`. A generated map only
reaches disk through the editor's `S`. Paths for all of these come from
[`config/settings.py`](config/README.md).

## Development

```bash
uv run ruff check . && uv run ruff format --check .
uv run pytest -q
uv run pytest --cov=racing --cov-report=term
```

Tests mirror the packages and run headless. `tests/test_architecture.py` enforces module size (under
200 lines), import direction, the pygame boundary and the presence of the required patterns, so a
structural regression fails the suite instead of going unnoticed.

## Layering rules that matter when adding code

- Rules packages (`core`, `world`, `physics`, `entities`, `gameplay`, `ai`, `net`) import no pygame.
  That is what keeps the tests headless and fast.
- `gameplay` is the only place that may change race state. Other layers read it and react to events.
- Scenes are the only layer that knows both the rules and the presentation; they wire the two together.
- No module reaches 200 lines. When a file starts doing two jobs, it gets split the way the packages
  already are (see `gameplay/race*.py` or `scenes/training*.py`).
