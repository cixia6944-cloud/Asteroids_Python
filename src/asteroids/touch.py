"""
Touch controls: where the on-screen buttons are, and which of them each finger is holding.

This module knows nothing about pygame, so it can be tested without a window. The game feeds it
finger positions in game pixels and reads back which buttons are held.

Each finger is tracked by its own id, so several can be down at once: one thumb turning while the
other thrusts and fires.
"""

import sys
from dataclasses import dataclass
from enum import Enum, auto

from asteroids.constants import (
    HEIGHT,
    TOUCH_BUTTON_RADIUS,
    TOUCH_FIRE_RADIUS,
    TOUCH_MARGIN,
    TOUCH_PAUSE_RADIUS,
    TOUCH_PAUSE_REACH,
    TOUCH_REACH,
    WIDTH,
)


class Action(Enum):
    LEFT = auto()
    RIGHT = auto()
    THRUST = auto()
    FIRE = auto()
    SHIELD = auto()
    PAUSE = auto()


@dataclass(frozen=True)
class Button:
    action: Action
    center: tuple[float, float]
    radius: float
    reach: float = TOUCH_REACH

    def closeness(self, pos) -> float | None:
        """How far into the button's reach a point is: 0 at the center, 1 at the edge of the
        reach. None if the point is beyond it."""
        distance = ((pos[0] - self.center[0]) ** 2 + (pos[1] - self.center[1]) ** 2) ** 0.5
        ratio = distance / (self.radius * self.reach)
        return ratio if ratio <= 1 else None


def layout() -> tuple[Button, ...]:
    """Turning on the left, thrust and fire on the right, pause at the top."""
    radius = TOUCH_BUTTON_RADIUS
    low = HEIGHT - TOUCH_MARGIN - TOUCH_FIRE_RADIUS - 20
    left_x = TOUCH_MARGIN + radius
    gap = 16
    fire_x = WIDTH - TOUCH_MARGIN - TOUCH_FIRE_RADIUS
    thrust_x = fire_x - TOUCH_FIRE_RADIUS - gap - radius
    return (
        Button(Action.LEFT, (left_x, low), radius),
        Button(Action.RIGHT, (left_x + 2 * radius + gap, low), radius),
        Button(Action.THRUST, (thrust_x, low), radius),
        Button(Action.FIRE, (fire_x, low), TOUCH_FIRE_RADIUS),
        # Above thrust, where the thumb that holds it can slide up to it.
        Button(Action.SHIELD, (thrust_x, low - 2 * radius - gap), radius - 6),
        Button(
            Action.PAUSE,
            (WIDTH // 2 + 110, TOUCH_MARGIN + TOUCH_PAUSE_RADIUS - 6),
            TOUCH_PAUSE_RADIUS,
            TOUCH_PAUSE_REACH,
        ),
    )


class TouchPad:
    def __init__(self, buttons: tuple[Button, ...] | None = None):
        self.buttons = buttons or layout()
        # Buttons that do nothing yet, such as the shield before its level.
        self.disabled: set[Action] = set()
        self.fingers: dict[int, Action] = {}

    def button_at(self, pos) -> Action | None:
        """The button a finger at this point is on. The nearest wins where reaches overlap."""
        best, best_closeness = None, 2.0
        for button in self.buttons:
            if button.action in self.disabled:
                continue
            closeness = button.closeness(pos)
            if closeness is not None and closeness < best_closeness:
                best, best_closeness = button.action, closeness
        return best

    def press(self, finger: int, pos) -> Action | None:
        """A finger went down. Returns the button it landed on, if any."""
        return self.move(finger, pos)

    def move(self, finger: int, pos) -> Action | None:
        """A finger moved. Returns a button it has just slid onto, so that a thumb can roll from
        one button to the next. Sliding off every button lets go."""
        action = self.button_at(pos)
        previous = self.fingers.get(finger)
        if action is None:
            self.fingers.pop(finger, None)
            return None
        self.fingers[finger] = action
        return action if action is not previous else None

    def release(self, finger: int):
        self.fingers.pop(finger, None)

    def clear(self):
        """Let go of everything, for when the touch events can't be trusted to arrive."""
        self.fingers.clear()

    @property
    def held(self) -> frozenset[Action]:
        return frozenset(self.fingers.values()) - self.disabled


def is_touch_device() -> bool:
    """Whether the browser's main pointer is a finger. False on the desktop, where nothing can
    tell, so the controls appear when the first touch arrives instead."""
    if sys.platform != "emscripten":
        return False
    try:
        import platform

        return bool(platform.window.matchMedia("(pointer: coarse)").matches)
    except Exception:
        return False
