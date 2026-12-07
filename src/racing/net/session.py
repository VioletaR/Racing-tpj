"""UDP sessions: host authority and client proposals (Presentation 8).

The host owns the simulation. Clients send sequenced input commands; the host
validates them, applies the rules and publishes snapshots at a fixed rate.
Sockets are non-blocking, each frame processes a bounded number of datagrams,
and a silent peer is dropped rather than allowed to stall the loop.

The implementation lives in ``host_session`` and ``client_session``; this
module keeps the historical import surface for the rest of the game.
"""

from __future__ import annotations

from racing.net.client_session import ClientSession
from racing.net.host_session import HostSession
from racing.net.session_common import Address, RemotePlayer

__all__ = ["Address", "ClientSession", "HostSession", "RemotePlayer"]
