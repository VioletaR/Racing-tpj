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


# Shared menu feedback sets: any scene can classify a key without owning bindings.
MENU_MOVE_KEYS = frozenset(
    (
        pygame.K_UP,
        pygame.K_DOWN,
        pygame.K_LEFT,
        pygame.K_RIGHT,
        pygame.K_w,
        pygame.K_a,
        pygame.K_s,
        pygame.K_d,
    )
)
MENU_SELECT_KEYS = frozenset(
    (
        pygame.K_RETURN,
        pygame.K_KP_ENTER,
        pygame.K_SPACE,
        pygame.K_g,
        pygame.K_t,
        pygame.K_n,
        pygame.K_r,
        pygame.K_v,
    )
)
MENU_BACK_KEYS = frozenset((pygame.K_ESCAPE, pygame.K_BACKSPACE, pygame.K_c))
