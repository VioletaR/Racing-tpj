"""A tiny feed-forward network: tanh layers, weights in one flat genome.

Seven inputs (speed, rotation, five rangefinder points), two hidden layers and
four outputs (accelerate, brake, left, right). Pure Python on purpose: the game
already runs without numpy, and a few hundred multiply-adds per car per tick is
cheap next to the simulation.
"""

from __future__ import annotations

import math
import random
from collections.abc import Sequence
from itertools import pairwise
from operator import mul

INPUTS = 7  # road-only perception
INPUTS_POWERUPS = 14  # road + pickups, puddles and own effect timers
OUTPUTS = 4
HIDDEN: tuple[int, ...] = (12, 8)
LAYERS: tuple[int, ...] = (INPUTS, *HIDDEN, OUTPUTS)
LAYERS_POWERUPS: tuple[int, ...] = (INPUTS_POWERUPS, *HIDDEN, OUTPUTS)


def layers_for(perception: str) -> tuple[int, ...]:
    """The layout a training run uses for the chosen perception."""
    return LAYERS_POWERUPS if perception == "powerups" else LAYERS


def perception_of(layers: Sequence[int]) -> str:
    return "powerups" if layers[0] == INPUTS_POWERUPS else "road"


def genome_size(layers: Sequence[int] = LAYERS) -> int:
    """Weights and biases for every layer, flattened."""
    total = 0
    for source, target in pairwise(layers):
        total += source * target + target
    return total


def random_genome(rng: random.Random, layers: Sequence[int] = LAYERS) -> list[float]:
    return [rng.uniform(-1.0, 1.0) for _ in range(genome_size(layers))]


class Network:
    """Weights as row-major lists; ``activate`` is one pass of tanh layers."""

    def __init__(self, genome: Sequence[float], layers: Sequence[int] = LAYERS) -> None:
        if len(genome) != genome_size(layers):
            raise ValueError(f"genome has {len(genome)} values, expected {genome_size(layers)}")
        self.layers = tuple(layers)
        self.genome = list(genome)
        self._weights: list[list[list[float]]] = []
        self._biases: list[list[float]] = []
        cursor = 0
        for source, target in pairwise(self.layers):
            matrix: list[list[float]] = []
            for _ in range(target):
                row = self.genome[cursor : cursor + source]
                cursor += source
                matrix.append(row)
            bias = self.genome[cursor : cursor + target]
            cursor += target
            self._weights.append(matrix)
            self._biases.append(bias)

    def layers_weights(self) -> list[list[list[float]]]:
        """Weight matrices, one per layer pair (a preview draws these)."""
        return self._weights

    def forward(self, inputs: Sequence[float]) -> list[list[float]]:
        """Every layer's activation, input layer first — what a preview draws."""
        layers = [list(inputs)]
        values = layers[0]
        for matrix, bias in zip(self._weights, self._biases, strict=False):
            source = values
            values = [
                math.tanh(sum(map(mul, row, source)) + offset)
                for row, offset in zip(matrix, bias, strict=False)
            ]
            layers.append(values)
        return layers

    def activate(self, inputs: Sequence[float]) -> list[float]:
        return self.forward(inputs)[-1]
