"""Track selector state: maps, the RANDOM entry, and the generated slot."""

from __future__ import annotations

import random

import pygame

from racing.config import settings
from racing.gameplay.series import choose_map
from racing.render.track_surface import render_track_map
from racing.world.loader import load_tracks
from racing.world.track import Track

GENERATED_PREFIX = "Random Circuit"


def cycle_choice(count: int, index: int, random_map: bool, step: int) -> tuple[int, bool]:
    """Track selector state: maps 0..count-1 then a RANDOM entry after them."""
    if count <= 0:
        return 0, False
    if random_map:
        if step > 0:
            return 0, False
        if step < 0:
            return count - 1, False
        return index % count, True
    index += step
    if index >= count:
        return count - 1, True
    if index < 0:
        return 0, True
    return index, False


class TrackSelectMixin:
    """The live track list, the current selection and its baked-map cache."""

    tracks: list[Track]
    track_index: int
    random_map: bool
    _rng: random.Random
    _surface: pygame.Surface | None
    _surface_index: int

    @property
    def track(self) -> Track:
        return self.tracks[self.track_index]

    def select_track(self, index: int) -> None:
        self.track_index = index % len(self.tracks)
        self.random_map = False

    def cycle_track(self, step: int) -> None:
        """Move through the maps, with a RANDOM entry after the last one."""
        self.track_index, self.random_map = cycle_choice(
            len(self.tracks), self.track_index, self.random_map, step
        )

    def pick_random_map(self) -> None:
        """Draw the map for this race (never the one already selected)."""
        index = choose_map([track.name for track in self.tracks], self.track.name, self._rng)
        self.track_index = index
        self.random_map = True

    def add_track(self, track: Track) -> int:
        """Put a generated circuit in the live list (never on disk)."""
        self.tracks.append(track)
        return len(self.tracks) - 1

    def add_generated_track(self, track: Track) -> int:
        """Keep one session-only generated map: a new one replaces the old."""
        for index, existing in enumerate(self.tracks):
            if existing.name.startswith(GENERATED_PREFIX):
                self.tracks[index] = track
                return index
        self.tracks.append(track)
        return len(self.tracks) - 1

    @staticmethod
    def _read_tracks() -> list[Track]:
        return load_tracks(settings.tracks_dir()) + load_tracks(settings.saved_tracks_dir())

    def reload_tracks(self, select: str | None = None) -> None:
        """Re-read both track directories, optionally selecting one by name."""
        self.tracks = self._read_tracks()
        if select is not None:
            for index, track in enumerate(self.tracks):
                if track.name == select:
                    self.track_index = index
                    break
        self._surface = None
        self._surface_index = -1

    @property
    def track_surface(self) -> pygame.Surface:
        """Baked map for the selected track; only the current one is kept."""
        if self._surface is None or self._surface_index != self.track_index:
            self._surface = render_track_map(self.track)
            self._surface_index = self.track_index
        return self._surface
