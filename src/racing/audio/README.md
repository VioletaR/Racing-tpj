# `audio/` — sound

Presentation-only and optional (GUIDELINES G-S7): nothing in the rules layer
reads audio state, and every call is a no-op when the mixer is unavailable.

- `audio.py` — `Audio` service. Owns the mixer, loads all WAVs, plays one-shots,
  keeps the looping engine voice, and handles mute (`M` in a race, `F2`
  anywhere). If `pygame.mixer` cannot start, `available` stays false and the
  game runs silently.
- `synth.py` — synthesises the 14 cue WAVs with the standard library (sines,
  saws, shaped noise). No recorded audio for the cues.

## Sound map

| File | Trigger |
| --- | --- |
| `countdown`, `go` | 3-2-1 beeps, race start |
| `lap`, `finish` | `LapCompleted`, `RaceFinished` |
| `crash`, `explosion` | `CarCrashed` (wall/off-screen vs bomb/hot-potato), `CarBombed`, `CarEliminated` |
| `pickup`, `pickup_power`, `pickup_shield`, `pickup_ghost`, `life` | `PowerUpCollected` via `PICKUP_SOUNDS` (sticky/bomb → `pickup`; speed/global/lightning → `pickup_power`; shield; ghost; life) |
| `engine_0`, `engine_1`, `engine_2` | idle / mid / top engine loop, chosen from the leader's smoothed RPM |
| `ui_move`, `ui_select`, `ui_back` | menu navigation, confirm, back/pause |

## Engine voice

The three loops are derived from one recorded take (see
`assets/sounds/CREDITS.md`, CC-BY 4.0): the same engine at ×0.55, ×0.82 and
×1.25 pitch. `Audio.engine(speed, dt)` follows the wheels through a 0.6 s
lag, so a launch sweeps audibly through all three bands instead of jumping to
the top one; band changes are crossfaded over two mixer channels. `stop_engine`
resets the RPM model so the next launch revs again.

## Regenerating

- Cues: `uv run python scripts/gen_sounds.py`
- Engine loops: `uv run python scripts/make_engine_loops.py --source <recording>`

`assets/sounds/CREDITS.md` records provenance and licences.
