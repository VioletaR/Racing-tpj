import time

import pytest

from racing.net import discovery, protocol
from racing.net.discovery import (
    DiscoveryClient,
    HostBeacon,
    ServerInfo,
    merge_listing,
)


def test_announce_round_trips():
    body = {"name": "violeta-laptop", "port": 7777, "players": 2, "capacity": 4}
    kind, decoded = protocol.decode(protocol.encode(protocol.ANNOUNCE, body))
    assert kind == protocol.ANNOUNCE
    assert protocol.read_announce(decoded) == ("violeta-laptop", 7777, 2, 4)


@pytest.mark.parametrize(
    "body",
    [
        {"port": 7777, "players": 1, "capacity": 4},
        {"name": "", "port": 7777, "players": 1, "capacity": 4},
        {"name": "x" * 33, "port": 7777, "players": 1, "capacity": 4},
        {"name": "host", "port": 0, "players": 1, "capacity": 4},
        {"name": "host", "port": 70000, "players": 1, "capacity": 4},
        {"name": "host", "port": "7777", "players": 1, "capacity": 4},
        {"name": "host", "port": 7777, "players": -1, "capacity": 4},
        {"name": "host", "port": 7777, "players": 1, "capacity": 0},
    ],
    ids=[
        "no-name",
        "empty-name",
        "long-name",
        "port-zero",
        "port-high",
        "port-text",
        "neg",
        "no-cap",
    ],
)
def test_bad_announcements_are_rejected(body):
    with pytest.raises(protocol.ProtocolError):
        protocol.read_announce(body)


def test_a_client_hears_a_host_beacon():
    beacon = HostBeacon(7777, "test host", 4)
    client = DiscoveryClient()
    try:
        beacon.update(1.0, players=2)
        assert _wait_for(client, lambda: bool(client.listing()))
        servers = client.listing()
        assert len(servers) == 1  # loopback and LAN announcements are one game
        assert servers[0].name == "test host"
        assert servers[0].port == 7777
        assert servers[0].seats == "2/4"
    finally:
        client.close()
        beacon.close()


def test_announcements_update_the_player_count():
    beacon = HostBeacon(7777, "test host", 4)
    client = DiscoveryClient()
    try:
        beacon.update(1.0, players=1)
        assert _wait_for(client, lambda: bool(client.listing()))
        beacon.update(1.0, players=3)
        assert _wait_for(client, lambda: client.listing()[0].players == 3)
    finally:
        client.close()
        beacon.close()


def test_servers_expire_when_announcements_stop(monkeypatch):
    monkeypatch.setattr(discovery, "SERVER_TTL", 0.05)
    beacon = HostBeacon(7777, "test host", 4)
    client = DiscoveryClient()
    try:
        beacon.update(1.0, players=1)
        assert _wait_for(client, lambda: bool(client.listing()))
        beacon.close()
        time.sleep(0.1)
        client.poll()
        assert client.listing() == []
    finally:
        client.close()


def _wait_for(client: DiscoveryClient, predicate, timeout: float = 2.0) -> bool:
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        client.poll()
        if predicate():
            return True
        time.sleep(0.005)
    return False


def test_one_game_is_listed_once_across_its_addresses():
    now = 0.0
    listing = merge_listing(
        [
            ServerInfo("127.0.0.1", 7777, "host", 1, 4, now),
            ServerInfo("192.168.1.5", 7777, "host", 2, 4, now),
            ServerInfo("192.168.1.6", 7777, "other host", 1, 4, now),
        ]
    )
    assert len(listing) == 2
    assert [entry.address for entry in listing] == ["192.168.1.5", "192.168.1.6"]
    assert listing[0].players == 2
