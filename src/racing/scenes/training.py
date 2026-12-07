"""Training screens: configure a run, watch it, and read the results.

The scenes live in :mod:`racing.scenes.training_setup`,
:mod:`racing.scenes.training_run` and :mod:`racing.scenes.training_results`;
this module preserves the historical imports and shared names.
"""

from __future__ import annotations

from racing.config import settings
from racing.scenes.training_common import (
    ACCENT,
    MUTED,
    OFF,
    PANEL,
    ROWS,
    SPEEDS,
    TEXT,
    _score_formula,
)
from racing.scenes.training_results import TrainingResultsScene
from racing.scenes.training_run import TrainingRunScene
from racing.scenes.training_setup import TrainingSetupScene

__all__ = [
    "ACCENT",
    "MUTED",
    "OFF",
    "PANEL",
    "ROWS",
    "SPEEDS",
    "TEXT",
    "TrainingResultsScene",
    "TrainingRunScene",
    "TrainingSetupScene",
    "_score_formula",
    "settings",
]
