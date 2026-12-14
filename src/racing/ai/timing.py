"""Heat timing: how long a training heat runs and the rules it races under."""

from __future__ import annotations

from racing.config.tuning import CarTuning, RaceRules
from racing.world.track import Track

FRAME = 1.0 / 60.0
GUARD_FRAMES = 240  # a heat never runs longer than its time limit plus this
PACE = 0.15  # of top speed a heat must allow for; a learning driver averages about this
MIN_EXTRA_SECONDS = 5.0  # margin on top of the computed lap time


def training_rules() -> RaceRules:
    """The race rules a training heat uses.

    A heat is a short race: one lap, no elimination, and no life lost for being behind
    the camera. A population that gets eliminated in the first corner never sees the
    rest of the track, and a crash still costs the respawn, so leaving the road costs
    time rather than the run.
    """
    return RaceRules(
        laps_to_win=1,
        lives=5,
        countdown=0.0,
        offscreen_life_loss=False,
        life_loss=False,
    )


def heat_seconds(track: Track, rules: RaceRules, seconds: float) -> float:
    """The configured heat length, raised so a learning driver can reach the finish."""
    needed = rules.laps_to_win * track.length / (CarTuning().max_speed * PACE)
    return max(seconds, needed + MIN_EXTRA_SECONDS)
