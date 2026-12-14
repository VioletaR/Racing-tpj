# Memory lane

A top-down arcade racer in the spirit of Micro Machines: small cars on a table-top circuit, no walls,
fall off the tarmac and lose a life. 
- Rui Padinha (102936)
- Violeta Ramos (113170)

![A race in progress](screenshots/race.png)

## Quickstart

```bash
uv sync          # create the environment from uv.lock
uv run racing    # start the game
```


## Features

- Circuits: three bundled table-top tracks with a chequered start line and obstacles, random
  circuit generation, and an in-game map editor. See [world/](src/racing/world/README.md) and
  [editor](src/racing/scenes/README.md).
- Players and controls: one to four players on the same keyboard, each with a remappable key
  scheme saved to `controls.json`. See [controls/](src/racing/controls/README.md).
- Race rules: three lives each, laps, standings, crash recovery and elimination, in
  [gameplay/](src/racing/gameplay/README.md).
- Power-ups: eight pickups on the racing line: speed, global rush, sticky puddle, extra life,
  bomb, shield, ghost and lightning. Same package,
  [gameplay/](src/racing/gameplay/README.md).
- Modes: a best-of-3 or best-of-5 series with random maps per round, and a hot-potato mode where
  touching another car explodes both. Same package,
  [gameplay/](src/racing/gameplay/README.md).
- Driving feel: an arcade model with speed-scaled steering, lateral grip and skid marks and tyre
  smoke when a car slides. See [physics/](src/racing/physics/README.md) and
  [render/](src/racing/render/README.md).
- Neural drivers: bots bred by evolution, with training screens, a live view of the network, and
  a `BOTS` row to race against a saved driver. See [ai/](src/racing/ai/README.md).
- LAN multiplayer: up to four players over UDP with LAN discovery, host authority and snapshot
  replication, with the host's trained bots filling spare grid slots. See [net/](src/racing/net/README.md).
- Sound: an engine voice and cues for pickups, crashes, laps and menus. See
  [audio/](src/racing/audio/README.md).

