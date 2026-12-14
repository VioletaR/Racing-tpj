# `config/`: paths and every tunable number

Part of the [racing package](../README.md); repository overview in the [root README](../../../README.md).

Two files with separate jobs.

`settings.py` describes the environment: window size (1280 × 720), loop timing (`FPS = 60`, `STEP =
1/60 s`, `MAX_FRAME_DT` as the spiral-of-death clamp), asset roots (overridable with the
`RACING_ASSETS` environment variable) and the location of every kind of file. User data paths are
derived from the asset root, so `saved_tracks/`, `saved_networks/`, `saved_recordings/` and
`controls.json` sit next to `assets/`. The UDP ports live here too: game 7777, discovery 7778.

`tuning.py` holds the numbers that change how the game feels, as frozen dataclasses with units:

| Dataclass | Controls |
| --- | --- |
| `CarTuning` | acceleration 980 px/s², brake 1500, reverse 520, top speed 420, steering rate 3.6 rad/s with a 170 px/s speed reference, lateral grip 7.5/s, drag 0.45/s, radius 15 px, edge grace 12 px, sprite scale 2 |
| `RaceRules` | 3 laps to win, 3 lives, 3 s countdown, 1 s respawn delay, 2.5 s off-screen grace, life loss and off-screen life loss on, 2.5 s before the results screen |
| `PowerUpTuning` | 8 zones, 55 px pickup radius, 10 s respawn, boost 4 s at 1.5, global 4 s at 2.0, shield 6 s, ghost 3.5 s, lightning 3 s, puddle radius 70 px with 12 s lifetime and 0.45 slow, life cap 9 |
| `CameraTuning` | follow smoothing 9/s, switch margin 40 px |
| `EffectsTuning` | speed and slip thresholds, mark and smoke intervals, lifetimes, wheel offsets |

Physics, rules, rendering and the power-up director read these values; no other module carries magic numbers for behaviour that can be tuned.
