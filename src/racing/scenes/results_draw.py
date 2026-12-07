"""Standings, series score and footer drawing for the results screen."""

from __future__ import annotations

from typing import TYPE_CHECKING

import pygame

from racing.config import settings
from racing.entities.car import Car
from racing.render.hud import PANEL_ACCENTS
from racing.scenes.base import draw_centered

if TYPE_CHECKING:
    from racing.scenes.results import ResultsScene

TEXT = (238, 238, 238)
MUTED = (160, 160, 170)
ACCENT = (252, 152, 56)


def draw_results(surface: pygame.Surface, scene: ResultsScene) -> None:
    surface.fill(settings.BACKGROUND)
    series = scene._game.series
    heading = "ROUND RESULT" if series is not None else "RESULTS"
    draw_centered(surface, heading, scene._title, 80, TEXT)

    ranking = scene._race.ranking()
    if ranking:
        winner = scene._race.car(ranking[0])
        colour = PANEL_ACCENTS.get(winner.palette, TEXT)
        draw_centered(surface, f"{winner.label} WINS", scene._row, 160, colour)

    top = 220
    for place, car_id in enumerate(ranking, start=1):
        car = scene._race.car(car_id)
        colour = PANEL_ACCENTS.get(car.palette, TEXT)
        line = f"{place}.   {car.label}        {car_status(car)}"
        draw_centered(surface, line, scene._row, top + (place - 1) * 46, colour)

    draw_centered(surface, footer(scene), scene._small, surface.get_height() - 70, MUTED)
    if series is not None:
        labels = [entry.label for entry in scene._race.entries]
        score = "      ".join(f"{label} {wins}" for label, wins in series.score(labels))
        draw_centered(surface, f"BEST OF {series.best_of}      {score}", scene._body, 470, MUTED)
        champion = series.champion()
        if champion is not None:
            draw_centered(surface, f"{champion} WINS THE SERIES", scene._row, 522, ACCENT)
        else:
            draw_centered(surface, next_hint(scene), scene._body, 522, TEXT)


def footer(scene: ResultsScene) -> str:
    if scene._client:
        return "waiting for the host..."
    if scene._host:
        return "ENTER next race      R new match      ESC setup"
    return "R restart      ESC setup"


def next_hint(scene: ResultsScene) -> str:
    return "waiting for the host" if scene._client else "ENTER next round"


def car_status(car: Car) -> str:
    if not car.is_present:
        return "eliminated"
    if car.finished_at is not None:
        return f"{car.finished_at:.2f} s"
    return f"lap {car.laps + 1}"
