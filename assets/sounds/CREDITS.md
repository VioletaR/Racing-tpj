# Sound credits

## Engine loops (recorded)

`engine_0.wav` … `engine_5.wav` are derived from **“Car Accelerating2”** by **enric592**.

- Source: <https://freesound.org/people/enric592/sounds/185726/> (a car motor accelerating in a
  shopping-mall car park, recorded with a Zoom H4 in 2013).
- Licence: **CC-BY 4.0** (<https://creativecommons.org/licenses/by/4.0/>).
- Attribution, if you redistribute the game: *“Car Accelerating2 by enric592,
  freesound.org/s/185726/, licensed CC BY 4.0.”*
- Derivations here: the steadiest 1 s window (from 0.40 s) of the take, resampled to 22050 Hz mono,
  pitch-shifted into six bands (×0.55, ×0.68, ×0.82, ×0.96, ×1.10, ×1.25), loop seam crossfaded
  over 40 ms, peak normalised.
- Rebuild: `uv run python scripts/make_engine_loops.py --source <the recorded take>`.
  The derivation used the low-quality MP3 preview supplied by the project owner; the original WAV
  is downloadable from Freesound after logging in.

## Everything else (synthesised)

`countdown.wav`, `go.wav`, `lap.wav`, `finish.wav`, `crash.wav`, `explosion.wav`, `pickup*.wav`,
`life.wav` and `ui_*.wav` are generated from code in `src/racing/audio/synth.py`.

Rebuild: `uv run python scripts/gen_sounds.py`. No recordings, no third-party licences.
