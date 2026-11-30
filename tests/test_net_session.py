import socket
import time

import pytest

from racing.config.tuning import RaceRules
from racing.core.intent import Intent
from racing.gameplay.race import RaceEntry
from racing.gameplay.series import Series
from racing.net import protocol, session
from racing.net.session import ClientSession, HostSession
from tests.helpers import make_race

TIMEOUT = 2.0


def wait_for(predicate, timeout: float = TIMEOUT) -> bool:
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        if predicate():
            return True
        time.sleep(0.002)
    return False


def pump(host: HostSession, client: ClientSession, dt: float = 0.05) -> None:
    host.poll_lobby()
    host.poll_inputs()
    client.poll()
    client.keepalive(dt)


@pytest.fixture
def host() -> HostSession:
    session_host = HostSession(0)
    yield session_host
    session_host.close()


@pytest.fixture
def client(host: HostSession) -> ClientSession:
    session_client = ClientSession("127.0.0.1", host.port)
    yield session_client
    session_client.close()


def join(host: HostSession, client: ClientSession) -> None:
    assert wait_for(lambda: (pump(host, client), client.connected)[1])


def start(host: HostSession, client: ClientSession) -> None:
    entries = [RaceEntry("P1", "blue"), RaceEntry("P2", "green")]
    host.announce_start("test loop", entries, RaceRules())
    assert wait_for(lambda: (pump(host, client), client.started)[1])


def test_a_client_joins_and_gets_a_car(host, client):
    join(host, client)
    assert client.car_id == 1
    assert [player.car_id for player in host.players] == [1]


def test_duplicate_hello_reuses_the_same_slot(host, client):
    join(host, client)
    for _ in range(3):
        pump(host, client)
    assert len(host.players) == 1
    assert host.players[0].car_id == 1


def test_the_host_announces_the_track_and_rules(host, client):
    join(host, client)
    start(host, client)
    payload = client.start_payload
    assert payload["track"] == "test loop"
    assert [entry["label"] for entry in payload["entries"]] == ["P1", "P2"]
    assert payload["rules"]["laps_to_win"] == RaceRules().laps_to_win


def test_accepted_inputs_reach_the_host(host, client):
    join(host, client)
    start(host, client)

    intents: dict[int, Intent] = {}

    def delivered() -> bool:
        client.send_input(Intent(throttle=1.0, steer=-0.5), 0.1)
        intents.update(host.poll_inputs())
        return intents.get(1) is not None and intents[1].throttle == 1.0

    assert wait_for(delivered)
    assert intents[1].steer == -0.5


def test_stale_sequence_numbers_are_dropped(host):
    fake = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    fake.bind(("127.0.0.1", 0))
    try:
        fake.sendto(protocol.encode(protocol.HELLO, {"name": "x"}), ("127.0.0.1", host.port))
        assert wait_for(lambda: (host.poll_lobby(), host.players)[1])
        fake.sendto(
            protocol.encode(protocol.INPUT, {"seq": 5, "throttle": 1.0, "steer": 0.0}),
            ("127.0.0.1", host.port),
        )
        fake.sendto(
            protocol.encode(protocol.INPUT, {"seq": 3, "throttle": -1.0, "steer": 0.0}),
            ("127.0.0.1", host.port),
        )
        intents: dict[int, Intent] = {}

        def newer_command() -> bool:
            intents.update(host.poll_inputs())
            return intents.get(1) is not None and intents[1].throttle == 1.0

        assert wait_for(newer_command)
        # the stale command must never undo the newer one
        for _ in range(5):
            intents.update(host.poll_inputs())
            time.sleep(0.005)
        assert intents[1].throttle == 1.0
    finally:
        fake.close()


def test_snapshots_reach_the_client(host, client):
    join(host, client)
    start(host, client)
    snapshot = {
        "phase": "racing",
        "phase_time": 0.0,
        "elapsed": 1.0,
        "cars": [[10.0, 20.0, 0.0, 0.0, 0.0, 0, 3, 0.0, "driving", None]],
    }
    host.broadcast(snapshot, 1.0)
    assert wait_for(lambda: (client.poll(), client.snapshot is not None)[1])
    assert client.snapshot["cars"][0][0] == 10.0
    assert client.snapshot["seq"] == 1


def test_a_join_after_the_start_is_refused(host, client):
    join(host, client)
    start(host, client)
    late = ClientSession("127.0.0.1", host.port)
    try:
        assert wait_for(lambda: (host.poll_lobby(), late.poll(), late.rejected)[2])
        assert late.rejected == "race already started"
    finally:
        late.close()


def test_malformed_datagrams_do_not_join(host):
    garbage = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    garbage.bind(("127.0.0.1", 0))
    try:
        for payload in (b"", b"\x01\x02junk", b"z" * 20):
            garbage.sendto(payload, ("127.0.0.1", host.port))
        time.sleep(0.05)
        host.poll_lobby()
        assert host.players == []
    finally:
        garbage.close()


def test_a_silent_client_is_dropped(host, client, monkeypatch):
    join(host, client)
    monkeypatch.setattr(session, "TIMEOUT", 0.01)
    time.sleep(0.05)
    host.poll_lobby()
    assert host.players == []


def test_the_client_reports_a_lost_host(host, client):
    join(host, client)
    host.close()
    assert wait_for(lambda: (client.keepalive(0.05), client.poll(), client.is_lost)[2], timeout=4.0)


def test_a_replica_follows_the_host_over_the_wire(host, client):
    join(host, client)
    start(host, client)
    race = make_race(players=2)
    replica = make_race(track=race.track, players=2)

    for _ in range(180):
        race.update(1 / 60, {0: Intent(throttle=1.0, steer=0.0)})
        host.poll_inputs()
        host.broadcast(race.snapshot(), 1 / 60)
        client.poll()
        client.keepalive(1 / 60)
        if client.snapshot is not None:
            replica.apply_snapshot(client.snapshot, 1 / 60)
        time.sleep(0.001)

    assert replica.car(0).progress > 100.0
    assert abs(replica.car(0).progress - race.car(0).progress) < 150.0
    assert replica.phase_name == race.phase_name


def test_the_start_message_carries_the_series(host, client):
    join(host, client)
    series = Series(best_of=3)
    series.record_win("P1")
    host.announce_start("test loop", [RaceEntry("P1", "blue")], RaceRules(), series=series)
    assert wait_for(lambda: (pump(host, client), client.started)[1])
    payload = client.take_start()
    assert payload is not None
    assert payload["series"] == {"best_of": 3, "rounds": 1, "wins": {"P1": 1}}
