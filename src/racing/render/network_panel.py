"""A compact picture of a forward pass, for the top corner of any scene.

Small enough to sit over the action: four short columns, thin links, nodes
shaded by activation, and the four outputs as bars with the resulting throttle
and steer. No layout state: draw it wherever a frame is being shown.
"""

from __future__ import annotations

import pygame

from racing.ai.network import Network
from racing.ai.preview import Activation

WIDTH = 440
HEIGHT = 152
PADDING = 14

BACKDROP = (8, 8, 14, 210)
TEXT = (232, 232, 238)
MUTED = (150, 150, 165)
ACCENT = (252, 152, 56)
NODE_COLD = (42, 60, 116)
NODE_HOT = (255, 220, 118)
POSITIVE = (88, 168, 255)
NEGATIVE = (255, 116, 116)
INPUT_SHORT = ("S", "T", "L", "CL", "C", "CR", "R")
INPUT_LEGEND = "SPD TURN RAYx5 PICK PUD BOOST SHIELD GHOST"
OUTPUT_SHORT = ("ACC", "BRK", "LEFT", "RIGHT")


class NetworkPanel:
    width = WIDTH
    height = HEIGHT

    def __init__(self) -> None:
        self._title = pygame.font.Font(None, 22)
        self._tiny = pygame.font.Font(None, 17)

    def draw(
        self,
        target: pygame.Surface,
        activation: Activation | None,
        network: Network | None,
        margin: int = 14,
    ) -> None:
        box = pygame.Rect(target.get_width() - WIDTH - margin, margin, WIDTH, HEIGHT)
        panel = pygame.Surface(box.size, pygame.SRCALPHA)
        panel.fill(BACKDROP)
        target.blit(panel, box.topleft)
        pygame.draw.rect(target, (40, 40, 52), box, width=1, border_radius=6)
        title = self._title.render("NETWORK", True, TEXT)
        target.blit(title, (box.x + PADDING, box.y + 8))
        sizes = self._tiny.render(
            "-".join(str(width) for width in (network.layers if network else ())), True, MUTED
        )
        target.blit(sizes, (box.x + 104, box.y + 12))
        if activation is not None and len(activation.layers[0]) > len(INPUT_SHORT):
            legend = self._tiny.render(INPUT_LEGEND, True, MUTED)
            target.blit(legend, (box.x + PADDING, box.y + 28))
        if activation is None or network is None:
            missing = self._tiny.render("no activations", True, MUTED)
            target.blit(missing, (box.x + PADDING, box.y + 70))
            return
        self._draw_layers(target, box, activation, network)
        self._draw_outputs(target, box, activation)

    def _draw_layers(
        self, target: pygame.Surface, box: pygame.Rect, activation: Activation, network: Network
    ) -> None:
        layers = activation.layers
        top = box.y + 46
        bottom = box.y + HEIGHT - 30
        columns = [box.x + 66 + index * 62 for index in range(len(layers))]
        positions: list[list[tuple[int, int]]] = []
        for index, values in enumerate(layers):
            count = len(values)
            span = bottom - top
            step = span / max(1, count - 1)
            positions.append(
                [
                    (columns[index], round(top + node * step if count > 1 else span / 2))
                    for node in range(count)
                ]
            )
        for index, matrix in enumerate(network.layers_weights()):
            for target_index, row in enumerate(matrix):
                for source, weight in enumerate(row):
                    if abs(weight) < 0.75:
                        continue
                    pygame.draw.line(
                        target,
                        POSITIVE if weight > 0 else NEGATIVE,
                        positions[index][source],
                        positions[index + 1][target_index],
                        1,
                    )
        for index, column in enumerate(positions):
            for node, centre in enumerate(column):
                shade = (layers[index][node] + 1.0) / 2.0
                pygame.draw.circle(target, _mix(NODE_COLD, NODE_HOT, shade), centre, 2)
        if len(positions[0]) <= len(INPUT_SHORT):
            for node, centre in enumerate(positions[0]):
                label = self._tiny.render(INPUT_SHORT[node], True, MUTED)
                target.blit(label, label.get_rect(right=centre[0] - 6, centery=centre[1]))
        throttle, steer = activation.intent
        reading = f"THR {throttle:+.2f}   STR {steer:+.2f}"
        surface = self._tiny.render(reading, True, ACCENT)
        target.blit(surface, (box.x + PADDING, box.y + HEIGHT - 22))

    def _draw_outputs(
        self, target: pygame.Surface, box: pygame.Rect, activation: Activation
    ) -> None:
        start_x = box.x + 262
        for node, value in enumerate(activation.outputs):
            y = box.y + 40 + node * 22
            label = self._tiny.render(OUTPUT_SHORT[node], True, MUTED)
            target.blit(label, (start_x, y))
            bar = pygame.Rect(start_x + 44, y + 3, 96, 8)
            pygame.draw.rect(target, (40, 40, 52), bar, border_radius=3)
            width = int(bar.width * (value + 1.0) / 2.0)
            pygame.draw.rect(target, ACCENT, pygame.Rect(bar.x, bar.y, width, 8), 3)


def _mix(
    first: tuple[int, int, int], second: tuple[int, int, int], amount: float
) -> tuple[int, int, int]:
    ratio = max(0.0, min(1.0, amount))
    return (
        round(first[0] + (second[0] - first[0]) * ratio),
        round(first[1] + (second[1] - first[1]) * ratio),
        round(first[2] + (second[2] - first[2]) * ratio),
    )
