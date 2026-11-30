import random

from racing.ai.evolution import (
    EvolutionConfig,
    check_genome,
    crossover,
    first_population,
    mutate,
    next_generation,
)
from racing.ai.network import genome_size


def scored_population(count: int, rng: random.Random):
    return [(float(index), [float(index)] * genome_size()) for index in range(count)]


def test_a_fresh_population_is_random_but_sized():
    population = first_population(6, random.Random(1))
    assert len(population) == 6
    assert all(len(genome) == genome_size() for genome in population)
    assert population[0] != population[1]


def test_resuming_seeds_the_population_with_the_saved_network():
    seed = [0.5] * genome_size()
    population = first_population(5, random.Random(2), seed)
    assert population[0] == seed
    assert any(genome != seed for genome in population[1:])


def test_elites_survive_into_the_next_generation():
    config = EvolutionConfig(population=6, heat_size=6, elite=2, seed=7)
    scored = scored_population(6, random.Random(0))
    population = next_generation(scored, config, random.Random(7))
    assert len(population) == config.population
    assert population[0] == scored[-1][1]
    assert population[1] == scored[-2][1]


def test_breeding_is_reproducible_with_a_seed():
    config = EvolutionConfig(population=8, heat_size=8, seed=3)
    scored = scored_population(8, random.Random(0))
    first = next_generation(scored, config, random.Random(11))
    second = next_generation(scored, config, random.Random(11))
    assert first == second


def test_mutation_and_crossover_keep_the_genome_size():
    rng = random.Random(4)
    left = [0.0] * genome_size()
    right = [1.0] * genome_size()
    assert len(mutate(left, rng, rate=1.0, scale=1.0)) == genome_size()
    assert len(crossover(left, right, rng)) == genome_size()


def test_a_malformed_genome_is_rejected():
    try:
        check_genome([0.0])
    except ValueError:
        return
    raise AssertionError("check_genome accepted a short genome")
