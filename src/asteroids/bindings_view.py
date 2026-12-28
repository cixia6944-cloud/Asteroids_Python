"""The Controller screen, where each control gets one or two buttons: layout and drawing.

As on the settings screen, one layout serves both drawing and clicking.
"""

from dataclasses import dataclass

import pygame

from asteroids.gamepad import CONTROLS, MAX_SLOTS, Bindings, Button, Control
from asteroids.i18n import t
from asteroids.settings import CONTROLLER_ROWS, LABEL_KEYS, Settings
from asteroids.settings_view import LEFT, MIDDLE, RIGHT

CYAN = (0, 224, 255)
WHITE = (255, 255, 255)
DIM = (95, 110, 135)
WARN = (255, 215, 80)
PANEL = (8, 12, 30, 235)

PANEL_WIDTH = 680
ROW_WIDTH = 640
ROW_HEIGHT = 34
ROW_GAP = 3
SLOT_WIDTH = 150
HEADING_HEIGHT = 44
FOOTER_HEIGHT = 62
ARROW_WIDTH = 40
VALUE_WIDTH = 130

# The rows, top to bottom: the two options (stick, turn speed), the controls, Reset, Back.
FIRST_CONTROL = len(CONTROLLER_ROWS)
RESET = FIRST_CONTROL + len(CONTROLS)
BACK = RESET + 1

# The names printed on a pad. These are the labels on the hardware, so they are not translated.
BUTTON_LABELS = {
    Button.A: "A",
    Button.B: "B",
    Button.X: "X",
    Button.Y: "Y",
    Button.BACK: "Back",
    Button.START: "Start",
    Button.LEFT_SHOULDER: "LB",
    Button.RIGHT_SHOULDER: "RB",
    Button.LEFT_STICK: "L3",
    Button.RIGHT_STICK: "R3",
    Button.DPAD_UP: "D-Up",
    Button.DPAD_DOWN: "D-Down",
    Button.DPAD_LEFT: "D-Left",
    Button.DPAD_RIGHT: "D-Right",
    Button.LEFT_TRIGGER: "LT",
    Button.RIGHT_TRIGGER: "RT",
}
CONTROL_KEYS = {
    Control.TURN_LEFT: "bind.turn_left",
    Control.TURN_RIGHT: "bind.turn_right",
    Control.THRUST: "bind.thrust",
    Control.SHIELD: "bind.shield",
    Control.FIRE: "bind.fire",
    Control.PAUSE: "bind.pause",
    Control.SETTINGS: "bind.settings",
    Control.MUTE: "bind.mute",
    Control.QUIT: "bind.quit",
}


def label(button: Button) -> str:
    return BUTTON_LABELS[button]


@dataclass(frozen=True)
class OptionRow:
    """A setting with arrows, like the rows of the settings screen."""

    rect: pygame.Rect
    left: pygame.Rect
    right: pygame.Rect
    value: pygame.Rect


@dataclass(frozen=True)
class ControlRow:
    rect: pygame.Rect
    slots: tuple[pygame.Rect, ...]


@dataclass(frozen=True)
class BindingsLayout:
    panel: pygame.Rect
    heading_center: tuple[int, int]
    options: tuple[OptionRow, ...]
    rows: tuple[ControlRow, ...]
    reset: pygame.Rect
    back: pygame.Rect
    message_center: tuple[int, int]
    hint_center: tuple[int, int]


def make_layout(screen_size: tuple[int, int]) -> BindingsLayout:
    width, height = screen_size
    count = BACK + 1
    step = ROW_HEIGHT + ROW_GAP
    panel = pygame.Rect(0, 0, PANEL_WIDTH, HEADING_HEIGHT + count * step + FOOTER_HEIGHT)
    panel.center = (width // 2, height // 2)

    def row_rect(index: int) -> pygame.Rect:
        rect = pygame.Rect(0, 0, ROW_WIDTH, ROW_HEIGHT)
        rect.centerx = panel.centerx
        rect.top = panel.top + HEADING_HEIGHT + index * step
        return rect

    options = []
    for index in range(FIRST_CONTROL):
        rect = row_rect(index)
        right = pygame.Rect(0, 0, ARROW_WIDTH, ROW_HEIGHT)
        right.midright = (rect.right - 6, rect.centery)
        value = pygame.Rect(0, 0, VALUE_WIDTH, ROW_HEIGHT)
        value.midright = (right.left, rect.centery)
        left = pygame.Rect(0, 0, ARROW_WIDTH, ROW_HEIGHT)
        left.midright = (value.left, rect.centery)
        options.append(OptionRow(rect, left, right, value))
    rows = []
    for index in range(len(CONTROLS)):
        rect = row_rect(FIRST_CONTROL + index)
        slots = []
        right_edge = rect.right - 6
        for _ in range(MAX_SLOTS):
            slot = pygame.Rect(0, 0, SLOT_WIDTH, ROW_HEIGHT - 6)
            slot.midright = (right_edge, rect.centery)
            slots.insert(0, slot)
            right_edge = slot.left - 8
        rows.append(ControlRow(rect, tuple(slots)))
    reset = row_rect(RESET)
    back = row_rect(BACK)
    return BindingsLayout(
        panel,
        (panel.centerx, panel.top + 24),
        tuple(options),
        tuple(rows),
        reset,
        back,
        (panel.centerx, back.bottom + 14),
        (panel.centerx, back.bottom + 34),
    )


def hit(layout: BindingsLayout, pos: tuple[float, float]) -> tuple[int, int | str | None] | None:
    """The row at `pos`, and the part of it: the slot of a control, LEFT, RIGHT or MIDDLE of an
    option, nothing for Reset and Back."""
    if layout.back.collidepoint(pos):
        return BACK, None
    if layout.reset.collidepoint(pos):
        return RESET, None
    for index, option in enumerate(layout.options):
        if option.left.collidepoint(pos):
            return index, LEFT
        if option.right.collidepoint(pos):
            return index, RIGHT
        if option.rect.collidepoint(pos):
            return index, MIDDLE
    for index, row in enumerate(layout.rows):
        for slot, rect in enumerate(row.slots):
            if rect.collidepoint(pos):
                return FIRST_CONTROL + index, slot
        if row.rect.collidepoint(pos):
            return FIRST_CONTROL + index, 0
    return None


def slot_text(bindings: Bindings, control: Control, slot: int) -> str:
    buttons = bindings[control]
    return label(buttons[slot]) if slot < len(buttons) else "-"


def draw(
    screen: pygame.Surface,
    layout: BindingsLayout,
    settings: Settings,
    row: int,
    slot: int,
    listening: bool,
    message: str | None,
    fallback: str,
    hint: str,
    fonts: dict[str, pygame.font.Font],
    language: str,
) -> None:
    panel = pygame.Surface(layout.panel.size, pygame.SRCALPHA)
    pygame.draw.rect(panel, PANEL, panel.get_rect(), border_radius=20)
    pygame.draw.rect(panel, (*CYAN, 150), panel.get_rect(), width=2, border_radius=20)
    screen.blit(panel, layout.panel)
    heading = fonts["label"].render(t(language, "bind.title"), True, WHITE)
    screen.blit(heading, heading.get_rect(center=layout.heading_center))

    for index, (name, option) in enumerate(zip(CONTROLLER_ROWS, layout.options, strict=True)):
        _frame(screen, option.rect, index == row)
        label = fonts["font"].render(t(language, LABEL_KEYS[name]), True, WHITE)
        screen.blit(label, label.get_rect(midleft=(option.rect.left + 14, option.rect.centery)))
        for arrow, rect, enabled in (
            ("<", option.left, settings.can_decrease(name)),
            (">", option.right, settings.can_increase(name)),
        ):
            image = fonts["font"].render(arrow, True, CYAN if enabled else DIM)
            screen.blit(image, image.get_rect(center=rect.center))
        words = settings.text(name, language, lambda key: t(language, key))
        value = fonts["font"].render(words, True, CYAN)
        screen.blit(value, value.get_rect(center=option.value.center))

    bindings = settings.bindings
    for number, (control, part) in enumerate(zip(CONTROLS, layout.rows, strict=True)):
        index = FIRST_CONTROL + number
        _frame(screen, part.rect, index == row)
        name = fonts["font"].render(t(language, CONTROL_KEYS[control]), True, WHITE)
        screen.blit(name, name.get_rect(midleft=(part.rect.left + 14, part.rect.centery)))
        for slot_number, rect in enumerate(part.slots):
            chosen = index == row and slot_number == slot
            _frame(screen, rect, chosen, strong=chosen)
            waiting = chosen and listening
            words = (
                t(language, "bind.listening")
                if waiting
                else slot_text(bindings, control, slot_number)
            )
            color = WARN if waiting else CYAN
            image = fonts["font"].render(words, True, color)
            screen.blit(image, image.get_rect(center=rect.center))

    for target, rect, key in (
        (RESET, layout.reset, "bind.reset"),
        (BACK, layout.back, "settings.back"),
    ):
        _frame(screen, rect, row == target)
        image = fonts["font"].render(t(language, key), True, WHITE)
        screen.blit(image, image.get_rect(center=rect.center))

    # A warning when there is one, otherwise a quiet reminder.
    line = fonts["small"].render(message or fallback, True, WARN if message else (150, 175, 210))
    screen.blit(line, line.get_rect(center=layout.message_center))
    note = fonts["small"].render(hint, True, (150, 175, 210))
    screen.blit(note, note.get_rect(center=layout.hint_center))


def _frame(screen: pygame.Surface, rect: pygame.Rect, selected: bool, strong: bool = False) -> None:
    if selected:
        glow = pygame.Surface(rect.size, pygame.SRCALPHA)
        pygame.draw.rect(glow, (*CYAN, 70 if strong else 35), glow.get_rect(), border_radius=10)
        screen.blit(glow, rect)
    pygame.draw.rect(screen, CYAN if selected else DIM, rect, width=2, border_radius=10)
