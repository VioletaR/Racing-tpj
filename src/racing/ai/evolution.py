"""Breeding a population: elitism, tournament selection, crossover, mutation.

No gradients: a network is scored by racing it, the best few survive untouched,
and the rest are children of tournament winners. Mutation is the exploration,
elitism is the guarantee that the best so far is never lost.
"""

from __future__ import annotations

import random
from dataclasses import dataclass

from racing.ai.network import LAYERS, genome_size, random_genome

Genome = list[float]


@dataclass(slots=True)
class EvolutionConfig:
    population: int = 24  # networks per generation
    heat_size: int = 8  # how many race at once
    generations: int = 8
    seconds: float = 60.0  # sim seconds each heat gets (how much track they see)
    elite: int = 3
    mutate_rate: float = 0.15
    mutate_scale: float = 0.4
    seed: int | None = None
    layers: tuple[int, ...] = LAYERS

    def __post_init__(self) -> None:
        self.population = max(2, self.population)
        self.heat_size = max(1, min(self.heat_size, self.population))
        self.generations = max(1, self.generations)
        self.seconds = max(20.0, self.seconds)
        self.elite = max(1, min(self.elite, self.population))


def first_population(
    count: int,
    rng: random.Random,
    seed_genome: Genome | None = None,
    layers: tuple[int, ...] = LAYERS,
) -> list[Genome]:
    """Random starting weights, or a saved network plus mutations of it.

    A saved network bred for the other perception has the wrong genome length,
    so it is ignored and the run starts from scratch instead of crashing.
    """
    if seed_genome is not None and len(seed_genome) != genome_size(layers):
        seed_genome = None
    if seed_genome is None:
        return [random_genome(rng, layers) for _ in range(count)]
    population = [list(seed_genome)]
    while len(population) < count:
        population.append(mutate(seed_genome, rng, rate=0.5, scale=0.3))
    return population[:count]


def mutate(genome: Genome, rng: random.Random, rate: float = 0.15, scale: float = 0.4) -> Genome:
    return [value + rng.gauss(0.0, scale) if rng.random() < rate else value for value in genome]


def crossover(first: Genome, second: Genome, rng: random.Random) -> Genome:
    return [
        left if rng.random() < 0.5 else right for left, right in zip(first, second, strict=False)
    ]


def tournament(scored: list[tuple[float, Genome]], rng: random.Random, size: int = 3) -> Genome:
    picks = rng.sample(scored, min(size, len(scored)))
    return max(picks, key=lambda item: item[0])[1]


def next_generation(
    scored: list[tuple[float, Genome]], config: EvolutionConfig, rng: random.Random
) -> list[Genome]:
    """The next population: the elite kept, the rest bred from winners."""
    ranked = [genome for _score, genome in sorted(scored, key=lambda item: item[0], reverse=True)]
    population = [list(genome) for genome in ranked[: config.elite]]
    while len(population) < config.population:
        if len(ranked) > 1 and rng.random() < 0.6:
            child = crossover(tournament(scored, rng), tournament(scored, rng), rng)
        else:
            child = list(tournament(scored, rng))
        population.append(mutate(child, rng, config.mutate_rate, config.mutate_scale))
    return population


def check_genome(genome: Genome, layers: tuple[int, ...] = LAYERS) -> Genome:
    if len(genome) != genome_size(layers):
        raise ValueError(f"genome must have {genome_size(layers)} values")
    return [float(value) for value in genome]
