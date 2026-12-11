# Patterns — where they appear and how they are used

This file is the code-level companion to [GUIDELINES.md](GUIDELINES.md) §4. The guidelines decide
**which** patterns the project uses (required / allowed / avoided / not now); this file shows
**where each one lives and how the mechanics work**, with links to the code and the tests that keep
the usage honest.

The decks these come from are in `pdf/`:

| Deck | Abbreviation | What this file takes from it |
| --- | --- | --- |
| `Presentation3.pdf` — OOP | `[D3]` | composition over inheritance, cohesion/coupling |
| `Presentation4 - Patterns.pdf` | `[D4]` | Command, Flyweight, Observer, Prototype, Singleton, State, Double Buffer, Game Loop, Update, Bytecode, Subclass Sandbox, Type-Object, Component, Event Queue, Service Locator |
| `Presentation5 - Finite State Machines…pdf` | `[D5]` | transition tables, one owner of the state, event priority |
| `Presentation6 - Collisions.pdf` | `[D6]` | detection vs resolution, tunnelling, substeps |
| `Presentation7 - Event Driven Programming…pdf` | `[D7]` | commands vs events, queue drained once per frame |
| `Presentation8 - Network Programming…pdf` | `[D8]` | host authority, message contract, snapshots, timeouts |

A pattern is only in this codebase if the guidelines' table says so — several deck patterns are
deliberately **not** used (`G-0.2`). `tests/test_architecture.py` checks that the required ones are
still wired in; the "Tests" line in each section lists the behaviour tests.

---

## Game Loop — required (`G-P1.1`, `G-M1`)

**Where:** [`src/racing/app.py`](src/racing/app.py) — `Game.run` and `Game._frame`.

**How:** the loop is the only place that owns time. It drains input events, steps the simulation a
whole number of fixed steps, then renders exactly once:

```python
def _frame(self) -> None:
    frame_dt = self.clock.tick(settings.FPS) / 1000.0  # 60 fps target
    self._poll_events()
    if not self.running:
        return
    self._accumulator += min(frame_dt, settings.MAX_FRAME_DT)  # anti spiral-of-death
    while self._accumulator >= settings.STEP:  # STEP = 1/60 s
        self.scene.update(settings.STEP)
        self._accumulator -= settings.STEP
    self.scene.draw(self.screen)
    pygame.display.flip()
```

No gameplay code lives in the loop; it only calls the scene protocol. `MAX_FRAME_DT` clamps a
stalled frame so the accumulator cannot explode into hundreds of catch-up steps.

**Tests:** `tests/test_game_flow.py` (a fresh `Game` opens/draws each screen), `test_architecture.py`
(asserts `Game._frame` and `change_scene` exist).

---

## Update Method — required (`G-P2.1`)

**Where:** the `Scene` protocol ([`scenes/base.py`](src/racing/scenes/base.py)); `Race.update`
([`gameplay/race.py`](src/racing/gameplay/race.py)); `RaceSimulationMixin` per-tick rules; entities'
FSM hooks; `Effects.update`, `Renderer.tick`, `Hud`, `Audio.engine`.

**How:** every simulated thing exposes `update(dt)` and receives the **fixed simulation step**, never
the raw frame delta. The app drives the current scene; the scene drives the world:

```python
# app -> scene
self.scene.update(settings.STEP)

# scene -> rules
self._race.update(dt, intents)  # dt is the fixed step

# rules -> entities -> physics, all with the same dt
for car in self.cars:
    if car.is_driving:
        step_body(
            car.body, intents.get(car.car_id, Intent.neutral()), dt, car.tuning, car.speed_factor
        )
```

No entity reads the clock itself; time is a parameter. That is what makes everything testable with
explicit `dt` and what keeps rendering and simulation rates independent.

---

## Double Buffer — required, free (`G-P2.2`)

**Where:** `pygame.display.flip()` in [`src/racing/app.py`](src/racing/app.py).

**How:** pygame's display is already double-buffered: all drawing in `Scene.draw` targets the
back buffer, `flip()` presents it. The project never implements a second buffer by hand.

Do not confuse this with [`render/track_surface.py`](src/racing/render/track_surface.py): baking the
map into one world-sized surface is **caching**, not double buffering. It exists so the renderer
blits a rect of a pre-rendered image instead of redrawing tiles every frame.

---

## State — required (`G-P3.1`, `G-F1`…`G-F6`)

Three levels, all with a single owner of the transition:

1. **App/scene state.** [`app.py`](src/racing/app.py) holds exactly one `self.scene`; only
   `Game.change_scene(scene)` assigns it. Each screen is a `Scene` (title, setup, race, results,
   editor, lobby, training, preview, controls) with its own input, update and draw — the deck's
   definition of a State.
2. **Race phase.** [`gameplay/race_types.py`](src/racing/gameplay/race_types.py) is a data table,
   applied by a `FiniteStateMachine`:

   ```python
   PHASE_TRANSITIONS = {(COUNTDOWN, "go"): RACING, (RACING, "finish"): FINISHED}
   self.phase = FiniteStateMachine(COUNTDOWN, PHASE_TRANSITIONS)
   ```

   `Race.update` fires `go` when the countdown elapses; the rules fire `finish` when the race ends.
   Nothing else assigns `race.phase.state`.
3. **Car behaviour.** [`entities/car.py`](src/racing/entities/car.py):

   ```python
   CAR_TRANSITIONS = {
       (DRIVING, "crash"): RESPAWNING,
       (RESPAWNING, "respawn"): DRIVING,
       (DRIVING, "eliminate"): ELIMINATED,
       (RESPAWNING, "eliminate"): ELIMINATED,
       (DRIVING, "finish"): FINISHED,
       (RESPAWNING, "finish"): FINISHED,
   }
   self._fsm = FiniteStateMachine(DRIVING, CAR_TRANSITIONS, _CarHooks(self))
   ```

   The hooks ([`core/fsm.py`](src/racing/core/fsm.py) `StateHooks`) run lifecycle effects exactly
   once on `enter`/`exit`, and per-tick work on `update`.

**Not every flag is a State.** The race scene's `_paused` flag is a modal overlay that keeps the
same input/update/draw path; it does not deserve its own scene. The rule of thumb: if a mode needs
its own input handling, update rules *and* rendering, it is a State; otherwise it is a flag.

**Tests:** `tests/test_fsm.py` (trace table: from, event → to), `tests/test_race.py` /
`test_race_rules.py` (phase transitions, countdown/finish), `tests/test_car.py` (behaviour FSM).

---

## Command — required (`G-P4.1`, `[D4]`)

**Where:** [`controls/commands.py`](src/racing/controls/commands.py),
[`controls/keyboard.py`](src/racing/controls/keyboard.py),
[`core/intent.py`](src/racing/core/intent.py), and the network input path
([`net/protocol.py`](src/racing/net/protocol.py) `read_input`).

**How:** a key press is mapped to a `Command` through **data**, not `if key == pygame.K_w`:

```python
class Command(StrEnum):
    ACCELERATE = "accelerate"
    BRAKE = "brake"
    LEFT = "left"
    RIGHT = "right"
    PAUSE = "pause"
    CONFIRM = "confirm"
    RESTART = "restart"
    QUIT = "quit"


def to_intent(commands: frozenset[Command]) -> Intent:
    throttle = float(Command.ACCELERATE in commands) - float(Command.BRAKE in commands)
    steer = float(Command.RIGHT in commands) - float(Command.LEFT in commands)
    return Intent(throttle=throttle, steer=steer)
```

`ControlScheme` maps commands → keys; players can rebind them at runtime
([`controls/lineup.py`](src/racing/controls/lineup.py), persisted to `controls.json`). Menus use the
same mechanism with `MENU` and `event_command()` (a KEYDOWN becomes a command). The network path
treats a client's `INPUT` datagram as the same kind of request, just serialized.

A command is a **request, not a fact**: `Intent` values are clamped and the physics decides what is
possible; there is no `use_item` command because pickups are collected by driving over them.

**Tests:** `tests/test_controls.py` (binding validation, conflicts, persistence), `test_protocol.py`
(validated input decoding).

---

## Observer / Event Queue — required (`G-P5.1`, `[D7]`)

**Where:** [`core/events.py`](src/racing/core/events.py) (`Event`, `EventBus`); producers in
[`gameplay/race_simulation.py`](src/racing/gameplay/race_simulation.py) and
[`gameplay/powerups.py`](src/racing/gameplay/powerups.py); consumers in
[`scenes/race_presentation.py`](src/racing/scenes/race_presentation.py) and
[`ai/heat.py`](src/racing/ai/heat.py).

**How:** the rules publish frozen facts; whoever cares drains the queue once per tick:

```python
# rules: things that already happened
self.bus.publish(LapCompleted(car_id=car.car_id, lap=lap, race_time=self.elapsed))
self.bus.publish(CarCrashed(car_id=car.car_id, reason="off-screen"))

# presentation: one drain per frame
for event in self._bus.drain():
    if isinstance(event, LapCompleted):
        audio.play("lap", 0.65)
        self._notify(f"{label}  LAP {event.lap}")
    elif isinstance(event, CarCrashed):
        audio.crash(event.reason)
        self._effects.explode(car.position)
```

Publishing never runs a handler, so the rules layer does not know about HUD, audio or effects.
Payloads carry values (ids, reasons, times), never live objects. Events are used at meaningful
boundaries only; per-frame maths stays a direct call. The training loop consumes the same queue
(`ai/heat.py` `read_events`) to count kills, losses and pickups for fitness —
this is also how damage is attributed to a culprit (`CarCrashed.by_car_id`).

**Tests:** `tests/test_events.py` (queue order, drain-once, frozen payloads), `test_audio_wiring.py`
(events → audio cues), `test_ai_goals.py` (events → stats).

---

## Flyweight — required (`G-P6.1`, `G-R2`)

**Where:** [`render/sprites.py`](src/racing/render/sprites.py) `CarAtlas`.

**How:** the sprite sheet stores **one 90° quadrant** per palette (9 frames every 11.25°). At load
the atlas derives the other three quadrants by exact 90° turns — lossless for pixel art — and shares
the result between every car and every scene. A class-level cache keyed by `(path, scale)` makes
loading free after the first call:

```python
_cache: ClassVar[dict[tuple[str, int], CarAtlas]] = {}


@classmethod
def load(cls, meta_path: Path, scale: int = 2) -> CarAtlas:
    key = (str(meta_path), max(1, int(scale)))
    if key not in cls._cache:
        cls._cache[key] = cls._load_uncached(meta_path, scale)
    return cls._cache[key]
```

No car ever calls `transform.rotate` while racing; it indexes `atlas.frame(palette, heading)`.
The same idea appears in [`render/track_surface.py`](src/racing/render/track_surface.py) (one baked
map surface reused by renderer, title screenshot and previews) and the HUD/power-up fonts/surfaces.

**Tests:** `tests/test_sprites.py` (36 frames, quadrant derivation, cache identity),
`test_architecture.py` (asserts the cache exists).

---

## Type-Object / Prototype — required (`G-P6.2`)

**Where:** [`world/loader.py`](src/racing/world/loader.py) `build_track`, the JSON files in
`assets/tracks/` and `saved_tracks/`, [`world/track.py`](src/racing/world/track.py),
[`scenes/race_entries.py`](src/racing/scenes/race_entries.py), [`entities/car.py`](src/racing/entities/car.py)
`Car.on_spawn`.

**How:** a new map, car layout or player colour is **data, not a class**:

```json
{ "name": "Kitchen Counter Ring", "tile_size": 48, "legend": {".": "void", "#": "road", "o": "obstacle"},
  "grid": ["...", "..."], "spawns": [{"x": 304.7, "y": 576.0, "heading": -72.9}, ...],
  "road_half_width": 129.6, "centerline": [[x, y], ...],
  "editor": {"control_points": [[x, y], ...], "obstacles": [[tx, ty], ...]} }
```

`build_track` validates the payload and instantiates a `Track` (tiles, spawns, racing line, length,
half-width). Likewise `RaceEntry(label, palette)` is the definition of a grid slot; `Car.on_spawn`
instantiates a car from the track's `Spawn` record. There is no `PlayerCar`/`AICar` subclass and no
`RingTrack` class — the four palettes and track shapes are all data. Power-up kinds are a
`StrEnum` + director dispatch ([`gameplay/powerup_types.py`](src/racing/gameplay/powerup_types.py)),
not a subclass per pickup.

**Tests:** `tests/test_tracks.py` (bundled JSON loads), `test_world.py` (validation errors),
`test_track_builder.py` (draft → payload → track), `test_controls.py` (lineup definitions).

---

## Component — allowed, used (`G-P7.1`)

**Where:** [`entities/car.py`](src/racing/entities/car.py), [`entities/brain.py`](src/racing/entities/brain.py),
[`physics/body.py`](src/racing/physics/body.py), [`gameplay/powerups.py`](src/racing/gameplay/powerups.py).

**How:** a car is a composition, not an inheritance hierarchy:

```
Car = Body (physics) + CarTuning (data) + behaviour FSM + race counters + effect timers
      + Brain (keyboard | neural | bot | network input)
```

Any object with `control() -> Intent` is a driver; the rules never ask whether it is human or AI.
The power-up director is a separate component that only writes `Car.speed_factor`, which physics
reads — which is why "a pickup exists" never leaks into the physics code. There is deliberately no
generic ECS: three components per car do not justify a framework.

**Tests:** `test_car.py`, `test_bots.py` (bot brains satisfy the same protocol), `test_powerups.py`.

---

## Singleton — avoided (`G-P8.1`)

**Where it would be tempting:** `Game`, `Audio`, `Race`, the `EventBus`.

**How it is avoided:** there is no global mutable game state. `Game` constructs its services and
passes itself (or the specific dependency) to scenes; `Audio` lives on `Game`; each `Race` owns its
own `EventBus`. Scenes annotate `Game` with `TYPE_CHECKING` imports instead of looking it up.

The one class-level cache (`CarAtlas._cache`) is a **flyweight of immutable, shared assets**, not a
service locator or a mutable singleton. Module-level constants (`settings`, `tuning`) are frozen data.

---

## Service Locator — avoided (`G-P8.2`)

**Where it would be tempting:** a `Services` object with `get_audio()`, `get_track()`.

**How it is avoided:** injection is explicit. `Scene` implementations receive `game` in
`__init__`; `Race` takes `track`, `rules`, `bus`, entries; `Trainer` takes its config and paths;
`Audio` takes its folder. If a class is hard to construct in a test, the dependency is passed in,
not fetched. That is why the whole rules layer runs headless without a window.

---

## Bytecode / Subclass Sandbox — not now

No scripting VM, no mod hooks, no data-driven behaviours beyond the JSON track/car definitions.
Track *shapes* are data; track *behaviour* is code in `gameplay/`. If modding becomes a real
requirement, revisit — not before (`G-0.2`).

---

## Object Pool — MAY, partially present

[`render/particles.py`](src/racing/render/particles.py) keeps skid marks, smoke and blasts in
capacity-capped collections (`MAX_MARKS = 600`, `MAX_SMOKE = 140`, `MAX_BLASTS = 24`) — the churn is
bounded and allocation-free enough that a full Object Pool is not justified yet. Measure first
(`G-P` table, "MAY").

---

# Patterns in practice from the other decks

## Finite state machines (`[D5]`, §5 of the guidelines, `G-F1`…`G-F8`)

- **Transition table as data:** `PHASE_TRANSITIONS` and `CAR_TRANSITIONS` (above) are plain
  dictionaries; `FiniteStateMachine.handle(event)` applies them. There is no `if/elif` chain that
  mutates state in an update method.
- **One owner:** `FiniteStateMachine.change()` runs `exit` → assign → `enter`; nothing else assigns
  `_state`. Unhandled events are a no-op and return `False` (default policy `G-F3`).
- **Hooks:** `StateHooks` (`enter`, `update`, `exit`) are used by `_CarHooks` to reset timers and
  counters on respawn/finish. A sound that must fire once belongs in `enter`, not `update`.
- **Priority:** a tick may publish several events (e.g. lap and finish); the rules pick the single
  highest-priority valid transition and apply it once (`G-F4`). `Race._end_race` deliberately
  publishes `RaceFinished` only when the FSM accepted the `finish` transition.
- **Separate machines:** movement (car FSM) and round state (race FSM) are separate; no combined
  `DrivingWithItem`-style states.

**Tests:** `tests/test_fsm.py` (trace table), `test_race_rules.py`, `test_car.py`.

## Collisions (`[D6]`, §7, `G-COL`)

- **Detection and resolution are separate steps** in [`physics/collision.py`](src/racing/physics/collision.py):
  `resolve_solid_tiles(tiles, body, radius, restitution)` is a broad-phase tile-range scan, then a
  narrow-phase circle-vs-tile penetration test that pushes the body out and kills the closing
  velocity (`restitution = 0.25`). Car-vs-car contacts use the same circle footprint and are
  resolved as separation + damping.
- **Anti-tunnelling:** [`physics/body.py`](src/racing/physics/body.py) substeps motion so no car
  travels more than `MAX_STEP_PX = 9 px` per integration step (cap `MAX_SUBSTEPS = 8`); therefore a
  fast car cannot pass through a tile between ticks.
- **Physics does not decide consequences:** a contact returns a boolean/contact; the rules
  ([`gameplay/race_simulation.py`](src/racing/gameplay/race_simulation.py)) decide crash vs shield vs
  ghost and publish `CarCrashed`. Off-road/off-screen is a band test against the track half-width,
  not a collision.
- **Culling:** the renderer only blits what intersects the camera rect; the physics only checks the
  tiles inside the footprint's tile range.

**Tests:** `tests/test_physics.py` (integration, collisions, tunnelling), `test_race_rules.py`
(crash consequences).

## Event-driven programming (`[D7]`, §8, `G-E`)

- **Commands vs events:** commands are requests (`Intent`, `Command`); events are facts
  (`LapCompleted`, `CarCrashed`). The former is consumed by the physics, the latter by presentation
  and training. They never share a type.
- **Queued, drained once:** `EventBus.publish` appends to a `deque`; the consumer drains the whole
  queue once per tick. This avoids re-entrancy and "handler runs mid-simulation" bugs, and makes the
  event order match the simulation order.
- **Frozen payloads:** all events are `@dataclass(frozen=True, slots=True)` built from values.
- **Command input is level- and edge-triggered separately:** menu keys become commands on KEYDOWN
  (`event_command`), driving keys are sampled as held (`held_commands`).

**Tests:** `tests/test_events.py`, `tests/test_controls.py`.

## Network programming (`[D8]`, §10, `G-N1`…`G-N9`)

- **Host authority with snapshot replication:** the host simulates at 60 Hz, accepts validated
  `INPUT` commands and publishes `SNAPSHOT`s at 20 Hz; clients never simulate — they ease their
  cars to the newest snapshot. See [`net/host_session.py`](src/racing/net/host_session.py),
  [`net/client_session.py`](src/racing/net/client_session.py), and `SNAPSHOT_PERIOD` in
  [`net/session_common.py`](src/racing/net/session_common.py).
- **Message contract:** one datagram = version byte + type byte + compact JSON, `MAX_PACKET = 1200`
  bytes (single-datagram snapshots). The decoder rejects unknown versions/types, bad lengths,
  non-finite numbers and out-of-range sequences; `read_input` clamps intents. See
  [`net/protocol.py`](src/racing/net/protocol.py) and the contract table in
  [`net/README.md`](src/racing/net/README.md).
- **Stale-data policy:** inputs carry monotonic sequence numbers (older ones are ignored), clients
  keep only the newest snapshot, a peer silent for `TIMEOUT` is dropped, and a client silent for
  `LOST_AFTER` leaves. Bounded I/O: at most `MAX_DATAGRAMS_PER_FRAME` datagrams per frame,
  non-blocking sockets.
- **Round ownership:** the host owns map choice, series and restarts; `START` doubles as the restart
  announcement, and the series score rides in every snapshot so clients cannot lag a round behind
  (`G-N8`). Power-ups are simulated only by the host and replicated in snapshots (`G-N9`).
- **Isolation:** `gameplay/` never imports sockets; only `net/` does, and scenes are the only layer
  that knows a session exists.

**Tests:** `tests/test_protocol.py` (encode/decode, rejection), `test_net_session.py`,
`test_net_client.py` (host/client handshake, sequencing, timeouts), `test_discovery.py` (announce
parsing), `test_match.py` (start/series payloads).

---

# How the patterns stay true

- `GUIDELINES.md` §4 is the **decision** table (required / allowed / avoid / not now) and §5–§10
  give the deck-specific rules cited above. Review comments cite those rule IDs.
- `tests/test_architecture.py` fails the build if the required patterns disappear or the layer
  boundaries drift: it asserts the presence of `Scene`, `EventBus` publish/drain,
  `FiniteStateMachine`, `ControlScheme`, `CarAtlas` cache, `Car.body`/`Brain`, `load_track`, and the
  Game loop entry points, plus the one-way imports and the 200-line limit.
- Adding a pattern is a guidelines change first (`G-0.2`): the deck is a catalogue, not a roadmap.
