# `scenes/` — one module per screen

Every screen implements the tiny `Scene` protocol (`base.py`):
`handle_event(event)`, `update(dt)`, `draw(surface)`. The app loop does nothing
else. Scenes own their input mapping, their audio blips and their transitions
(`game.change_scene(...)`), and they may import anything from the layers below.

## Screen flow

```
title ──ENTER──> setup ──ENTER──────────> race ──finish──> results ──> next round / setup
                   │  ├─ C ──> controls (remap keys)
                   │  ├─ M ──> editor   (waypoints, blocks, save; G generates a circuit)
                   │  ├─ T ──> training setup ─> training run ─> training results ─> preview
                   │  └─ network mode host/join ──> lobby (LAN discovery, address entry)
                   └─ ESC ──> title
```

## Files

| File | Screen / role |
| --- | --- |
| `base.py` | `Scene` protocol, `draw_centered`, `draw_dim`, shared menu key sets |
| `title.py` | title screen |
| `setup.py` + `setup_layout.py` + `setup_draw.py` | race setup: track (incl. RANDOM), series, mode, network, bots, bot brain, players |
| `controls.py` | per-player key rebinding, conflict validation, save |
| `editor.py` + `editor_draw.py` | map editor: waypoints, blocks, rename, generate, save & play |
| `race_scene.py` + `race_entries.py` + `race_networking.py` + `race_presentation.py` | the race: composition, grid/bot helpers, host/client halves, drawing + HUD + audio feedback |
| `results.py` + `results_draw.py` | standings and series results |
| `lobby.py` + `lobby_ui.py` | network lobby: host, discovery list, address entry, client join |
| `training_setup.py` | training control panel (map, cars, population, generations, seconds, vision, goal, resume) |
| `training_run.py` | live training view: real race, HUD, network panel of the leading brain |
| `training_results.py` | per-generation results, then the champion preview |
| `preview.py` + `preview_draw.py` | watch the generation champion race rivals with its live activations |
| `training_common.py` | constants and helpers shared by the training screens |

## Conventions

- Input: menu keys go through `commands.MENU` or the `MENU_*_KEYS` sets; every
  key that navigates plays `ui_move` / `ui_select` / `ui_back`.
- Drawing helpers (`*_draw.py`) take the scene state and a surface; they never
  hold game state, and they avoid importing the scene class at runtime (use
  `TYPE_CHECKING`) to keep imports acyclic.
- Scene-to-scene imports are lazy (inside the handler) where a scene would
  otherwise create an import cycle.
- A scene never opens files or sockets directly: it asks `Game`, `TrackLoader`,
  `net/` or the training package.
