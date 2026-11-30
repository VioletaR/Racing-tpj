"""Headless pygame: tests must never open a window or need a sound card."""

import os

import pytest

os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
os.environ.setdefault("SDL_AUDIODRIVER", "dummy")

import pygame


@pytest.fixture(scope="session")
def display():
    pygame.init()
    screen = pygame.display.set_mode((320, 240))
    yield screen
    pygame.quit()
