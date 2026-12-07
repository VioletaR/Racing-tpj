"""Application shell: window, fixed-step loop, scene switching, shared assets."""

from __future__ import annotations

import random
from pathlib import Path

import pygame

from racing.ai.evolution import Genome
from racing.ai.store import cycle_network, list_networks, load_network
from racing.ai.trainer import Trainer
from racing.audio.audio import Audio
from racing.config import settings
from racing.controls.lineup import load_lineup, save_lineup
from racing.gameplay.series import Series, choose_map, cycle_length
from racing.net.session import ClientSession, HostSession
from racing.render.track_surface import render_track_map
from racing.scenes.base import Scene
from racing.scenes.title import TitleScene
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


class Game:
    def __init__(self) -> None:
        # Ask for a small mono mix before pygame.init() starts the mixer.
        pygame.mixer.pre_init(22050, -16, 1, 512)
        pygame.init()
        self.screen = pygame.display.set_mode((settings.WINDOW_WIDTH, settings.WINDOW_HEIGHT))
        pygame.display.set_caption(settings.CAPTION)
        self.clock = pygame.time.Clock()
        self.running = True
        self.debug = False

        self.tracks: list[Track] = self._read_tracks()
        if not self.tracks:
            raise RuntimeError(f"no tracks found in {settings.tracks_dir()}")
        self.track_index = 0
        self.random_map = False  # TRACK row's RANDOM entry: draw a map per race
        self.lineup = load_lineup(settings.controls_path())
        self.series: Series | None = None
        self.series_best_of = 1
        self.network_mode = "off"  # off | host | join
        self.hot_potato = False  # mode: touching anything explodes
        self.bots = 0  # neural drivers to race against in local races
        self.bot_network: Path | None = None  # which saved driver the bots use (None = newest)
        self.net_session: HostSession | ClientSession | None = None
        self.last_trainer: Trainer | None = None
        self.audio = Audio()
        self._rng = random.Random()
        self._surface: pygame.Surface | None = None
        self._surface_index = -1

        self.scene: Scene = TitleScene(self)
        self._accumulator = 0.0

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

    def cycle_bots(self, step: int) -> None:
        self.bots = max(0, min(3, self.bots + step))

    def saved_networks(self) -> list[Path]:
        return list_networks(settings.networks_dir())

    def select_bot_network(self, step: int) -> None:
        """Choose which saved driver the bots load; ``None`` means the newest."""
        self.bot_network = cycle_network(self.saved_networks(), self.bot_network, step)

    def bot_network_label(self) -> str:
        if not self.saved_networks():
            return "OFF (no trained drivers)"
        if self.bot_network is None or self.bot_network not in self.saved_networks():
            return "NEWEST"
        return self.bot_network.name

    def bots_network(self) -> tuple[Genome, tuple[int, ...]] | None:
        """The saved driver the bots use, and the layout it was bred in."""
        folder = settings.networks_dir()
        files = list_networks(folder)
        if not files:
            return None
        path = self.bot_network if self.bot_network in files else files[-1]
        loaded = load_network(path)
        if loaded is None:
            return None
        genome, _meta, layers = loaded
        return genome, layers

    def newest_network(self) -> tuple[Genome, tuple[int, ...]] | None:
        """The most recently trained driver (used to seed the next training run)."""
        folder = settings.networks_dir()
        files = list_networks(folder)
        if not files:
            return None
        loaded = load_network(files[-1])
        if loaded is None:
            return None
        genome, _meta, layers = loaded
        return genome, layers

    def cycle_mode(self) -> None:
        self.hot_potato = not self.hot_potato

    def cycle_network(self) -> None:
        self.network_mode = {"off": "host", "host": "join", "join": "off"}[self.network_mode]

    def cycle_series(self, step: int = 1) -> None:
        self.series_best_of = cycle_length(self.series_best_of, step)

    def start_series(self, best_of: int) -> None:
        self.series = Series(best_of=best_of)
        self._select_random_map()

    def next_round(self) -> None:
        if self.series is not None:
            self._select_random_map()

    def _select_random_map(self) -> None:
        if self.series is None:
            return
        index = choose_map([track.name for track in self.tracks], self.series.last_map, self._rng)
        self.select_track(index)
        self.series.last_map = self.track.name

    def close_network(self) -> None:
        if self.net_session is not None:
            self.net_session.close()
            self.net_session = None

    def save_lineup(self) -> None:
        save_lineup(self.lineup, settings.controls_path())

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

    def change_scene(self, scene: Scene) -> None:
        self.audio.stop_engine()
        self.scene = scene

    def quit(self) -> None:
        self.running = False

    def run(self) -> None:
        try:
            while self.running:
                self._frame()
        finally:
            pygame.quit()

    def _frame(self) -> None:
        frame_dt = self.clock.tick(settings.FPS) / 1000.0
        self._poll_events()
        if not self.running:
            return
        self._accumulator += min(frame_dt, settings.MAX_FRAME_DT)
        while self._accumulator >= settings.STEP:
            self.scene.update(settings.STEP)
            self._accumulator -= settings.STEP
        self.scene.draw(self.screen)
        pygame.display.flip()

    def _poll_events(self) -> None:
        for event in pygame.event.get():
            if event.type == pygame.QUIT:
                self.running = False
                return
            if event.type == pygame.KEYDOWN and event.key == pygame.K_F1:
                self.debug = not self.debug
                continue
            if event.type == pygame.KEYDOWN and event.key == pygame.K_F2:
                self.audio.toggle_mute()
                continue
            self.scene.handle_event(event)


def main() -> None:
    Game().run()
