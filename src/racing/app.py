"""Application shell: window, fixed-step loop, scene switching, shared assets."""

from __future__ import annotations

import random

import pygame

from racing.ai.evolution import Genome
from racing.ai.store import load_network
from racing.ai.trainer import Trainer
from racing.config import settings
from racing.controls.lineup import load_lineup, save_lineup
from racing.gameplay.series import Series, choose_map, cycle_length
from racing.net.session import ClientSession, HostSession
from racing.render.track_surface import render_track_map
from racing.scenes.base import Scene
from racing.scenes.title import TitleScene
from racing.world.loader import load_tracks
from racing.world.track import Track


class Game:
    def __init__(self) -> None:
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
        self.lineup = load_lineup(settings.controls_path())
        self.series: Series | None = None
        self.series_best_of = 1
        self.network_mode = "off"  # off | host | join
        self.hot_potato = False  # mode: touching anything explodes
        self.bots = 0  # neural drivers to race against in local races
        self.net_session: HostSession | ClientSession | None = None
        self.last_trainer: Trainer | None = None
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

    @staticmethod
    def _read_tracks() -> list[Track]:
        return load_tracks(settings.tracks_dir()) + load_tracks(settings.saved_tracks_dir())

    def cycle_bots(self, step: int) -> None:
        self.bots = max(0, min(3, self.bots + step))

    def newest_network(self) -> tuple[Genome, tuple[int, ...]] | None:
        """The most recently trained driver and the layout it was bred in."""
        folder = settings.networks_dir()
        if not folder.is_dir():
            return None
        files = sorted(folder.glob("gen_*.json"))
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
            self.scene.handle_event(event)


def main() -> None:
    Game().run()
