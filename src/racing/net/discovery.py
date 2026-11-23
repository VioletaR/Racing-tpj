"""LAN discovery: hosts announce, clients list what they hear.

Announcements ride on their own UDP port so the game session port stays clean.
A host sends one datagram per second to the broadcast address (and to loopback,
so two instances on one machine can see each other); a client listens, keeps a
list of live games and forgets one it has not heard from for a few seconds.
Broadcast does not cross every phone hotspot, which is why manual address entry
remains as a fallback.
"""

from __future__ import annotations

import socket
import time
from collections.abc import Iterable
from dataclasses import dataclass

from racing.net import protocol

DISCOVERY_PORT = 7778
ANNOUNCE_INTERVAL = 1.0
SERVER_TTL = 3.5
MAX_ANNOUNCEMENTS_PER_POLL = 32
BROADCAST_TARGETS = (("255.255.255.255", DISCOVERY_PORT), ("127.0.0.1", DISCOVERY_PORT))


@dataclass(slots=True)
class ServerInfo:
    address: str
    port: int
    name: str
    players: int
    capacity: int
    last_seen: float

    @property
    def endpoint(self) -> tuple[str, int]:
        return (self.address, self.port)

    @property
    def seats(self) -> str:
        return f"{self.players}/{self.capacity}"


class HostBeacon:
    """Broadcast a host's game to anyone listening for one."""

    def __init__(self, port: int, name: str, capacity: int) -> None:
        self._port = port
        self._name = name[:32]
        self._capacity = capacity
        self._sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        self._sock.setsockopt(socket.SOL_SOCKET, socket.SO_BROADCAST, 1)
        self._sock.setblocking(False)
        self._timer = ANNOUNCE_INTERVAL  # announce on the first update

    def update(self, dt: float, players: int) -> None:
        self._timer += dt
        if self._timer < ANNOUNCE_INTERVAL:
            return
        self._timer = 0.0
        packet = protocol.encode(
            protocol.ANNOUNCE,
            {
                "name": self._name,
                "port": self._port,
                "players": players,
                "capacity": self._capacity,
            },
        )
        for target in BROADCAST_TARGETS:
            try:
                self._sock.sendto(packet, target)
            except OSError:
                continue  # no broadcast route on this interface: keep announcing

    def close(self) -> None:
        self._sock.close()


class DiscoveryClient:
    """Listen for announcements and keep a live server list."""

    def __init__(self) -> None:
        self._sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        self._sock.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        _allow_port_sharing(self._sock)
        self._sock.bind(("", DISCOVERY_PORT))
        self._sock.setblocking(False)
        self._servers: dict[tuple[str, int], ServerInfo] = {}

    def poll(self) -> None:
        now = time.monotonic()
        for _ in range(MAX_ANNOUNCEMENTS_PER_POLL):
            try:
                data, (address, _source_port) = self._sock.recvfrom(protocol.MAX_PACKET + 1)
            except (BlockingIOError, OSError):
                break
            try:
                kind, body = protocol.decode(data)
                if kind != protocol.ANNOUNCE:
                    continue
                name, port, players, capacity = protocol.read_announce(body)
            except protocol.ProtocolError:
                continue
            self._servers[(address, port)] = ServerInfo(
                address=address,
                port=port,
                name=name,
                players=players,
                capacity=capacity,
                last_seen=now,
            )
        self._prune(now)

    def listing(self) -> list[ServerInfo]:
        return merge_listing(self._servers.values())

    def close(self) -> None:
        self._sock.close()

    def _prune(self, now: float) -> None:
        self._servers = {
            endpoint: info
            for endpoint, info in self._servers.items()
            if now - info.last_seen <= SERVER_TTL
        }


def merge_listing(servers: Iterable[ServerInfo]) -> list[ServerInfo]:
    """One row per game: a host on this machine answers on loopback and on its LAN address."""
    best: dict[tuple[str, int], ServerInfo] = {}
    for info in servers:
        key = (info.name, info.port)
        current = best.get(key)
        if current is None or (
            current.address.startswith("127.") and not info.address.startswith("127.")
        ):
            best[key] = info
    return sorted(best.values(), key=lambda info: (info.name.lower(), info.address))


def _allow_port_sharing(sock: socket.socket) -> None:
    """Let several clients on one machine listen to announcements at once."""
    try:
        sock.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEPORT, 1)
    except (AttributeError, OSError):
        return
