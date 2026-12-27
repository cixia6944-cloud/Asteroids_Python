"""Drawing the touch buttons. Where they are, and which are held, comes from touch.py."""

import pygame
from pygame import Surface

from asteroids.touch import Action, Button

GLYPH = (236, 250, 255)
EDGE = (170, 215, 255)
HELD = (0, 224, 255)
# Drawn this many times larger and scaled down, for smooth edges.
SUPERSAMPLE = 3
# Translucent, so a rock behind a button can still be seen.
REST_ALPHA = 56
HELD_ALPHA = 150


def glyph_points(action: Action, radius: float) -> list[tuple[float, float]]:
    """The outline of a button's symbol, around (0, 0)."""
    r = radius
    if action is Action.LEFT:
        return [(-0.4 * r, 0), (0.25 * r, -0.45 * r), (0.25 * r, 0.45 * r)]
    if action is Action.RIGHT:
        return [(0.4 * r, 0), (-0.25 * r, -0.45 * r), (-0.25 * r, 0.45 * r)]
    if action is Action.THRUST:
        return [(0, -0.45 * r), (0.45 * r, 0.35 * r), (0, 0.12 * r), (-0.45 * r, 0.35 * r)]
    if action is Action.SHIELD:
        return [
            (0, -0.5 * r),
            (0.42 * r, -0.3 * r),
            (0.36 * r, 0.15 * r),
            (0, 0.52 * r),
            (-0.36 * r, 0.15 * r),
            (-0.42 * r, -0.3 * r),
        ]
    return []


def draw_button(button: Button, held: bool) -> Surface:
    scale = SUPERSAMPLE
    radius = button.radius
    size = int(radius * 2 + 6)
    big = Surface((size * scale, size * scale), pygame.SRCALPHA)
    middle = (size * scale // 2, size * scale // 2)
    color = HELD if held else EDGE
    pygame.draw.circle(big, (*color, HELD_ALPHA if held else REST_ALPHA), middle, radius * scale)
    pygame.draw.circle(big, (*color, 235 if held else 150), middle, radius * scale, 3 * scale)

    glyph = (*GLYPH, 255 if held else 200)
    if button.action is Action.FIRE:
        for fraction, width in ((0.5, 3), (0.2, 0)):
            pygame.draw.circle(big, glyph, middle, radius * fraction * scale, width * scale)
    elif button.action is Action.PAUSE:
        bar = radius * 0.28
        for side in (-1, 1):
            rect = pygame.Rect(0, 0, bar * scale, radius * 0.95 * scale)
            rect.center = (middle[0] + side * radius * 0.28 * scale, middle[1])
            pygame.draw.rect(big, glyph, rect, border_radius=int(scale))
    else:
        points = [
            (middle[0] + x * scale, middle[1] + y * scale)
            for x, y in glyph_points(button.action, radius)
        ]
        pygame.draw.polygon(big, glyph, points)
    return pygame.transform.smoothscale(big, (size, size))


def make_button_images(buttons: tuple[Button, ...]) -> dict[Action, tuple[Surface, Surface]]:
    """Each button drawn once at rest and once held, so a frame only has to blit them."""
    return {b.action: (draw_button(b, held=False), draw_button(b, held=True)) for b in buttons}
