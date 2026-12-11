# `config/` — paths and every tunable number

Two files, deliberately separate concerns:

- `settings.py` — the environment: window size (1280×720), loop timing
  (`FPS = 60`, `STEP = 1/60 s`, `MAX_FRAME_DT`), asset roots (overridable with
  the `RACING_ASSETS` env var) and **where every kind of file lives**: bundled
  tracks, sprites, sounds, plus the user-data paths (`saved_tracks/`,
  `saved_networks/`, `saved_recordings/`, `controls.json`). UDP ports are here
  too: game `7777`, discovery `7778`.
- `tuning.py` — every number that changes how the game *feels*, as frozen
  dataclasses with units:

| Dataclass | Controls |
| --- | --- |
| `CarTuning` | acceleration/brake/reverse, top speed, steering rate and speed reference, lateral grip (drift), drag, collision radius, kerb grace, sprite scale |
| `RaceRules` | laps to win (3), lives (3), countdown (3 s), respawn delay, off-screen grace, results freeze |
| `PowerUpTuning` | zone count (8, one per kind), pickup radius/respawn, boost/global/shield/ghost/lightning durations and multipliers, puddle lifetime/radius/slow, life cap |
| `CameraTuning` | follow smoothing and the lead needed to switch focus cars |
| `EffectsTuning` | slip thresholds, mark/smoke intervals and lifetimes, wheel offsets |

Rules: no magic numbers elsewhere (GUIDELINES G-P6.2 / G-S6); a new number that
changes feel goes here with a unit and a comment. Scenes may read settings, but
only this package decides paths.
