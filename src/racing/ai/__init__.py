"""Learned drivers: a small feed-forward network evolved, not back-propagated.

The population is trained (trained creatures racing) inside the game: each
generation puts networks in cars, scores them by how far they get, and breeds
the survivors. Nothing here imports pygame; the training loop is a plain
simulation so the screens can run it as fast as the CPU allows.
"""

from racing.ai.driver import NeuralDriver
from racing.ai.evolution import EvolutionConfig, Genome
from racing.ai.network import Network
from racing.ai.track_field import RoadField

__all__ = ["EvolutionConfig", "Genome", "Network", "NeuralDriver", "RoadField"]
