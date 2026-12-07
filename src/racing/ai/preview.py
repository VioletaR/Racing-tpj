"""What the network is doing on one recorded frame.

The trainer stores the seven inputs next to each recorded position, so a
preview can run the forward pass from the recording alone — no car, no track,
no simulation. That keeps the picture honest: it is the same numbers the car
was actually driven by.
"""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass
from typing import Any

from racing.ai.network import INPUTS, Network

INPUT_LABELS = ("SPEED", "TURN", "RAY L", "RAY CL", "RAY C", "RAY CR", "RAY R")
OUTPUT_LABELS = ("ACCEL", "BRAKE", "LEFT", "RIGHT")


@dataclass(slots=True)
class Activation:
    """One frame's forward pass, ready to draw."""

    layers: list[list[float]]

    @property
    def inputs(self) -> list[float]:
        return self.layers[0]

    @property
    def outputs(self) -> list[float]:
        return self.layers[-1]

    @property
    def intent(self) -> tuple[float, float]:
        accelerate, brake, left, right = self.outputs
        return (_clamp(accelerate - brake), _clamp(right - left))


def frame_inputs(
    frame: Sequence[float] | dict[str, object], width: int = INPUTS
) -> list[float] | None:
    """The inputs stored in a recording frame, if it has them."""
    if isinstance(frame, dict):
        raw = frame.get("inputs")
        if not isinstance(raw, list) or len(raw) != width:
            return None
        return [float(value) for value in raw]
    if len(frame) < 3 + width:
        return None
    return [float(value) for value in frame[3 : 3 + width]]


def observe(network: Network, frame: Sequence[float] | dict[str, object]) -> Activation | None:
    inputs = frame_inputs(frame, network.layers[0])
    if inputs is None:
        return None
    return Activation(layers=network.forward(inputs))


def _clamp(value: float) -> float:
    return max(-1.0, min(1.0, value))


def normalise_frames(frames: Sequence[object]) -> list[dict[str, Any]]:
    """Upgrade recordings made before replays carried rivals and power-ups.

    Old frames are ``[x, y, heading, *inputs]`` lists of a solo run; they become
    single-car frames so an old champion replay still plays (without rivals or
    live power-ups, which were never recorded).
    """
    result: list[dict[str, Any]] = []
    for frame in frames:
        if isinstance(frame, dict):
            result.append(frame)
            continue
        if not isinstance(frame, list) or len(frame) < 3:
            continue
        entry: dict[str, Any] = {"cars": [[frame[0], frame[1], frame[2]]]}
        if len(frame) >= 3 + INPUTS:
            entry["inputs"] = [float(value) for value in frame[3 : 3 + INPUTS]]
        result.append(entry)
    return result
