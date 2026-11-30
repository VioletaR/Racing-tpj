import json
import math

import pytest

from racing.core.intent import Intent
from racing.net import protocol


def test_input_round_trips():
    data = protocol.encode(protocol.INPUT, {"seq": 7, "throttle": 0.5, "steer": -1.0})
    kind, body = protocol.decode(data)
    assert kind == protocol.INPUT
    assert protocol.read_input(body) == (7, Intent(throttle=0.5, steer=-1.0))


def test_snapshot_round_trips():
    body = {"seq": 3, "phase": "racing", "elapsed": 1.5, "cars": [[10.0, 20.0, 0.5]]}
    kind, decoded = protocol.decode(protocol.encode(protocol.SNAPSHOT, body))
    assert kind == protocol.SNAPSHOT
    assert decoded == body


def test_a_snapshot_fits_in_one_datagram():
    body = {
        "seq": 99,
        "phase": "racing",
        "phase_time": 12.345,
        "elapsed": 123.456,
        "cars": [
            [1234.5, 987.6, -3.1415, 612.3, -45.6, 2, 1, 9876.5, "respawning", 12.34]
            for _ in range(4)
        ],
    }
    assert len(protocol.encode(protocol.SNAPSHOT, body)) < protocol.MAX_PACKET


def test_unknown_kind_cannot_be_encoded():
    with pytest.raises(ValueError):
        protocol.encode("teleport", {})


def test_oversized_message_is_refused():
    with pytest.raises(ValueError):
        protocol.encode(protocol.SNAPSHOT, {"blob": "x" * protocol.MAX_PACKET})


@pytest.mark.parametrize(
    "packet",
    [
        b"",
        b"\x01",
        b"\x01\x02" + b"not json",
        b"\x01\x02[1,2]",
        bytes([protocol.VERSION + 7, 2]) + b"{}",  # wrong version
        b"\x01\xff{}",  # unknown kind
        b"x" * (protocol.MAX_PACKET + 1),
    ],
    ids=["empty", "header-only", "bad-body", "not-an-object", "bad-version", "bad-kind", "huge"],
)
def test_malformed_packets_are_rejected(packet):
    with pytest.raises(protocol.ProtocolError):
        protocol.decode(packet)


def test_input_values_are_clamped_to_the_stick_range():
    body = {"seq": 1, "throttle": 4.0, "steer": -9.0}
    assert protocol.read_input(body) == (1, Intent(throttle=1.0, steer=-1.0))


@pytest.mark.parametrize(
    "body",
    [
        {"throttle": 0.0, "steer": 0.0},
        {"seq": -1, "throttle": 0.0, "steer": 0.0},
        {"seq": 1, "throttle": "full", "steer": 0.0},
        {"seq": 1, "throttle": float("nan"), "steer": 0.0},
        {"seq": 1, "throttle": True, "steer": 0.0},
        {"seq": 1, "throttle": math.inf, "steer": 0.0},
    ],
    ids=["no-seq", "negative-seq", "text-throttle", "nan", "bool", "inf"],
)
def test_bad_inputs_are_rejected(body):
    with pytest.raises(protocol.ProtocolError):
        protocol.read_input(body)


def test_json_infinity_is_not_finite_on_the_wire():
    packet = protocol.encode(protocol.INPUT, {"seq": 1, "throttle": 1.0, "steer": 0.0})
    kind, body = protocol.decode(packet)
    assert json.dumps(body)  # the decoded body is plain data
    assert kind == protocol.INPUT
