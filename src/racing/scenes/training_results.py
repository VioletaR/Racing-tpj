"""Training results screen: what each generation achieved."""

from __future__ import annotations

from typing import TYPE_CHECKING

import pygame

from racing.ai.trainer import Trainer
from racing.config import settings
from racing.scenes.base import draw_centered
from racing.scenes.preview import ChampionPreviewScene
from racing.scenes.training_common import ACCENT, MUTED, TEXT

if TYPE_CHECKING:
    from racing.app import Game


class TrainingResultsScene:
    def __init__(self, game: Game, trainer: Trainer) -> None:
        self._game = game
        self._trainer = trainer
        self._title = pygame.font.Font(None, 72)
        self._row = pygame.font.Font(None, 30)
        self._small = pygame.font.Font(None, 22)

    def handle_event(self, event: pygame.event.Event) -> None:
        if event.type != pygame.KEYDOWN:
            return
        audio = self._game.audio
        if event.key == pygame.K_ESCAPE:
            audio.ui_back()
            from racing.scenes.setup import SetupScene

            self._game.change_scene(SetupScene(self._game))
        elif event.key == pygame.K_r:
            audio.ui_select()
            from racing.scenes.training_setup import TrainingSetupScene

            self._game.change_scene(TrainingSetupScene(self._game))
        elif event.key in (pygame.K_RETURN, pygame.K_KP_ENTER) and self._trainer.summaries:
            audio.ui_select()
            self._watch()

    def update(self, dt: float) -> None:
        return

    def draw(self, surface: pygame.Surface) -> None:
        surface.fill(settings.BACKGROUND)
        draw_centered(surface, "TRAINING DONE", self._title, 50, TEXT)
        best = self._trainer.summaries[-1] if self._trainer.summaries else None
        if best is None:
            draw_centered(surface, "no generations finished", self._row, 160, MUTED)
        else:
            draw_centered(
                surface,
                f"generation {best.number} on {best.track_name} ({best.goal})   "
                f"best {best.best_score:,.0f}   mean {best.mean_score:,.0f}",
                self._row,
                130,
                ACCENT,
            )
        top = 200
        for summary in self._trainer.summaries[-8:]:
            head = f"gen {summary.number:>2}  {summary.track_name[:18]:<18}"
            surface.blit(self._row.render(head, True, MUTED), (250, top))
            line = (
                f"best {summary.best_score:>9,.0f}   mean {summary.mean_score:>8,.0f}"
                f"   kills {summary.kills:>2}   lives lost {summary.lives_lost:>2}"
            )
            rendered = self._row.render(line, True, TEXT)
            surface.blit(rendered, (rendered.get_rect(right=1040, top=top)))
            top += 36
        totals = (
            f"this run: kills {sum(item.kills for item in self._trainer.summaries)}"
            f"   power-ups {sum(item.powerups for item in self._trainer.summaries)}"
            f"   lives lost {sum(item.lives_lost for item in self._trainer.summaries)}"
        )
        draw_centered(surface, totals, self._small, 168, MUTED)
        if self._trainer.saved_network_path is not None:
            draw_centered(
                surface,
                f"network saved to {self._trainer.saved_network_path.name}",
                self._small,
                surface.get_height() - 140,
                MUTED,
            )
        draw_centered(
            surface,
            "ENTER watch the champion and its network    R train again    ESC back",
            self._small,
            surface.get_height() - 70,
            MUTED,
        )

    def _watch(self) -> None:
        summary = self._trainer.summaries[-1]
        recording = {
            "track": summary.track_name,
            "fps": 30.0,
            "frames": summary.recording,
        }
        self._game.change_scene(
            ChampionPreviewScene(
                self._game,
                recording,
                title=f"GENERATION {summary.number}",
                score=summary.best_score,
                genome=summary.best_genome,
                layers=summary.layers,
            )
        )
