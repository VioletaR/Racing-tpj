# `audio/`: sound

Part of the [racing package](../README.md); repository overview in the [root README](../../../README.md).

Audio is presentation only. Nothing in the rules layer reads audio state, and every call is a no-op
when the mixer is unavailable, so the game runs silently on a machine without a sound device.

- `audio.py`: the `Audio` service. Owns the mixer, loads every WAV once, plays one-shots, keeps the
  looping engine voice and handles mute. The mixer is opened at 22050 Hz, mono, with a 512-byte
  buffer before `pygame.init()` starts one.
- `synth.py`: generates the fourteen cue WAVs with the standard library (sines, saws and shaped
  noise). The engine loops are the only recordings.

## Cue map

| File | Trigger |
| --- | --- |
| `countdown`, `go` | the three beeps, then the start |
| `lap`, `finish` | `LapCompleted`, `RaceFinished` |
| `crash`, `explosion` | `CarCrashed` with a wall or off-screen reason versus bomb or hot potato, plus `CarBombed` and `CarEliminated` |
| `pickup`, `pickup_power`, `pickup_shield`, `pickup_ghost`, `life` | `PowerUpCollected`, via `PICKUP_SOUNDS`: sticky and bomb use `pickup`; speed, global and lightning use `pickup_power`; shield and ghost have their own; life uses `life` |
| `engine_0`, `engine_1`, `engine_2` | idle, mid and top engine loops, chosen from the leader's smoothed RPM |
| `ui_move`, `ui_select`, `ui_back` | menu navigation, confirm, back and pause |

`tests/test_audio.py::test_every_shipped_sound_has_a_trigger` parses the scenes and the pickup, crash
and engine maps, and fails if a file in `assets/sounds/` stops being playable.

## Engine voice

The three loops come from one recorded take, the same engine at ×0.55, ×0.82 and ×1.25 pitch, sourced
from Freesound under CC-BY 4.0 (see [`CREDITS.md`](../../../assets/sounds/CREDITS.md)).

`Audio.engine(speed, dt)` follows the wheels through a 0.6 s exponential lag (`RPM_LAG`). The car
reaches top speed in about half a second, so without the lag the bands would flash past in 70 ms each
and the engine would sit on the top loop for the whole race. With the lag a launch sweeps through all
three bands over roughly 1.3 s. Band changes crossfade over two mixer channels, and the volume lerps
from 0.10 to 0.60 with the RPM. `stop_engine` fades out and resets the RPM model, so the next launch
revs again.

The engine follows the leader, so it tracks whoever the camera is following.

## Mute

`M` during a race and `F2` on any screen toggle mute through `Audio.toggle_mute()`, which also stops
the engine voice. The race HUD shows `MUTED (F2)` while mute is on.

## Regenerating

The WAVs are committed, so nothing has to be rebuilt to run the game. The cues are still produced by
`synth.py`; if you change it, write the new cues over the files in `assets/sounds/`.
