"""Find the address other machines should use to reach this one.

``connect`` on a UDP socket sends no packet — it only asks the routing table
which local address would be used — so this works offline and never touches
the network.
"""

from __future__ import annotations

import socket

_PROBE = ("10.255.255.255", 1)  # any routable address; only used to pick a route


def local_address() -> str | None:
    """This machine's IPv4 address on the local network, if it has one."""
    probe = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    try:
        probe.connect(_PROBE)
        address = probe.getsockname()[0]
        if address and not address.startswith("127."):
            return address
    except OSError:
        pass
    finally:
        probe.close()
    return _hostname_address()


def _hostname_address() -> str | None:
    try:
        address = socket.gethostbyname(socket.gethostname())
    except OSError:
        return None
    return None if address.startswith("127.") else address


def describe(address: str | None, port: int) -> str:
    return f"{address}:{port}" if address else f"this machine's IP:{port}"
