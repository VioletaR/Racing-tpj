# `render/`: presentation

Part of the [racing package](../README.md); repository overview in the [root README](../../../README.md).

Draws the simulation and never changes it. All pygame drawing for a race lives here; menus draw
themselves in [scenes/](../scenes/README.md).

| File | Role |
| --- | --- |
| `renderer.py` | one race frame: baked map blit, ground power-ups, skid marks, cars, air effects, then the HUD |
| `track_surface.py` | bakes the whole circuit into one world-sized surface once per map; the renderer only blits the camera rect |
| `sprites.py` | `CarAtlas`: loads 4 palettes × 9 frames (one rotation quadrant), derives the full 36-frame set at load and caches per path and scale |
| `hud.py` | standings with lives, race clock and countdown, lap info, event messages |
| `effects.py` + `particles.py` | drift feedback: skid marks on the ground, tyre smoke above; particle records live in `particles.py` |
| `powerups.py` | world-space pickup, puddle and global-rush visuals |
| `network_panel.py` | compact 440 × 152 panel used by the race, training and preview scenes |

## The sprite atlas

The source sheet holds one 90-degree quadrant per palette, nine frames every 11.25 degrees. The other
three quadrants are derived at load time by exact 90-degree turns, which is lossless for pixel art, so
a race never calls `transform.rotate`. `frame_index(heading)` turns a heading into one of the 36
frames and `frame(palette, heading)` looks it up. The class-level cache is keyed by
`(path, scale)`, so every car in every scene shares one atlas, and the four palettes (blue, green,
orange, white) come from the same sheet. Rivals in the training preview are drawn with a red tint,
which is cached on the atlas as a separate palette entry.

## Effects

`effects.py` owns the emission rules and `particles.py` owns the data. A car leaves skid marks once
its sideways slip passes `EffectsTuning.drift_lateral` and tyre smoke past `smoke_lateral`, both only
above `min_speed`. Marks and puffs are stored in capacity-capped lists (`MAX_MARKS = 600`, `MAX_SMOKE
= 140`) and blasts in `MAX_BLASTS = 24`, so a long drift cannot allocate without bound. Marks are
drawn before the cars and smoke after them, which is what gives the depth.

## The network panel

The panel draws one forward pass: input nodes (7 or 14 depending on the layout), the two hidden
layers, four output bars and the resulting throttle and steer. Connections are coloured by weight,
positive in blue and negative in red, and nodes are shaded by activation. It reads the activations
produced by `ai/preview.py` and never recomputes the network itself.

Tests: `test_effects.py`, `test_sprites.py`.
