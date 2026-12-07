"""LAN multiplayer: the host simulates, clients propose inputs (Presentation 8)."""

from racing.net.address import describe, local_address
from racing.net.client_session import ClientSession
from racing.net.host_session import HostSession
from racing.net.protocol import ProtocolError
from racing.net.session_common import RemotePlayer

__all__ = [
    "ClientSession",
    "HostSession",
    "ProtocolError",
    "RemotePlayer",
    "describe",
    "local_address",
]
