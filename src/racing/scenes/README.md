# `scenes/`: one module per screen

Part of the [racing package](../README.md); repository overview in the [root README](../../../README.md).

Every screen implements the `Scene` protocol from `base.py`: `handle_event(event)`, `update(dt)` and
`draw(surface)`. The app loop in `app.py` does nothing else. Scenes own their input mapping, their
audio feedback and their transitions through `game.change_scene(...)`.

## Screen flow

```
title --ENTER--> setup --ENTER----------> race --finish--> results --> next round / setup
                   |  |- C -> controls (remap keys)
                   |  |- M -> editor   (waypoints, blocks, save; G generates a circuit)
                   |  |- T -> training setup -> training run -> training results -> preview
                   |  '- network mode host/join -> lobby (LAN discovery, address entry)
                   '- ESC -> title
```

The race screen has three modes sharing one presentation: local play, host and client. The host owns
the simulation, the client sends input and adopts snapshots; `net/README.md` describes the protocol.
The setup screen's `NETWORK` row picks the mode, and the host lobby starts the match.

## Files

| File | Screen or role |
| --- | --- |
| `base.py` | `Scene` protocol, `draw_centered`, `draw_dim`, shared menu key sets |
| `title.py` | title screen |
| `setup.py` + `setup_layout.py` + `setup_draw.py` | race setup: track, series, mode, network, bots, bot brain, players |
| `controls.py` | per-player key rebinding with conflict validation and saving |
| `editor.py` + `editor_draw.py` | map editor: waypoints, blocks, rename, generate, save and play |
| `race_scene.py` + `race_entries.py` + `race_networking.py` + `race_presentation.py` | the race: composition, grid and bot helpers, host and client halves, drawing, HUD and audio feedback |
| `results.py` + `results_draw.py` | standings and series results |
| `lobby.py` + `lobby_ui.py` | network lobby: hosting, discovery list, address entry, client join |
| `training_setup.py` | training control panel |
| `training_run.py` | live training view: the current heat, HUD, network panel of the leading brain |
| `training_results.py` | per-generation results, then the champion preview |
| `preview.py` + `preview_draw.py` | champion racing rivals with its live activations |
| `training_common.py` | constants and setup helpers shared by the training screens |

## Setup rows

The setup screen is a list of rows changed with `LEFT` and `RIGHT`:

| Row | Values |
| --- | --- |
| `TRACK` | every loaded map, then a `RANDOM` entry that draws a map per race |
| `SERIES` | single race, best of 3, best of 5 |
| `MODE` | normal or hot potato |
| `NETWORK` | off, host, join |
| `BOTS` | 0 to 3 neural drivers, shown once a network exists; editable in local play and when hosting |
| `BOT BRAIN` | `NEWEST` or a specific file from `saved_networks/` |
| players | one row per player: colour, enabled, key scheme |

Keys:

| Key | Does |
| --- | --- |
| `UP`, `DOWN` | move between rows |
| `LEFT`, `RIGHT` | change the selected row |
| `SPACE` | add or remove a player |
| `C` | edit the selected player's keys |
| `M` | open the map editor |
| `T` | open the training setup |
| `G` | generate a circuit |
| `ENTER` | start |
| `ESC` | back to the title |

A series with best of 3 or 5 is created when the race starts, and the same settings are shown in the
host lobby. A host's bots fill the grid slots the joined clients leave free, so a two-player network
game can still be a four-car race. The lobby shows how many bots will line up.

The editor uses the mouse for the circuit: click to add a waypoint, drag to move it and right-click to
delete it. `TAB` switches between waypoints and obstacle blocks, `N` renames the map, `G` replaces the
draft with a generated circuit, `C` clears it and `S` saves it to `saved_tracks/` and races it.

During a race: `P` pauses, `R` restarts, `M` mutes, `F1` toggles the debug overlay and `ESC` returns
to setup. On the results screen `ENTER` starts the next series round, `R` starts a fresh series and
`ESC` returns to setup. `F2` mutes from any screen.

## Training screens

`training_setup.py` exposes the options that `EvolutionConfig` takes: map (including random per
generation), cars at once, population, generations, seconds per heat, power-ups, mode, vision, goal
and resume. `ai/README.md` explains what each one does.

`training_run.py` renders the real heat with the HUD and the network panel of whichever car is
leading, and can be sped up or skipped. `training_results.py` lists the last eight generations with
best and mean score, kills and lives lost, then `ENTER` opens the champion preview.

`preview.py` plays a recorded champion race: the champion in blue, rivals in red, the live power-ups
from the recording, the network panel, and `V` toggles the panel. The recordings come from
`ai/recording.py`.

## Conventions

- Menu keys go through `commands.MENU` or the `MENU_*_KEYS` sets, and every navigating key plays
  `ui_move`, `ui_select` or `ui_back`.
- Drawing helpers (`*_draw.py`) take the scene state and a surface. They hold no game state and
  import scene classes only under `TYPE_CHECKING`, which keeps imports acyclic.
- Scene to scene imports are lazy, inside the handler, where a direct import would create a cycle.
- Scenes never open files or sockets themselves; they ask `Game`, the loader in `world/`, `net/` or
  the training package.
