"""Car sprite atlas: 36 rotation frames per palette, built once at load.

The source sheet holds one 90 degree quadrant per palette (9 frames every
11.25 degrees). The other three quadrants are derived by exact 90 degree turns,
which is lossless for pixel art, so no car ever calls ``transform.rotate`` while
racing.
"""

from __future__ import annotations

import json
import math
from pathlib import Path
from typing import ClassVar

import pygame

FRAMES_PER_QUADRANT = 9
QUADRANTS = 4
TOTAL_FRAMES = FRAMES_PER_QUADRANT * QUADRANTS
DEGREES_PER_STEP = 90.0 / (FRAMES_PER_QUADRANT - 1)  # 11.25 degrees


class CarAtlas:
    def __init__(self, frames: dict[str, tuple[pygame.Surface, ...]], scale: int) -> None:
        self._frames = frames
        self.scale = scale
        self.frame_size = next(iter(frames.values()))[0].get_size()

    _cache: ClassVar[dict[tuple[str, int], CarAtlas]] = {}

    @classmethod
    def load(cls, meta_path: Path, scale: int = 2) -> CarAtlas:
        key = (str(meta_path), max(1, int(scale)))
        if key not in cls._cache:
            cls._cache[key] = cls._load_uncached(meta_path, scale)
        return cls._cache[key]

    @classmethod
    def _load_uncached(cls, meta_path: Path, scale: int = 2) -> CarAtlas:
        meta = json.loads(meta_path.read_text(encoding="utf-8"))
        sheet = pygame.image.load(str(meta_path.parent / meta["image"])).convert_alpha()
        cell_width = int(meta["cell"]["width"])
        cell_height = int(meta["cell"]["height"])
        scale = max(1, int(scale))

        frames: dict[str, tuple[pygame.Surface, ...]] = {}
        for row in meta["rows"]:
            row_top = int(row["row"]) * cell_height
            base = [
                sheet.subsurface(
                    pygame.Rect(column * cell_width, row_top, cell_width, cell_height)
                ).copy()
                for column in range(FRAMES_PER_QUADRANT)
            ]
            built: list[pygame.Surface] = []
            for quadrant in range(QUADRANTS):
                turn = -90.0 * quadrant  # clockwise, matching screen-space headings
                for cell in base:
                    image = cell if quadrant == 0 else pygame.transform.rotate(cell, turn)
                    built.append(
                        pygame.transform.scale(image, (cell_width * scale, cell_height * scale))
                    )
            frames[str(row["name"])] = tuple(built)
        return cls(frames, scale)

    @staticmethod
    def frame_index(heading: float) -> int:
        """Map a heading (radians, 0 = +x) to the nearest of 36 frames."""
        angle = (math.degrees(heading) + 90.0) % 360.0
        quadrant = int(angle // 90.0) % QUADRANTS
        within = angle - quadrant * 90.0
        step = min(FRAMES_PER_QUADRANT - 1, round(within / DEGREES_PER_STEP))
        return quadrant * FRAMES_PER_QUADRANT + step

    def tinted(self, colour: tuple[int, int, int]) -> CarAtlas:
        """A copy of the atlas recoloured by ``colour`` (rivals are drawn red)."""
        frames = {
            palette: tuple(_tint(sprite, colour) for sprite in row)
            for palette, row in self._frames.items()
        }
        return CarAtlas(frames, self.scale)

    def frame(self, palette: str, heading: float) -> pygame.Surface:
        return self._frames[palette][self.frame_index(heading)]

    @property
    def palettes(self) -> tuple[str, ...]:
        return tuple(self._frames)


def _tint(sprite: pygame.Surface, colour: tuple[int, int, int]) -> pygame.Surface:
    copy = sprite.copy()
    copy.fill((*colour, 255), special_flags=pygame.BLEND_RGBA_MULT)
    return copy
