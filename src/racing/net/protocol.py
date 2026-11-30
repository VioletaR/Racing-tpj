"""LAN wire contract (Presentation 8: "message contract").

One datagram is one message: a version byte, a message-type byte, then a JSON
body. Every field is validated on arrival — an unknown version, unknown type,
oversized packet, stale sequence or out-of-range value is dropped instead of
being trusted. Payloads stay well under a typical 1500-byte MTU so a snapshot
is a single datagram.
"""

from __future__ import annotations

import json
import math
import struct
from typing import Any

from racing.core.intent import Intent

VERSION = 3  # snapshot rows gained shield/ghost timers
MAX_PACKET = 1200  # bytes, comfortably below a typical MTU
MAX_CLIENTS = 3  # the host is player one, so four cars in total

HELLO = "hello"
WELCOME = "welcome"
START = "start"
INPUT = "input"
SNAPSHOT = "snapshot"
PING = "ping"
PONG = "pong"
REJECT = "reject"
ANNOUNCE = "announce"

_KINDS = (HELLO, WELCOME, START, INPUT, SNAPSHOT, PING, PONG, REJECT, ANNOUNCE)
_CODES = {kind: index for index, kind in enumerate(_KINDS)}
_HEADER = struct.Struct("!BB")


class ProtocolError(Exception):
    """A datagram that does not obey the contract; drop it, never act on it."""


def encode(kind: str, body: dict[str, Any]) -> bytes:
    code = _CODES.get(kind)
    if code is None:
        raise ValueError(f"unknown message kind {kind!r}")
    payload = json.dumps(body, separators=(",", ":")).encode("utf-8")
    packet = _HEADER.pack(VERSION, code) + payload
    if len(packet) > MAX_PACKET:
        raise ValueError(f"{kind} message is {len(packet)} bytes, over the {MAX_PACKET} limit")
    return packet


def decode(data: bytes) -> tuple[str, dict[str, Any]]:
    if not 2 <= len(data) <= MAX_PACKET:
        raise ProtocolError(f"bad length {len(data)}")
    version, code = _HEADER.unpack_from(data)
    if version != VERSION:
        raise ProtocolError(f"bad version {version}")
    if code >= len(_KINDS):
        raise ProtocolError(f"bad kind {code}")
    try:
        body = json.loads(data[2:].decode("utf-8"))
    except (UnicodeDecodeError, ValueError) as exc:
        raise ProtocolError("body is not JSON") from exc
    if not isinstance(body, dict):
        raise ProtocolError("body is not an object")
    return _KINDS[code], body


def number(body: dict[str, Any], key: str) -> float:
    value = body.get(key)
    if not isinstance(value, int | float) or isinstance(value, bool):
        raise ProtocolError(f"{key} is not a number")
    result = float(value)
    if not math.isfinite(result):
        raise ProtocolError(f"{key} is not finite")
    return result


def count(body: dict[str, Any], key: str, limit: int) -> int:
    value = body.get(key)
    if not isinstance(value, int) or isinstance(value, bool) or not 0 <= value <= limit:
        raise ProtocolError(f"{key} is not a valid count")
    return value


def clamped(value: float) -> float:
    return max(-1.0, min(1.0, value))


def read_input(body: dict[str, Any]) -> tuple[int, Intent]:
    """Sequence number and intent from a client INPUT message."""
    sequence = count(body, "seq", 1 << 30)
    intent = Intent(
        throttle=clamped(number(body, "throttle")),
        steer=clamped(number(body, "steer")),
    )
    return sequence, intent


def read_announce(body: dict[str, Any]) -> tuple[str, int, int, int]:
    """Name, game port, players and capacity from a discovery ANNOUNCE.

    The sender's address comes from the datagram itself, never from the body:
    a host cannot claim to be at somebody else's IP.
    """
    name = body.get("name")
    if not isinstance(name, str) or not 0 < len(name) <= 32:
        raise ProtocolError("announce name is not a short string")
    port = body.get("port")
    if not isinstance(port, int) or isinstance(port, bool) or not 1 <= port <= 65535:
        raise ProtocolError("announce port is out of range")
    players = count(body, "players", 8)
    capacity = count(body, "capacity", 8)
    if capacity < 1:
        raise ProtocolError("announce capacity is zero")
    return name, port, players, capacity
