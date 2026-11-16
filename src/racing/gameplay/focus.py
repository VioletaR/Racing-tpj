"""Which car the camera should follow.

The leader is decided by continuous race progress, and the camera keeps its car
unless another is *clearly* ahead. Without that margin, two cars trading places
flip the leader flag several times a second and the camera visibly wobbles.
"""

from __future__ import annotations

from collections.abc import Callable, Sequence

from racing.entities.car import Car


def choose_focus(
    cars: Sequence[Car],
    current_id: int | None,
    progress: Callable[[Car], float],
    margin: float,
) -> int | None:
    """Car id to follow: the current one, unless another leads by ``margin``."""
    present = [car for car in cars if car.is_present]
    if not present:
        return None
    best = max(present, key=progress)
    if current_id is None:
        return best.car_id

    current = next((car for car in present if car.car_id == current_id), None)
    if current is None:
        return best.car_id
    if best.car_id == current.car_id:
        return current_id
    return best.car_id if progress(best) - progress(current) > margin else current_id
