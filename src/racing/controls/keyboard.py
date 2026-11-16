"""Keyboard driver: the only place that samples the physical keyboard."""

from __future__ import annotations

import pygame

from racing.controls.commands import ControlScheme, held_commands, to_intent
from racing.core.intent import Intent


class KeyboardBrain:
    """A :class:`~racing.entities.brain.Brain` backed by a control scheme."""

    def __init__(self, scheme: ControlScheme) -> None:
        self._scheme = scheme

    def control(self) -> Intent:
        pressed = pygame.key.get_pressed()
        return to_intent(held_commands(pressed, self._scheme))
