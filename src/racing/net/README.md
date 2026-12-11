# `net/` — LAN multiplayer (Presentation 8)

The only package allowed to touch sockets. The host is authoritative; clients
propose input and adopt snapshots. Everything is UDP, non-blocking, and every
datagram is validated before it is trusted.

## Wire contract (`protocol.py`)

One datagram = one message: **1 version byte + 1 message-type byte + JSON body**,
max **1200 bytes** (single-datagram snapshots). Version is `3`.

| Kind | Direction | Body |
| --- | --- | --- |
| `announce` | host → broadcast | name, game port, players, capacity |
| `hello` / `welcome` / `reject` | client ↔ host | join handshake and refusal reason |
| `start` | host → clients | track, tuning, rules, entries, series length |
| `input` | client → host | sequence number, throttle, steer (clamped, finite) |
| `snapshot` | host → clients | phase, elapsed, power-ups, per-car rows, series score |
| `ping` / `pong` | both ways | RTT measurement |

Decode rejects: unknown version/kind, non-object or non-JSON body, oversized or
too-short packets, non-finite numbers, out-of-range counts. Malformed datagrams
are dropped, never acted on.

## Sessions

| File | Role |
| --- | --- |
| `session_common.py` | shared records and timing budgets: snapshots 20 Hz (host sims at 60 Hz), input 30 Hz, ping 1 s, client lost after 3 s, host drops a silent peer after 8 s, ≤32 datagrams/frame, ≤3 clients (host is P1, four cars total) |
| `host_session.py` | join/leave, validates and sequences client inputs, simulates, broadcasts snapshots, replies to pings, drops silent peers |
| `client_session.py` | handshake, sends input, adopts snapshots and eases visible motion, RTT, reconnection-lost detection |
| `discovery.py` | LAN discovery on UDP **7778**: hosts announce periodically, clients listen and list candidates (broadcast + localhost) |
| `address.py` | picks a sensible local address to advertise |
| `match.py` | builders shared by lobby and race: host race from a start payload, series payload, client read-start |

Ports: game **7777** (`settings.NETWORK_PORT`), discovery **7778**.

## Rules

Client input is a *request*: sequence numbers are monotonic, stale packets are
ignored, and the host alone decides effects (crashes, power-ups, laps). Clients
never simulate; they apply snapshots and stretch motion between them. The host
owns round transitions and series state (included in every snapshot so clients
cannot lag a round behind).
