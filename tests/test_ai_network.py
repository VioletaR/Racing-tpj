import random
from itertools import pairwise

import pytest

from racing.ai.network import LAYERS, Network, genome_size, random_genome


def test_genome_size_matches_the_layers():
    expected = sum(source * target + target for source, target in pairwise(LAYERS))
    assert genome_size() == expected
    assert len(random_genome(random.Random(1))) == expected


def test_a_network_round_trips_through_its_genome():
    genome = random_genome(random.Random(3))
    network = Network(genome)
    clone = Network(network.genome)
    assert clone.activate([0.1, -0.2, 0.3, 0.4, 0.5, 0.6, 0.7]) == network.activate(
        [0.1, -0.2, 0.3, 0.4, 0.5, 0.6, 0.7]
    )


def test_activations_are_tanh_bounded():
    network = Network(random_genome(random.Random(4)))
    outputs = network.activate([9.0, -9.0, 1.0, 0.0, 1.0, 0.0, 1.0])
    assert len(outputs) == 4
    assert all(-1.0 <= value <= 1.0 for value in outputs)


def test_activation_is_deterministic():
    genome = random_genome(random.Random(5))
    first = Network(genome).activate([0.5] * 7)
    second = Network(genome).activate([0.5] * 7)
    assert first == second


def test_a_wrong_sized_genome_is_rejected():
    with pytest.raises(ValueError):
        Network([0.0, 1.0])
