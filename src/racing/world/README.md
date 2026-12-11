# `world/` — maps and space

Everything about where the race happens, independent of rules and drawing.

## The track pipeline

```
waypoints (tiles)                    TrackDraft          editor / generator / scripts
    │ build_payload (spline.stamp, 2.7-tile road radius)
    ▼
JSON payload                         {name, tile_size, legend, grid, spawns,
    │ loader.build_track              road_half_width, centerline, editor{…}}
    ▼
Track                                tiles · spawns · centerline · length · half_width
```

| File | Role |
| --- | --- |
| `spline.py` | tile-grid constants (50×33 tiles of 48 px), `catmull_rom`, closed `sample_curve`, `tangent`, `stamp`, `obstacle_tile`, `resample`; no track semantics |
| `track_builder.py` | `TrackDraft` (waypoints + blocks in tile space) → `build_payload`: stamps the road, orders spawns behind checkpoint 0, resamples a 20 px centerline and embeds editor metadata |
| `loader.py` | JSON ↔ `Track`, all validation; `load_tracks` skips a single malformed file instead of taking the game down; `save_track` keeps names and filenames unique |
| `track.py` | immutable `Track`: tile map, spawns, racing-line points, total length, `distance_at` (windowed nearest-line search), `point_at`, `is_on_road` |
| `tilemap.py` | tile grid; surfaces are `void`, `road`, `obstacle`; `SOLID` answers the physics |
| `camera.py` | pure camera: target position → smoothed view rect; never mutates entities; sticky focus with `switch_margin` |
| `generator.py` | random circuits: polar spline loop `r(θ)` with harmonics (never self-intersecting), retried until playable |

## Track JSON

| Key | Meaning |
| --- | --- |
| `name` | display name |
| `tile_size` | 48 px |
| `legend` | symbol → surface name (`void`, `road`, `obstacle`) |
| `grid` | 33 rows of 50 tile characters |
| `spawns` | four `{x, y, heading}` positions behind the start line |
| `road_half_width` | px, used by physics for off-road detection |
| `centerline` | resampled racing line (`x, y` px) for progress and AI rangefinders |
| `editor` | `control_points` (tile waypoints) + `obstacles` so the editor can reload its draft |

Bundled maps live in `assets/tracks/`; maps made in the editor go to
`saved_tracks/` (user data). The generator and editor feed the same builder, so
every map is equally valid. Tests: `test_world.py`, `test_tracks.py`,
`test_track_builder.py`, `test_generator.py`.
