import math

from racing.config import settings
from racing.render.sprites import TOTAL_FRAMES, CarAtlas

ATLAS = settings.car_atlas_path()


def test_frame_index_uses_the_screen_heading_convention():
    assert CarAtlas.frame_index(-math.pi / 2) == 0  # north
    assert CarAtlas.frame_index(0.0) == 9  # east
    assert CarAtlas.frame_index(math.pi / 2) == 18  # south
    assert CarAtlas.frame_index(math.pi) == 27  # west


def test_frame_index_is_stable_under_full_turns():
    for heading in (0.0, 1.0, -2.5):
        assert CarAtlas.frame_index(heading) == CarAtlas.frame_index(heading + math.tau)


def test_atlas_builds_every_palette_and_rotation(display):
    atlas = CarAtlas.load(ATLAS, scale=2)
    assert atlas.palettes == ("white", "blue", "green", "orange")
    assert atlas.frame_size == (64, 64)
    for palette in atlas.palettes:
        for index in range(TOTAL_FRAMES):
            assert atlas.frame(palette, math.radians(index * 10)).get_size() == (64, 64)


def test_east_and_north_frames_differ(display):
    atlas = CarAtlas.load(ATLAS, scale=2)
    north = atlas.frame("blue", -math.pi / 2)
    east = atlas.frame("blue", 0.0)
    import pygame

    assert pygame.image.tostring(north, "RGBA") != pygame.image.tostring(east, "RGBA")
