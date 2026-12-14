# `net/`: LAN multiplayer

Part of the [racing package](../README.md); repository overview in the [root README](../../../README.md).

This is the only package that touches sockets. The host is authoritative: it simulates the race and
publishes snapshots, while clients send input and adopt the host's state. Everything is UDP and
non-blocking, and every datagram is validated before it is acted on. The design rules behind this
package are in [GUIDELINES.md](../../../GUIDELINES.md) §10, and the replicated state itself is
produced by [gameplay/](../gameplay/README.md).

## Wire contract (`protocol.py`)

One datagram is one message: a version byte, a message-type byte, then a JSON body. Packets are
capped at 1200 bytes so a snapshot always fits in one datagram. The version is 3.

| Kind | Direction | Body |
| --- | --- | --- |
| `announce` | host to broadcast | name, game port, players, capacity |
| `hello`, `welcome`, `reject` | client and host | join handshake and refusal reason |
| `start` | host to clients | track, tuning, rules, entries, series length |
| `input` | client to host | sequence number, throttle, steer |
| `snapshot` | host to clients | phase, elapsed, power-ups, one row per car, series score |
| `ping`, `pong` | both ways | round-trip time |

`decode` rejects an unknown version or kind, a body that is not a JSON object, packets that are too
short or too long, non-finite numbers and out-of-range counts. `read_input` clamps throttle and steer
to (-1, 1), and `read_announce` takes the sender's address from the datagram rather than the body, so
a host cannot claim to be at another machine's address.

## Sessions

| File | Role |
| --- | --- |
| `session_common.py` | shared records and timing budgets |
| `host_session.py` | joins and leaves, validates and sequences client input, simulates, broadcasts snapshots, answers pings, drops silent peers |
| `client_session.py` | handshake, input sending, snapshot adoption, round-trip timing, detection of a lost host |
| `discovery.py` | LAN discovery: hosts announce, clients listen and list candidates |
| `address.py` | picks the local address to advertise |
| `match.py` | builders shared by the lobby and the race: host race from a start payload, series payload, client read-start |

Timing budgets, all in `session_common.py`:

| Constant | Value | Meaning |
| --- | --- | --- |
| `SNAPSHOT_PERIOD` | 1/20 s | snapshot rate while the host simulates at 60 Hz |
| `INPUT_PERIOD` | 1/30 s | how often a client sends its intent |
| `PING_PERIOD` | 1 s | round-trip probe |
| `TIMEOUT` | 8 s | silence before the host drops a client |
| `LOST_AFTER` | 3 s | silence before a client leaves |
| `MAX_DATAGRAMS_PER_FRAME` | 32 | bounded parsing per frame |

Up to three clients join; the host is P1, so four cars in total. Game traffic uses UDP 7777
(`settings.NETWORK_PORT`) and discovery uses UDP 7778.

The host may also line up its trained bots in the free slots. `LobbyScene._host_entries` appends
`BOT1`, `BOT2` and so on after the joined players, up to the number of track spawns, and the host
race gives those cars `NeuralDriver` brains. Clients do not need the network file: the bots are
normal entries in the `START` payload, and the client renders them like any other car.

## How a race plays out online

1. The host lobby announces the game on the discovery port and waits for joins.
2. On `START`, the host builds the race and sends the payload describing the track, rules, tuning,
   entries and series length. The same message doubles as the restart announcement for the next round.
3. Each tick the host applies the local player's intent plus the newest intent from every client, then
   simulates. Client input is accepted only when its sequence number is newer than the last accepted
   one, so stale packets are ignored.
4. Every 1/20 s the host publishes a snapshot. Clients never simulate; they apply the snapshot and ease
   visible motion between them.
5. The host owns round transitions and the series score. The score rides in every snapshot because it
   changes after the next round has already been announced.
6. A client that hears nothing for `LOST_AFTER` leaves the race; a client the host has not heard from
   for `TIMEOUT` is dropped from the grid.

Clients render power-ups from the snapshot: zone cooldowns, live puddles and per-car boost, slow,
shield and ghost timers all travel with the state.
