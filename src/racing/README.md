# `racing` — the game package

This directory is the whole game. Everything is layered one way; a layer may
only import the layers below it (see `GUIDELINES.md` §2, enforced by
`tests/test_architecture.py`):

```
core · config            data types, FSM, events, tuning values
  └── world · physics    map/spline/loader, arcade body + collisions
        └── entities     Car (body + lives + behaviour FSM), Brain protocol
              └── gameplay   race rules, power-ups, series, camera focus
                    └── controls · render · ai · audio · net
                          └── scenes     one module per screen
                                └── app  the fixed-step loop
```

| Package | Owns | Details |
| --- | --- | --- |
| [`core/`](core/README.md) | `Vec2`, `FiniteStateMachine`, `EventBus`, `Intent` | deterministic, pygame-free |
| [`config/`](config/README.md) | `settings.py` (paths, window, timing), `tuning.py` (car/rules/camera/power-up/effects numbers) | every magic number lives here |
| [`world/`](world/README.md) | tile maps, track geometry, JSON loader, spline builder, random circuits, camera | map pipeline |
| [`physics/`](physics/README.md) | arcade car body, substepped integration, collision detect/resolve | no rules, no pygame |
| [`entities/`](entities/README.md) | `Car` (body + lives + counters + FSM), `Brain` protocol | players, bots and neural drivers plug in here |
| [`gameplay/`](gameplay/README.md) | `Race` rules, power-ups, best-of-N series, camera focus | the only rules owner |
| [`controls/`](controls/README.md) | command schemes, keyboard driver, player lineup + key persistence | remappable input |
| [`render/`](render/README.md) | renderer, baked track surface, sprite atlas, HUD, effects, network panel | presentation only |
| [`audio/`](audio/README.md) | synthesized cues, recorded engine loops, mixer + mute | optional, never read by rules |
| [`ai/`](ai/README.md) | neural networks, evolution, training loop, replay data | no pygame, no scenes |
| [`net/`](net/README.md) | UDP protocol, host/client sessions, LAN discovery | the only place with sockets |
| [`scenes/`](scenes/README.md) | title, setup, controls, editor, race, results, preview, lobby, training screens | owns input/audio for each screen |
| `app.py` | `Game`: window, clock, fixed-step loop, scene switching, shared services | not a package |
| `track_select.py` | live map list, RANDOM entry, baked-map cache (a `Game` mixin) | not a package |

Entry point: `racing/__main__.py` → `racing.app.main` (`uv run racing`).

The three rules everything else is held to: no pygame below the presentation
line, no upward imports, no file longer than 200 lines. All three are tested,
not just documented — see the [project README](../../README.md) and
[GUIDELINES.md](../../GUIDELINES.md).
