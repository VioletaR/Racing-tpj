# `physics/` — arcade motion and collisions

Two files, both pure maths (no pygame, no rules, no rendering).

- `body.py` — the arcade car model. `Body(position, velocity, heading)` with
  `forward`, `speed`, `forward_speed`. `step_body(body, intent, dt, tuning,
  speed_factor)` applies:
  - acceleration / braking / reverse along the heading (tuning values),
  - steering rate scaled by current speed (`steering_speed_ref`),
  - lateral grip (lateral velocity damping) — lower it to drift,
  - forward drag and top-speed clamp.
  Time is substepped: `substep_count(velocity, dt)` uses `MAX_STEP_PX = 9 px`
  of travel per substep (capped at `MAX_SUBSTEPS = 8`), which is the
  anti-tunnelling guarantee for the fixed 1/60 s tick.
- `collision.py` — circle footprints against `world.tilemap`. Detection asks
  the tile map for `SOLID` cells in the footprint; resolution pushes the body
  out along the shortest axis and damps the velocity. It deliberately knows
  nothing about lives or "off-screen" — the rules turn a collision into a
  crash event.

The physics has no concept of power-ups beyond `speed_factor`: the power-up
director multiplies it, physics just multiplies the top speed. Tests:
`tests/test_physics.py`, `test_car.py`.
