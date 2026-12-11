# Code Quality Guidelines — Racing TPJ

A top-down racing game in the spirit of *Micro Machines* (NES), built with **Python 3.14 +
pygame 2.6.1**, managed with **uv**.

These guidelines are derived from the course decks in `pdf/`. They are the review rubric for this
repository: every rule has an ID, and review comments should cite it (e.g. `see G-P6.1`).

[PATTERNS.md](PATTERNS.md) is the companion walkthrough: for each pattern it names the exact files
and classes, shows the mechanics with short code excerpts, and lists the tests that keep the usage
honest. This file decides *whether* a pattern is used; PATTERNS.md shows *where and how*.

| Deck | Short name | Used in |
| --- | --- | --- |
| `Presentation2.pdf` | History of game programming | §0 (context only) |
| `Presentation3.pdf` | OOP — cohesion, coupling, encapsulation, abstraction, inheritance | §3 |
| `Presentation4 - Patterns.pdf` | Game programming patterns (Nystrom / GoF) | §4 |
| `Presentation5 - Finite State Machines…pdf` | FSM — states, transitions, priorities | §5 |
| `Presentation6 - Collisions.pdf` | Broad/narrow phase, SAT, CCD, tunnelling | §7 |
| `Presentation7 - Event Driven Programming…pdf` | Commands vs events, queues, Pygame loop | §8 |
| `Presentation8 - Network Programming…pdf` | Transport, authority, snapshots, lockstep | §10 |

Citations use `[Dn]` for `Presentation n` — e.g. `[D5 §Events and Priority]` is slide page 26 of
the FSM deck.

Keyword convention: **MUST** = will be rejected in review; **SHOULD** = deviation needs a written
reason in the PR description; **MAY** = optional.

---

## 0. Ground rules

The decks open with the same argument: a game is 10³–10⁶ lines of code, so the only thing that keeps
it alive is *maintainability* — code that is understandable, adaptable and extendable [D3]. Two
consequences govern everything below:

- **G-0.1 (MUST)** Every architectural decision is judged by "how expensive is the next change",
  not by "how clever is this code".
- **G-0.2 (MUST)** This document is a *decision* record, not a pattern catalogue. §4 explicitly
  marks several patterns as **not now**; do not implement a pattern because it appeared in a deck.
- **G-0.3 (MUST)** Scope discipline. The MVP is: one tilemap track, one car with arcade handling, a
  following camera, off-screen elimination, local two-player, lap/position timing. Everything else
  is a later increment. Non-goals for the MVP: 3D, a track editor, an ECS framework, a third-party
  physics engine, networking (§10), AI opponents before two-player works.

---

## 1. Toolchain — uv

- **G-T1 (MUST)** `uv` is the only entry point. Never `pip install` into `.venv`, never activate the
  venv by hand, never edit `uv.lock` manually.
- **G-T2 (MUST)** `pyproject.toml` is the single source of dependency truth; `uv.lock` is committed.
  Runtime deps: `pygame`. Dev deps (`uv add --dev`): `ruff`, `pytest`, `pytest-cov`.
- **G-T3 (MUST)** `.python-version` pins the interpreter (currently `3.13`) and matches
  `requires-python` (`>=3.12`). Reproducibility is the whole point of the lockfile. 3.13, not 3.14,
  because the official `pygame` 2.6.1 wheel for 3.14 ships a broken `pygame.font` shim (circular
  import with `pygame.sysfont`); the same release is fine on 3.13. Switching to `pygame-ce` would
  allow 3.14 and is the fallback if the course mandates a newer interpreter.
- **G-T4 (MUST)** Standard commands, used verbatim:

  ```
  uv sync                              # create/refresh the environment
  uv run racing                       # run the game (console script)
  uv run python -m racing             # same entry point via the module
  uv run pytest -q                    # run tests
  uv run ruff check . && uv run ruff format --check .
  uv add <pkg> / uv add --dev <pkg>   # add a dependency
  ```

- **G-T5 (MUST)** No ad-hoc scripts at the repository root. Throwaway experiments live in
  `scripts/` and are either promoted to `tests/` or deleted; they never import game state.
- **G-T6 (SHOULD)** Ruff is the only linter and formatter; configuration lives in `pyproject.toml`
  (`[tool.ruff]`, `line-length = 100`, target `py313`). No per-developer editor overrides that change
  formatting.

---

## 2. Repository layout and module boundaries

**G-S1 (MUST)** Layout. One package, one concern per module, no module doing two jobs, and **no
module at or above 200 lines**:

```
src/racing/
  __main__.py        entry point: python -m racing
  app.py             Game: window, clock, fixed-step loop, scene switching, shared services
  track_select.py    live map list, selection + RANDOM entry, baked-map cache (Game mixin)
  scenes/            base.py (Scene protocol), title.py, controls.py
                     setup.py + setup_layout.py + setup_draw.py
                     editor.py + editor_draw.py
                     race_scene.py + race_entries.py + race_networking.py +
                        race_presentation.py
                     results.py + results_draw.py
                     preview.py + preview_draw.py
                     lobby.py + lobby_ui.py
                     training_common.py + training_setup.py + training_run.py +
                        training_results.py
  config/            settings.py (window, paths), tuning.py (car feel, rules, camera, effects,
                     power-ups)
  core/              vec2.py, fsm.py, events.py, intent.py
  entities/          car.py (body + lives + counters + behaviour FSM), brain.py (driver protocol)
  physics/           body.py (integration), collision.py (detect + resolve)
  world/             tilemap.py, track.py, loader.py (JSON <-> Track), camera.py,
                     track_builder.py (draft -> payload -> spawns), spline.py (Catmull-Rom,
                     sampling, grid stamping), generator.py (random circuits)
  gameplay/          race.py (Race composed from mixins), race_types.py (phases, entries, respawn
                     data), race_simulation.py (driving, laps, lives, elimination),
                     race_snapshot.py (snapshot wire codec), powerups.py (director),
                     powerup_types.py (kinds, zones, puddles), series.py (best-of-N wins,
                     random maps), focus.py (camera target)
  controls/          commands.py (commands + schemes), lineup.py (players, per-key bindings,
                     persistence), keyboard.py
  net/               protocol.py (versioned wire contract), session_common.py + host_session.py +
                     client_session.py, discovery.py, address.py, match.py — the only place that
                     touches sockets
  ai/                network.py (7/14-input tanh net), track_field.py (road grid + rangefinders),
                     driver.py (Brain), evolution.py (breeding), trainer.py (generations),
                     heat.py (heat stats + lifecycle), fitness.py (goal scoring), recording.py
                     (champion replays), store.py (networks and replays), goals.py (training
                     goals), preview.py (activations) — no pygame, no scene imports
  audio/             synth.py (procedural WAV cues), audio.py (mixer, engine loop, mute)
  render/            renderer.py, track_surface.py (baked map), sprites.py (atlas), hud.py,
                     effects.py + particles.py (skid marks, smoke, blasts), powerups.py,
                     network_panel.py (live activations)
tests/               mirrors the packages; helpers.py builds synthetic tracks;
                     test_architecture.py enforces this section (size, layering, pygame boundary,
                     required patterns)
scripts/             gen_track.py (bundled tracks), gen_sounds.py (cues),
                     make_engine_loops.py (engine loops from the recording)
assets/              sprites/, tracks/, sounds/ — shipped data, never imported as code
saved_tracks/        maps written by the in-game editor: user data, outside assets/
```

Every package above has a `README.md` describing its files, invariants and where behaviour lives
(G-S8); the root `README.md` maps the repository and links to them.

**G-S2 (MUST)** Dependencies point one way:
`config`/`core` ← `world`/`physics` ← `entities` ← `gameplay` ← `controls`/`render` ← `scenes` ←
`app`. Concretely: `physics` may import `world` (tiles), never `entities`; `entities` never import
`gameplay`; nothing below `scenes` imports `scenes` or `app`. A cycle here is the concrete form of
the *content coupling* the OOP deck warns about [D3].

**G-S3 (MUST)** pygame is a rendering/input detail, not the game's architecture. It appears only in
the app shell (`app.py`, `track_select.py`), `scenes/`, `controls/`, `render/` and the audio mixer;
`core/`, `world/`, `physics/`, `entities/`, `gameplay/`, `ai/` and `net/` import plain Python only.
That is what makes the rules testable headless (§11) and is the practical face of "separation of
concerns" [D3]; `tests/test_architecture.py` enforces it.

**G-S4 (MUST)** Asset file I/O lives in the loaders (`world/loader.py` for JSON, `render/sprites.py`
for images) and every path comes from `config/settings.py`. No entity or scene opens a file; a
missing asset fails loudly at startup, not as a black car at frame 900.

**G-S5 (MUST)** Modules stay **under 200 lines** and functions under ~40 lines. When a module needs a
table of contents, split it. This is the measurable version of "one responsibility" [D3], enforced by
`tests/test_architecture.py` along with the layering of G-S2, the pygame boundary of G-S3 and the
presence of the required patterns of §4.

**G-S6 (SHOULD)** Data is separate from rules: tracks, car types, item types and tuning numbers live
in JSON/`tuning.py` and are loaded, not hard-coded into classes (see G-P6.2).

**G-S8 (SHOULD)** Every package documents itself in a `README.md` next to its modules: what the
package owns, a table of its files, the invariants other layers rely on, and where to change
behaviour. The root `README.md` maps the repository and links to them. Move or split a module and
the package README moves with it — stale docs are worse than none.

---

## 3. OOP rules

- **G-O1 (MUST)** One responsibility per class. The failure case to avoid explicitly: a `Car` class
  that integrates physics, reads input, resolves collisions, draws itself and counts laps. Split it:
  `Car` (state: position, velocity, heading, intent) + `physics` (integration, collision) +
  `render` (draw) + `RaceScene` (rules).
- **G-O2 (MUST)** Every behaviour does one task. A method named `update_and_draw` or
  `handle_input_and_move` is a defect.
- **G-O3 (MUST)** Prefer composition to inheritance for game objects. Inheritance only for a genuine
  *is-a* with a stable base and a shallow tree (`Entity` → `Car`, `Entity` → `TrackObject`), maximum
  depth 3. Do not build `PlayerCar`/`AICar` subclasses — that is what the Component pattern and a
  `Brain` protocol are for [D4].
- **G-O4 (MUST)** Encapsulation: no other class writes another object's attributes directly. Expose
  intent-revealing methods (`car.apply_intent(intent)`) or read-only properties. Internal state is
  `_`-prefixed. The test: *if I change how velocity is stored, does anything outside `Car` break?*
- **G-O5 (SHOULD)** Plain data gets plain data types. `Vec2`, `Rect`, `CarTuning`, `TrackDef` are
  frozen dataclasses or `NamedTuple`s, not classes with a dozen accessors. Encapsulation protects
  *behaviour*, not tuples.
- **G-O6 (SHOULD)** Abstract to the level the code actually varies. Define a `Protocol` for
  `Brain`/`Renderer` when there are two real implementations (player vs AI); do not create abstract
  bases "for later".
- **G-O7 (SHOULD)** Cohesion and coupling are reviewed with two questions: (a) can I describe this
  class in one sentence without "and"? (b) if I rename this attribute, how many files change? More
  than one answer to (b) means the abstraction is leaking.

---

## 4. Patterns — where they are used here

Detailed code locations and mechanics for every row below: [PATTERNS.md](PATTERNS.md).

Source: [D4], after Nystrom, *Game Programming Patterns*. The deck's slides were checked one by one
against this table (Command, Flyweight, Observer, Prototype, Singleton, State, Double Buffer, Game
Loop, Update, Bytecode, Subclass Sandbox, Type Object, Component, Event Queue, Service Locator), so
every pattern the deck teaches has an explicit verdict. The table is deliberately prescriptive: some
patterns are **required**, some are **allowed**, some are **not now**. `tests/test_architecture.py`
asserts the required ones are still wired in.

| Pattern | Verdict | Concrete use in this project | Rule |
| --- | --- | --- | --- |
| Game Loop | **Required** | Single loop in `app.py`; fixed-step simulation, variable-rate render (§6) | G-P1.1 |
| Update Method | **Required** | `pygame.sprite.Group.update(dt)` drives entities; every entity exposes `update(dt)`; sprites keep their own state [D4 §Update] | G-P2.1 |
| Double Buffer | **Required, free** | `pygame.display.flip()` already double-buffers; never implement a second buffer by hand | G-P2.2 |
| State | **Required** | Two levels: app scenes (Title/Race/Pause/Results) and per-car behaviour (§5). One place owns the transition | G-P3.1 |
| Command | **Required** | Input mapping: key/button → command object (`Throttle`, `Steer`, `UseItem`), bindings in data, so controls are remappable and replays are possible [D4 §Command] | G-P4.1 |
| Observer / Event Queue | **Required** | Decouple producers from reactions (checkpoint → lap counter, HUD, audio). Queued, drained once per frame (§8) | G-P5.1 |
| Flyweight | **Required** | All cars share one atlas: 4 palettes × 9 frames (10° steps) = one 288×128 sheet; frames are loaded once and referenced | G-P6.1 |
| Type Object / Prototype | **Required** | Car types and track definitions loaded from JSON; spawning = clone/instantiate from a definition, not a subclass per car | G-P6.2 |
| Component | **Allowed** | Split a car into `Body` (physics) + `Brain` (player/AI) + optional `Inventory`. Do not build a generic ECS | G-P7.1 |
| Singleton | **Avoid** | Only for immutable, process-wide data (asset cache, settings). Must be injected/documented, never a mutable game-state holder | G-P8.1 |
| Service Locator | **Avoid** | If needed, a single `Services` dataclass built in `app.py` and passed down; never a global lookup inside game rules | G-P8.2 |
| Bytecode, Subclass Sandbox | **Not now** | No scripting VM, no modding hooks. Revisit only if data-driven track behaviour becomes a real need | — |
| Object Pool | **MAY** | Only if particle/skid-mark churn shows up in a profile; measure first | — |

- **G-P1.1 (MUST)** The loop does exactly three things per iteration: drain input events, step the
  simulation a whole number of fixed steps, render the current state. No gameplay code in the loop
  body.
- **G-P2.1 (MUST)** `update(dt)` receives the **simulation step**, not the raw frame delta. Entities
  never read the clock themselves — the time source is passed in (§6).
- **G-P3.1 (MUST)** Any "mode" with its own input handling, its own update rules and its own
  rendering is a State, not a boolean flag. `is_paused and is_counting_down and is_finished` cannot
  all be true; a single `state` field makes the impossible combination unrepresentable
  [D5 §Why use states].
- **G-P4.1 (MUST)** Input never mutates physics directly. It produces an intent/command; the entity
  or the rules layer decides whether the command is accepted (`FireItem` can be rejected while
  cooling down — a command is a *request*, not a fact [D7]).
- **G-P5.1 (SHOULD)** Events are used at meaningful boundaries only (lap completed, car eliminated,
  race finished, item used). Simple local calculations stay direct calls — indirect control flow has
  a real debugging cost [D7 §Benefits and costs].
- **G-P6.1 (MUST)** The sprite atlas at `assets/sprites/sportscar_4colors.json` covers **one
  rotation quadrant** (9 frames = 0°–90° in 10° steps) for **four palettes** (rows: white, blue,
  green, orange). Build the full 36-frame set once at load (derive the other three quadrants by 90°
  turns) and share it. Never call `pygame.transform.rotate` per frame per car.
- **G-P6.2 (SHOULD)** A new car type or track is new JSON, not new code. `Type Object` data must not
  contain behaviour that belongs in code; if a field needs an `if`, it is code pretending to be data.
- **G-P7.1 (SHOULD)** The AI is a `Brain` with the same `intent` output as the keyboard. No
  `isinstance(car, AICar)` branching in the physics or rules layer.
- **G-P8.1/2 (SHOULD)** If you cannot unit-test a class without constructing the window, the
  dependency was global. Inject it.

---

## 5. Finite state machines

Source: [D5]. Required for (a) app/scene flow, (b) car behaviour, (c) item/animation if it grows.

- **G-F1 (MUST)** Transitions live in data — a table keyed by `(state, event)` — not in `if/elif`
  chains inside `update`. One place (`fsm.change()`) owns "exit old → assign → enter new"; nothing
  else assigns the current state.
- **G-F2 (MUST)** Lifecycle hooks run once each: `enter()` (reset timer, start animation),
  `update(actor)` (per tick), `exit()` (stop effects, release resources). A sound that fires every
  frame is `enter()` logic misplaced into `update()` — the deck names this exact bug [D5 §Debugging].
- **G-F3 (MUST)** Default policy: an unhandled event leaves the state unchanged. No implicit
  fallthrough.
- **G-F4 (MUST)** Simultaneous events get an **explicit priority**. Read a snapshot of the world,
  select the single highest-priority valid transition, apply it once, then update the resulting
  state. Never apply two transitions in one tick [D5 §Events and Priority].
- **G-F5 (MUST)** Independent concerns get separate machines. Movement state and item/animation state
  must not be merged into `DrivingWithItem`-style combinations; that is the signal that one machine
  is doing two jobs [D5 §When an FSM grows].
- **G-F6 (MUST)** Every FSM is testable as a trace table with no pygame: `(from, event, guard) →
  to`. The test suite contains one such table per machine (§11).
- **G-F7 (SHOULD)** Log every transition in debug mode: frame, entity id, from-state, event, guard
  result, to-state. This is the cheapest debugging tool in the project.
- **G-F8 (MUST)** States are named after behaviour that lasts (`Driving`, `OffTrack`, `Respawning`,
  `Eliminated`, `Finished`), not after the event that caused them (`HitWall` is an event, not a
  state).

As built, the car machine is `Driving --fall--> Respawning --respawn--> Driving`, with
`Driving -/ Respawning -> Eliminated` when the last life goes and `-> Finished` at the lap target.
Falling off and losing a life are the same transition (`fall`), so there is no transient `OffTrack`
state to keep in sync with the respawn timer. The race machine is
`Countdown --go--> Racing --finish--> Finished`; pause is a scene concern, not a race rule.

---

## 6. Time and simulation

- **G-M1 (MUST)** One time source. The loop owns a fixed step (`STEP = 1/60`), an accumulator, and a
  clamp so a stalled frame cannot trigger a spiral of death:

  ```python
  accumulator += min(frame_dt, MAX_FRAME_DT)  # MAX_FRAME_DT ~ 0.25 s
  while accumulator >= STEP:
      scene.step(STEP)
      accumulator -= STEP
  ```

- **G-M2 (MUST)** All motion is `value * dt` (px/s, px/s², rad/s). A per-frame constant is a
  frame-rate bug, even if it "feels right" at 60 fps.
- **G-M3 (MUST)** Units are documented at the definition site: `ACCELERATION: float = 900.0  # px/s²`.
  A shared vocabulary of units is part of the interface contract [D7 §Payload design].
- **G-M4 (SHOULD)** Determinism: the RNG is a seeded `random.Random` injected into the scene, never
  the global `random` module. A fixed seed makes a bug reproducible and a replay possible
  [D5 §Tests for Ant life].
- **G-M5 (SHOULD)** Tuning values (grip, steering rate, drift damping, camera zoom) live in
  `config/tuning.py` as one dataclass, so feel can be iterated without touching physics code.

---

## 7. Collisions

Source: [D6]. Two phases, always named as such, even when the broad phase is trivial.

- **G-COL1 (MUST)** Broad phase (AABB / grid partition) selects candidate pairs; narrow phase
  decides the actual contact. Pairwise `O(n²)` is acceptable for `<20` bodies but must sit behind
  the same interface as a spatial grid, so it can be swapped when the track grows [D6 §Complexity].
- **G-COL2 (MUST)** Detection and resolution are separate functions. Resolution must not run inside
  rendering, and detection must not mutate state.
- **G-COL3 (MUST)** Handle tunnelling. Tiny, fast cars vs thin track edges is exactly the case
  discrete detection misses [D6 §Continuous Collision Detection]. Either cap displacement per
  substep (`max_step_px`) or use a swept test against the track boundary.
- **G-COL4 (MUST)** Falling off the surface is a *query*, not a collision: the car asks the track
  "is this point drivable?" (mask or tile lookup) each step. Document the shape model (point, circle,
  AABB footprint) in `physics/track_mask.py`.
- **G-COL5 (SHOULD)** Keep the model arcade: integrate → detect → push out along the normal → damp
  normal velocity. Do not add impulses, restitution coefficients or rotation torque unless a
  concrete behaviour requires it.
- **G-COL6 (SHOULD)** Car-vs-car contact is elastic-ish and simple; the "bump" is a gameplay feature,
  so it gets its own tuning constants and a unit test (two cars, head-on, symmetric outcome).

---

## 8. Events and input

Source: [D7]. The distinction that must be visible in the code:

| Kind | Example | Semantics |
| --- | --- | --- |
| Command | `UseItem`, `RequestPause` | Request; may be rejected |
| Event | `LapCompleted`, `CarEliminated`, `RaceFinished` | Fact; already happened, cannot be rejected |
| State | `item_ready`, `lives` | Value that persists until it changes |

- **G-E1 (MUST)** One owner emits a fact, and emits it **once**, at the transition that caused it.
  Duplicate `EnemyDestroyed`-style emissions are the classic bug: commit the state change first, then
  publish.
- **G-E2 (MUST)** Drain the input queue once, at a defined point at frame start; never poll events
  mid-update. Document the delivery phase: immediate dispatch vs queued [D7 §Which frame?].
- **G-E3 (MUST)** Payloads are frozen dataclasses with documented field names, units and meaning;
  carry values and IDs, not live objects. A stable payload contract is what makes events testable.
- **G-E4 (MUST)** Listener lifetime is owned by the subscriber: subscribe on activate, unsubscribe on
  deactivate, and make registration idempotent (opening the menu twice must not double-fire).
- **G-E5 (MUST)** No nested dispatch that observes half-updated state. If a handler must cause
  another event, defer it to the next drain and document that policy.
- **G-E6 (MUST)** Handlers are cheap: no file I/O, no blocking, no level loading, no sleep. At 60 fps
  a frame is ~16.7 ms; a 50 ms handler already blows it [D7 §Slow handlers].
- **G-E7 (MUST)** Input edges vs levels: `KEYDOWN` for one-shot actions (pause, confirm, item),
  `pygame.key.get_pressed()` for continuous axes (steer, throttle). A quick press can fall between
  samples, so press-only actions must never be read from `get_pressed()` [D7 §Press or hold?].
- **G-E8 (SHOULD)** Use `pygame.event.custom_type()` for game-level notifications only where the
  pygame queue is genuinely the right bus; the internal `core/events.py` queue is the default for
  gameplay, because it is testable without a display.

---

## 9. Rendering and assets

- **G-R1 (MUST)** Pixel art is scaled with nearest-neighbour and integer factors; no smooth scaling,
  no sub-pixel positions in the sprite blit (round at draw time, keep floats in simulation).
- **G-R2 (MUST)** Pre-rendered, cached surfaces only: rotation frames derived once at load; scaled
  variants cached per (frame, scale). Rebuilding surfaces per frame is both slow and a coupling smell.
- **G-R3 (MUST)** The camera is a pure function of world state (`camera.update(targets, w, h, dt)`)
  that produces a view rect and never mutates entities. In a race it follows **one** car: the leader,
  ranked by *continuous* progress along the racing line (laps + arc length), so "ahead" means
  physically ahead rather than "crossed a checkpoint most recently". The focus is sticky: it
  only switches when another car leads by `CameraTuning.switch_margin`, because two cars trading
  places would otherwise flip the flag every few frames and wobble the camera. Following the leader
  is what makes dropping off the back of the screen a real risk, so the "off-screen" rule and the
  picture share one source of truth. The view is fixed at 1:1
  (no zoom), so crisp pixel art needs no scaling and the rule is a plain rectangle test; if zoom is
  added it must keep that single source of truth and quantise its scale so frames stay cacheable.
- **G-R4 (SHOULD)** Cull: only blit what intersects the view rect.
- **G-R5 (SHOULD)** A debug overlay (F1) shows fps, frame time, car state, camera rect and collision
  counts. It is the only consumer of a global flag; it must not change simulation behaviour.

---

## 10. Networking

Source: [D8]. **Implemented as LAN host/client play.** The rules layer stays untouched, so the
model is *server authority with snapshot replication* rather than lockstep: the host owns the
simulation, clients propose inputs, and every process renders the same state.

- **G-N1 (MUST)** Isolation: sockets, framing and validation live in `net/`; `gameplay/` never
  imports `socket` or the wire format. The rules layer exchanges intents and snapshots through the
  scene, the only layer that knows a session exists.
- **G-N2 (MUST)** Synchronization model stated explicitly. Lockstep requires bit-identical numeric
  behaviour on every peer; Python floats and platform maths make that a poor bet for a four-player
  arcade racer. The host therefore simulates at 60 Hz, accepts `INPUT` commands and publishes
  `SNAPSHOT` messages at 20 Hz [D8 §Server authority, §Tick and snapshot rate]. Clients do not
  simulate; they ease their car positions towards the newest snapshot between updates.
- **G-N3 (MUST)** Message contract (`net/protocol.py`): one datagram per message — a version byte, a
  type byte, then a JSON body. The encoder refuses anything over `MAX_PACKET`; the decoder rejects
  unknown versions, unknown types, bad lengths, non-object bodies, non-finite numbers and
  out-of-range sequence numbers. Nothing is acted on before it validates [D8 §Message contract].
- **G-N4 (MUST)** Stale-data policy: input commands carry a sequence number and the host ignores any
  command that is not newer than the last accepted one; snapshots are numbered and the client keeps
  only the newest. A client silent for `TIMEOUT` seconds is dropped, and a client that hears nothing
  for `LOST_AFTER` seconds gives up and leaves the race [D8 §Snapshot replication].
- **G-N5 (SHOULD)** Bounded I/O: non-blocking sockets, at most `MAX_DATAGRAMS_PER_FRAME` datagrams
  parsed per frame, and every send wrapped so a vanished peer cannot raise into the loop
  [D8 §Network I/O].
- **G-AI1 (MUST)** `ai/` is a *client* of the rules, like a player: it may read a `Race` and produce
  `Intent`s, never mutate the world. No pygame imports (the training loop must run without a
  window), and the fast path — precomputed road field for rangefinders — lives in `ai/` so the
  simulation itself stays generic. Evolution, not gradients: selection pressure is the loss.
- **G-AI2 (MUST)** Fitness is a *game* judgement, so it is expressed in game terms and proven by
  tests: distance along the line, time spent leading, lives taken, and lives lost, each scaled by
  lap length so every map weighs the same. Damage is attributed where the rules know the culprit
  (`CarCrashed.by_car_id`), never guessed by the trainer. A car that finishes outranks one that
  does not.
- **G-N9 (MUST)** Power-ups are rules, not presentation: `gameplay/powerups.py` owns zones, puddles
  and timers, and writes only `Car.speed_factor` — the physics reads that and never knows a pickup
  exists. Only the host simulates them; snapshots carry zone cooldowns, live puddles and each car's
  boost/slow timers, so clients render exactly what the host ruled.
- **G-N8 (MUST)** The host owns the match: map choice, series length, restarts and the next round.
  A START message is also the restart announcement — clients adopt whichever race it describes,
  wherever they are (lobby, race or results), so a restart or a new series round needs no extra
  message type. Clients never decide a round's map; they receive it. The host lobby exposes the
  same match settings as the setup screen, and the series object is created when the host starts
  (not in setup), so the setting cannot be silently dropped on the way to the lobby. The series
  score changes when a round is won, which is *after* the next START is announced, so it also rides
  in every SNAPSHOT — a client that only learned it from START would show every score one round
  behind.
- **G-N7 (SHOULD)** Discovery: a host announces once a second on `DISCOVERY_PORT` (7778) to the
  broadcast address and to loopback (so two instances on one machine see each other); a client lists
  games it has heard from within `SERVER_TTL` and forgets the rest. The announcement carries the game
  port and a seat count, but the sender's address is taken from the datagram, never from the body.
  Manual address entry stays as the fallback for networks that block broadcast — phone hotspots
  often do.
- **G-N6 (MAY)** No prediction yet: the client's own car is subject to the snapshot delay
  (≈ RTT/2 + snapshot interval). Prediction and reconciliation [D8 §Prediction and reconciliation]
  are the next step if that delay is felt; the rules layer already settles from authoritative state,
  so the hook exists. Servers also do not authenticate or encrypt — LAN play is trusted, and the
  deck's security section [D8 §Networking security] marks that as the remaining gap.

---

## 11. Testing and quality gates

- **G-S7 (MUST)** Sound is presentation and optional: the `audio/` package may be asked for any cue at
  any time, must never raise when the mixer is missing, and no rule, entity or physics module may read
  audio state. Cues are generated from code (`synth.py`); the only recordings are the engine loops,
  which must stay under a permissive licence (CC0 or CC-BY) and be credited — with the attribution
  line — in `assets/sounds/CREDITS.md`.

- **G-Q1 (MUST)** Tests run headless: `tests/conftest.py` sets `SDL_VIDEODRIVER=dummy` and
  `SDL_AUDIODRIVER=dummy` before importing pygame, so plain `uv run pytest` needs no window, no sound
  card and no human. A test that needs a display uses the session `display` fixture.
- **G-Q2 (MUST)** Test the rules, not the pixels: FSM traces, collision outcomes, lap/position
  computation, camera clamping, off-screen elimination thresholds. One table-driven test per rule
  family, in the style of the deck's "Tests for Ant life" table.
- **G-Q3 (MUST)** Physics and rules tests are deterministic: explicit `dt`, seeded RNG, no wall clock.
- **G-Q4 (SHOULD)** Coverage is measured on logic modules (`core/`, `physics/`, `world/`,
  `entities/`, `gameplay/`), not on `render/` or `scenes/`. Target ≥ 80 % on those; the suite
  currently sits at 93–100 % per logic module. Do not game it with assertions on drawing calls.
- **G-Q5 (MUST)** Gate before merge: `ruff check`, `ruff format --check`, `pytest`. A red gate is not
  "fixed later".
- **G-Q6 (SHOULD)** Every bug fix lands with the test that would have caught it.

---

## 12. Anti-patterns specific to this project

| Don't | Do instead |
| --- | --- |
| `global` game state, module-level `screen`, `clock`, `cars` | Own them in `app.py`; pass explicitly |
| A 600-line `Car` that updates, draws, collides and counts laps | `Car` state + physics + render + rules (§3) |
| Collision resolution inside `draw()` | `step()` resolves; `draw()` only reads |
| `pygame.transform.rotate` per car per frame | Cached rotation frames (§4, G-P6.1) |
| `if paused: ... elif countdown: ... elif finished: ...` | One `state` field / FSM (§5) |
| `isinstance(car, AICar)` in physics or rules | `Brain` protocol emitting the same intent (§4) |
| Magic numbers (`speed *= 0.97`) in physics | `config/tuning.py`, named, with units (§6) |
| `except Exception: pass` around the loop | Fail loudly; log with context |
| `time.sleep()` or blocking loads in the loop | Preload at scene entry; frame budget (§8) |
| Threads for gameplay | Single-threaded simulation; threads only for I/O if ever needed |
| Hand-rolled double buffering | `pygame.display.flip()` |
| Adding a pattern "because the deck had it" | §4 verdict column |

---

## 13. Definition of done (per feature)

A feature is done when: it has a rule/test where the logic is non-trivial · it uses `dt` and no
per-frame constants · new numbers live in `config/` with units · no new import violates G-S2 · the
debug overlay exposes its state · `ruff` and `pytest` are green · the PR cites the guideline IDs it
implements or deviates from.

## 14. Implementation status (as built)

Done and covered by tests: fixed-step loop · arcade handling · substepped tile collision with
push-out · laps and positions measured as arc length along the map's racing line (works on layouts
that cross themselves) · lives, respawn, off-screen elimination · 1–4 local players with
per-player control schemes and a setup screen · three generated tracks with obstacles · leader-centred
camera with clamping and focus hysteresis · chequered start/finish line baked into every map ·
crash recovery at the last passed checkpoint when the pack is close, and a progress-consistent rescue
just behind the leader when it is not (the cursor is resynced so the lap still completes) · in-game map editor
(waypoints, obstacles, naming, save-and-play) sharing one builder with the bundled-track script ·
title / setup / controls / editor / race / pause / results flow · lobby (host/join) · procedural
random maps (`G` in setup, editor and training) · LAN multiplayer through `net/` · eight power-ups (local boost, global rush, sticky puddle, life, bomb,
shield, ghost, lightning) replicated in snapshots · hot-potato mode (contact explodes) · evolutionary training of neural
drivers in-game (`T` from setup), with generations, saved networks, champion replays and a live
network-activation preview (champion vs rivals in red, live power-ups, speed/kills/lives stats) ·
two perceptions (7 road inputs / 14 with power-ups) and four goals (normal, killing, safe, close) ·
trained bots raceable from setup (`BOTS` count + `BOT BRAIN` network picker) · best-of-3/5 series with a random
map each round · standings panel with lives and position · skid marks and tyre smoke driven by
lateral slip · baked track surface and cached 36-frame car rotations.

Deliberately deferred (each is a clean seam, not a missing abstraction): AI opponents (`Brain`
protocol already exists) · camera zoom · items/power-ups · audio · networking.

Known limits: the camera follows the leader at a fixed 1:1 scale, so a large gap costs the trailing
car a life rather than zooming out; there is no persistence (the lineup resets on restart); tracks
are generated, not authored in a level editor.

## 15. Review checklist

- [ ] Can each changed class be described in one sentence without "and"? (cohesion)
- [ ] Does any module reach into another's internals or import against G-S2? (coupling)
- [ ] Is every mode a state, with transitions in data and a single owner? (§5)
- [ ] Are commands distinguished from events, and emitted once? (§8)
- [ ] Is all motion `* dt`, with one time source and a clamped accumulator? (§6)
- [ ] Does anything collide inside rendering or detect inside resolution? (§7)
- [ ] Is the off-screen rule read from the same view rect that is drawn? (G-R3)
- [ ] Are assets and rotations cached, and is the atlas built once? (§9)
- [ ] Are listeners unsubscribed on exit and idempotent on entry? (G-E4)
- [ ] Do tests run headless and deterministically? (§11)
