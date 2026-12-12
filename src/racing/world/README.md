# `world/`: maps and space

Part of the [racing package](../README.md); repository overview in the [root README](../../../README.md).

Everything about where the race happens, independent of rules and drawing. Physics reads the tile
map from here, the rules read the racing line, and the AI samples a coarse version of it. The camera
is here too because it is a pure function of world state.

## The track pipeline

```
waypoints in tiles          TrackDraft          editor, generator
    | build_payload         (spline.stamp, road radius 2.7 tiles)
    v
JSON payload                {name, tile_size, legend, grid, spawns,
    | loader.build_track    road_half_width, centerline, editor{...}}
    v
Track                       tiles, spawns, centerline, length, half_width
```

Every map comes through the same builder. The bundled circuits, a map drawn in the editor and a
generated one are all valid tracks by the time the loader returns.

| File | Role |
| --- | --- |
| `spline.py` | grid constants (50 × 33 tiles of 48 px), `catmull_rom`, closed `sample_curve`, `tangent`, `stamp`, `obstacle_tile`, `resample` |
| `track_builder.py` | `TrackDraft` (waypoints and blocks in tile space) to `build_payload`: stamps the road, places four spawns behind the start, resamples a 20 px centerline and embeds the editor metadata |
| `loader.py` | JSON to `Track` and back, with all validation; `load_tracks` skips a single malformed file instead of failing startup; `save_track` keeps map names and file names unique |
| `track.py` | immutable `Track`: tile map, spawns, racing-line points, length, `distance_at`, `point_at`, `is_on_road` |
| `tilemap.py` | tile grid with `void`, `road` and `obstacle` surfaces; `SOLID` answers the physics |
| `camera.py` | target position to a smoothed view rect; never mutates entities |
| `generator.py` | random circuits: a polar spline loop, retried until playable |

`Track.distance_at` finds the nearest racing-line point with a windowed search around the car's last
known distance, and rescans globally when the hint is more than 250 px off. That keeps progress
queries cheap without losing a car on a self-crossing map.

## Generated circuits

`generator.py` builds a loop in polar form:

```
r(theta) = base * (1 + sum(a_k * cos(k * theta + phi_k)))
```

with two random harmonics chosen from k = 2, 3, 4 and 5, sampled into 12 to 18 waypoints and pushed
through `build_payload`. Because the radius stays positive the loop cannot cross itself. A layout is
rejected and regenerated when the lap is shorter than 2200 px or when a spawn or centerline point
falls off the road, with up to eight attempts. One to three obstacle blocks are placed along the lap,
1.3 to 1.6 tiles off the racing line. The same seed always produces the same circuit.

## Track JSON

| Key | Meaning |
| --- | --- |
| `name` | display name |
| `tile_size` | 48 px |
| `legend` | symbol to surface name (`void`, `road`, `obstacle`) |
| `grid` | 33 rows of 50 tile characters |
| `spawns` | four `{x, y, heading}` positions behind the start line |
| `road_half_width` | px, used for off-road detection |
| `centerline` | resampled racing line in px, used for progress and the AI rangefinders |
| `editor` | `control_points` and `obstacles`, so the editor can reload its draft |

Bundled maps live in `assets/tracks/`; maps made in the editor go to `saved_tracks/`, which is user
data. The camera keeps the focused car in the middle of the view, follows it with exponential
smoothing (`CameraTuning.follow_speed`) and only switches cars when another leads by
`switch_margin`.

Tests: `test_world.py`, `test_tracks.py`, `test_track_builder.py`, `test_generator.py`.
