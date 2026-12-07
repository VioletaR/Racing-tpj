"""Client side: snapshots, lost hosts and replica convergence over the wire."""

import time

import pytest

from racing.config.tuning import RaceRules
from racing.core.intent import Intent
from racing.gameplay.race_types import RaceEntry
from racing.net.client_session import ClientSession
from racing.net.host_session import HostSession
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
