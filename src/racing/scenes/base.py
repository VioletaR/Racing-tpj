"""Every screen implements the same three methods, so the app loop is trivial."""

from __future__ import annotations

from typing import Protocol

import pygame


class Scene(Protocol):
    def handle_event(self, event: pygame.event.Event) -> None: ...

    def update(self, dt: float) -> None: ...

    def draw(self, surface: pygame.Surface) -> None: ...


def draw_dim(surface: pygame.Surface, alpha: int = 150) -> None:
    """Darken the whole frame behind a modal message."""
    veil = pygame.Surface(surface.get_size(), pygame.SRCALPHA)
    veil.fill((0, 0, 0, alpha))
    surface.blit(veil, (0, 0))


def draw_centered(
    surface: pygame.Surface, text: str, font: pygame.font.Font, y: int, color: tuple[int, int, int]
) -> None:
    rendered = font.render(text, True, color)
    surface.blit(rendered, rendered.get_rect(center=(surface.get_width() // 2, y)))
