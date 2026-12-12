# `physics/`: arcade motion and collisions

Part of the [racing package](../README.md); repository overview in the [root README](../../../README.md).

Pure maths: no pygame, no rules, no drawing. It has no idea that power-ups exist beyond `speed_factor`,
which simply scales the top speed.

## Motion (`body.py`)

`Body(position, velocity, heading)` exposes `forward`, `speed` and `forward_speed`.
`step_body(body, intent, dt, tuning, speed_factor)` applies, in order:

- forward force along the heading (accelerate, brake or reverse), from `CarTuning`;
- steering scaled by current speed through `steering_speed_ref`, so a stopped car cannot spin;
- lateral damping, which is the grip. Lower `lateral_grip` and the car drifts;
- forward drag and a top-speed clamp.

Time is substepped. `substep_count(velocity, dt)` splits a tick so no integration step travels more
than `MAX_STEP_PX = 9 px`, capped at `MAX_SUBSTEPS = 8`. At 420 px/s a 1/60 s tick moves 7 px, so the
cap is never hit in normal play; it exists for respawns and other quick repositioning.

## Collisions (`collision.py`)

`resolve_solid_tiles(tiles, body, radius, restitution)` is a broad phase over the tiles inside the
footprint's bounding box, then a narrow phase circle-versus-tile penetration test. On contact it pushes
the body out along the shortest axis and removes the closing velocity, keeping a quarter of it as
restitution. Car versus car uses the same circle footprint and resolves as separation plus damping.

Detection and resolution are separate functions, and neither decides consequences. A collision returns
a contact; the rules in [gameplay/](../gameplay/README.md) decide whether it costs a life, whether a
shield absorbs it, or whether a ghost can drive through.

```
step_body:      intent + dt + tuning  ->  new position, velocity, heading
resolve_solid:  body + tilemap        ->  pushed out, damped, True on contact
```

Tests: `test_physics.py`, `test_car.py`.
