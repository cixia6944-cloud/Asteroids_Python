"""The settings screen: where its parts are, and how it is drawn.

One layout serves both drawing and clicking, so what you see is what a tap hits.
"""

from dataclasses import dataclass

import pygame

from asteroids.constants import (
    SETTINGS_ARROW_WIDTH,
    SETTINGS_PANEL_WIDTH,
    SETTINGS_ROW_GAP,
    SETTINGS_ROW_HEIGHT,
    SETTINGS_ROW_WIDTH,
    SETTINGS_VALUE_WIDTH,
)
from asteroids.i18n import t
from asteroids.settings import LABEL_KEYS, ROWS, Settings

CYAN = (0, 224, 255)
WHITE = (255, 255, 255)
DIM = (95, 110, 135)
PANEL = (8, 12, 30, 225)
HEADING_HEIGHT = 96
PADDING = 28

CONTROLLER = len(ROWS)  # The row that opens the Controller screen, after the settings rows.
BACK = CONTROLLER + 1  # The Back button.

LEFT, RIGHT, MIDDLE = "left", "right", "middle"


@dataclass(frozen=True)
class RowLayout:
    rect: pygame.Rect
    left: pygame.Rect  # The tap target of the left arrow.
    right: pygame.Rect
    value: pygame.Rect  # Between the arrows, where the value is drawn.


@dataclass(frozen=True)
class SettingsLayout:
    panel: pygame.Rect
    heading_center: tuple[int, int]
    rows: tuple[RowLayout, ...]
    controller: pygame.Rect
    back: pygame.Rect


def make_layout(screen_size: tuple[int, int]) -> SettingsLayout:
    width, height = screen_size
    count = len(ROWS) + 2
    panel_height = HEADING_HEIGHT + count * (SETTINGS_ROW_HEIGHT + SETTINGS_ROW_GAP) + PADDING
    panel = pygame.Rect(0, 0, SETTINGS_PANEL_WIDTH, panel_height)
    panel.center = (width // 2, height // 2)
    rows = []
    for index in range(len(ROWS)):
        top = panel.top + HEADING_HEIGHT + index * (SETTINGS_ROW_HEIGHT + SETTINGS_ROW_GAP)
        rect = pygame.Rect(0, top, SETTINGS_ROW_WIDTH, SETTINGS_ROW_HEIGHT)
        rect.centerx = panel.centerx
        # From the right: the right arrow, the value, then the left arrow.
        right = pygame.Rect(0, 0, SETTINGS_ARROW_WIDTH, SETTINGS_ROW_HEIGHT)
        right.midright = (rect.right - 8, rect.centery)
        value = pygame.Rect(0, 0, SETTINGS_VALUE_WIDTH, SETTINGS_ROW_HEIGHT)
        value.midright = (right.left, rect.centery)
        left = pygame.Rect(0, 0, SETTINGS_ARROW_WIDTH, SETTINGS_ROW_HEIGHT)
        left.midright = (value.left, rect.centery)
        rows.append(RowLayout(rect, left, right, value))
    step = SETTINGS_ROW_HEIGHT + SETTINGS_ROW_GAP
    controller = rows[-1].rect.copy()
    controller.top += step
    back = controller.copy()
    back.top += step
    return SettingsLayout(panel, (panel.centerx, panel.top + 48), tuple(rows), controller, back)


def hit(layout: SettingsLayout, pos: tuple[float, float]) -> tuple[int, str] | None:
    """Which row, and which part of it, a click or tap at `pos` landed on."""
    if layout.back.collidepoint(pos):
        return BACK, MIDDLE
    if layout.controller.collidepoint(pos):
        return CONTROLLER, MIDDLE
    for index, row in enumerate(layout.rows):
        if row.left.collidepoint(pos):
            return index, LEFT
        if row.right.collidepoint(pos):
            return index, RIGHT
        if row.rect.collidepoint(pos):
            return index, MIDDLE
    return None


def draw(
    screen: pygame.Surface,
    layout: SettingsLayout,
    settings: Settings,
    selected: int,
    fonts: dict[str, pygame.font.Font],
    language: str,
) -> None:
    panel = pygame.Surface(layout.panel.size, pygame.SRCALPHA)
    pygame.draw.rect(panel, PANEL, panel.get_rect(), border_radius=20)
    pygame.draw.rect(panel, (*CYAN, 150), panel.get_rect(), width=2, border_radius=20)
    screen.blit(panel, layout.panel)
    heading = fonts["large"].render(t(language, "settings.title"), True, WHITE)
    screen.blit(heading, heading.get_rect(center=layout.heading_center))

    for index, (name, row) in enumerate(zip(ROWS, layout.rows, strict=True)):
        _draw_frame(screen, row.rect, index == selected)
        label = fonts["label"].render(t(language, LABEL_KEYS[name]), True, WHITE)
        screen.blit(label, label.get_rect(midleft=(row.rect.left + 20, row.rect.centery)))
        for arrow, rect, enabled in (
            ("<", row.left, settings.can_decrease(name)),
            (">", row.right, settings.can_increase(name)),
        ):
            image = fonts["label"].render(arrow, True, CYAN if enabled else DIM)
            screen.blit(image, image.get_rect(center=rect.center))
        words = settings.text(name, language, lambda key: t(language, key))
        value = fonts["label"].render(words, True, CYAN)
        screen.blit(value, value.get_rect(center=row.value.center))

    _draw_frame(screen, layout.controller, selected == CONTROLLER)
    label = fonts["label"].render(t(language, "settings.controller"), True, WHITE)
    screen.blit(
        label, label.get_rect(midleft=(layout.controller.left + 20, layout.controller.centery))
    )
    arrow = fonts["label"].render(">", True, CYAN)
    screen.blit(
        arrow, arrow.get_rect(midright=(layout.controller.right - 28, layout.controller.centery))
    )

    _draw_frame(screen, layout.back, selected == BACK)
    back = fonts["label"].render(t(language, "settings.back"), True, WHITE)
    screen.blit(back, back.get_rect(center=layout.back.center))


def _draw_frame(screen: pygame.Surface, rect: pygame.Rect, selected: bool) -> None:
    if selected:
        # The screen has no alpha of its own, so a see-through fill needs a surface that has.
        glow = pygame.Surface(rect.size, pygame.SRCALPHA)
        pygame.draw.rect(glow, (*CYAN, 45), glow.get_rect(), border_radius=12)
        screen.blit(glow, rect)
    pygame.draw.rect(screen, CYAN if selected else DIM, rect, width=2, border_radius=12)
