# `render/` — presentation

Draws the simulation; never mutates it. All pygame drawing for the race lives
here (scenes draw menus).

| File | Role |
| --- | --- |
| `renderer.py` | one race frame: baked map blit, ground power-ups, skid marks, cars (nearest-neighbour, integer scale), air effects, then the HUD |
| `track_surface.py` | bakes the whole circuit into one world-sized surface once per map — the renderer only blits the camera rect |
| `sprites.py` | `CarAtlas` **flyweight**: loads 4 palettes × 9 frames (one rotation quadrant), derives the full 36-frame set at load and caches per (path, scale) |
| `hud.py` | standings with lives, race clock/countdown, lap info, event messages |
| `effects.py` + `particles.py` | drift feedback: skid marks on the ground, tyre smoke above; particle records live in `particles.py` |
| `powerups.py` | world-space pickup/puddle/global visuals |
| `network_panel.py` | compact 440×152 panel used by race/training/preview: input nodes (7 or 14), hidden layers, four output bars and `THR/STR` intent |

Rules (GUIDELINES §9): pre-render and cache surfaces (never rotate or scale per
frame per car), nearest-neighbour with integer scale for pixel art, cull to the
camera rect, and keep the camera rect the single source of truth for what is
visible. The panel is the only place that reads network activations for display.
