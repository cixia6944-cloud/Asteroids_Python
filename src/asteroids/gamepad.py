"""Game controller input, turned into what the game understands. No pygame.

The layout is the standard one that SDL calls a "game controller", which is how an Xbox,
PlayStation or Switch pad looks to the game whatever its own numbering. Names follow the Xbox pad.

Aiming: by default either stick points the ship the way the stick points, at once. So the sticks
are not used for thrust or shield; those are buttons. A setting turns that off ("classic"): the
left stick then turns (left, right), thrusts (up) and raises the shield (down), as a d-pad does.

The other controls are **bindings**: each control (thrust, fire, pause...) has one or two buttons,
the defaults below, changed on the Controller screen. What never changes:

    A ... confirm in menus      B ... back in menus      X ... clear a binding (that screen)
    D-pad and left stick ... move through menus
"""

import math
from enum import Enum, auto

from asteroids.constants import (
    AIM_TURN_EASE,
    AIM_TURN_MIN,
    AIM_TURN_STEP,
    TURN_SPEED_DEFAULT,
)
from asteroids.touch import Action

AXIS_MAX = 32767  # What SDL reports at full deflection.
# A stick counts as pushed past ON and as released below OFF. The gap stops a stick resting near
# the edge from flickering, and the dead zone itself (OFF) absorbs the drift of a worn stick.
STICK_ON = 0.5
STICK_OFF = 0.3
# A stick that falls by more than this between two game steps (a sixtieth of a second), and ends
# up short of STICK_EDGE, is on its way back to the middle: its direction is not trusted and the
# ship keeps its heading. Judged per step, not per report, because the two axes of a stick are
# reported one at a time. Near the edge the reach of a stick wobbles as it is turned round the
# gate, and that is a turn, so nothing is held back there.
STICK_RETREAT = 0.2
STICK_EDGE = 0.8
# A stick that is returning is trusted again once it is pushed out to the edge, or this far past
# the nearest it got to the middle.
STICK_REGAIN = 0.2
TRIGGER_ON = 0.4
TRIGGER_OFF = 0.25
MAX_SLOTS = 2  # Buttons per control.


def turn_factor(level: int) -> float:
    """How much faster than the tuning the ship turns toward a stick, for a turn speed setting."""
    return 2 ** ((level - TURN_SPEED_DEFAULT) / 4)


def aim_turn(angle: int, target: int, factor: float = 1.0) -> int:
    """The ship's angle one step after `angle` when a stick points at `target`: it turns the short
    way round by a share of the gap, so a small change eases in, but by at least a little (so it
    arrives) and at most a lot (so a half turn is quick)."""
    gap = (target - angle + 180) % 360 - 180
    turn_by = min(
        max(abs(gap) * AIM_TURN_EASE * factor, AIM_TURN_MIN * factor), AIM_TURN_STEP * factor
    )
    if abs(gap) <= turn_by:
        return target % 360
    return round(angle + turn_by * (1 if gap > 0 else -1)) % 360


class Button(Enum):
    A = auto()
    B = auto()
    X = auto()
    Y = auto()
    BACK = auto()
    START = auto()
    LEFT_SHOULDER = auto()
    RIGHT_SHOULDER = auto()
    LEFT_STICK = auto()  # Pressing the stick in.
    RIGHT_STICK = auto()
    DPAD_UP = auto()
    DPAD_DOWN = auto()
    DPAD_LEFT = auto()
    DPAD_RIGHT = auto()
    LEFT_TRIGGER = auto()  # An axis that is treated as a button.
    RIGHT_TRIGGER = auto()


class Axis(Enum):
    LEFT_X = auto()
    LEFT_Y = auto()
    RIGHT_X = auto()
    RIGHT_Y = auto()
    TRIGGER_LEFT = auto()
    TRIGGER_RIGHT = auto()


class Control(Enum):
    """Something a player can do, to which buttons are bound."""

    TURN_LEFT = auto()
    TURN_RIGHT = auto()
    THRUST = auto()
    SHIELD = auto()
    FIRE = auto()
    PAUSE = auto()  # Also starts the game and confirms.
    SETTINGS = auto()
    MUTE = auto()
    QUIT = auto()  # Leaves the pause screen for the title.


type Bindings = dict[Control, tuple[Button, ...]]

DEFAULT_BINDINGS: Bindings = {
    Control.TURN_LEFT: (Button.DPAD_LEFT,),
    Control.TURN_RIGHT: (Button.DPAD_RIGHT,),
    Control.THRUST: (Button.RIGHT_TRIGGER, Button.DPAD_UP),
    Control.SHIELD: (Button.X, Button.LEFT_TRIGGER),
    Control.FIRE: (Button.A, Button.RIGHT_SHOULDER),
    Control.PAUSE: (Button.START,),
    Control.SETTINGS: (Button.Y,),
    Control.MUTE: (Button.RIGHT_STICK,),
    Control.QUIT: (Button.BACK,),
}
CONTROLS = tuple(DEFAULT_BINDINGS)  # In the order the Controller screen lists them.
# The held controls: read on each step, like held keys.
HELD = {
    Control.TURN_LEFT: Action.LEFT,
    Control.TURN_RIGHT: Action.RIGHT,
    Control.THRUST: Action.THRUST,
    Control.SHIELD: Action.SHIELD,
}


def default_bindings() -> Bindings:
    return dict(DEFAULT_BINDINGS)


def valid_bindings(bindings: Bindings) -> bool:
    """Every control has one or two different buttons, and no button is used twice."""
    if set(bindings) != set(CONTROLS):
        return False
    used = [button for buttons in bindings.values() for button in buttons]
    return len(used) == len(set(used)) and all(
        1 <= len(buttons) <= MAX_SLOTS and len(set(buttons)) == len(buttons)
        for buttons in bindings.values()
    )


def bind(
    bindings: Bindings, control: Control, slot: int, button: Button
) -> tuple[Bindings, Control | None]:
    """Put `button` in a slot of `control`. A button belongs to one control, so it is taken from
    any other. Returns the new bindings, or the old ones and the control that would be left with
    no button at all, which is refused."""
    other = next((c for c, buttons in bindings.items() if c != control and button in buttons), None)
    if other is not None and len(bindings[other]) == 1:
        return bindings, other
    result = dict(bindings)
    if other is not None:
        result[other] = tuple(b for b in bindings[other] if b != button)
    mine = list(bindings[control])
    if button in mine:
        # Already one of its buttons: in the other slot, the two swap places.
        mine[mine.index(button)], mine[min(slot, len(mine) - 1)] = (
            mine[min(slot, len(mine) - 1)],
            button,
        )
    elif slot < len(mine):
        mine[slot] = button
    else:
        mine.append(button)
    result[control] = tuple(mine[:MAX_SLOTS])
    return result, None


def clear(bindings: Bindings, control: Control, slot: int) -> tuple[Bindings, bool]:
    """Empty a slot. The last button of a control stays: returns whether anything was cleared."""
    buttons = bindings[control]
    if slot >= len(buttons) or len(buttons) == 1:
        return bindings, False
    result = dict(bindings)
    result[control] = tuple(b for i, b in enumerate(buttons) if i != slot)
    return result, True


class Command(Enum):
    """Something that happens once, when a button goes down."""

    UP = auto()
    DOWN = auto()
    LEFT = auto()
    RIGHT = auto()
    CONFIRM = auto()  # A
    BACK = auto()  # B
    CLEAR = auto()  # X
    FIRE = auto()
    PAUSE = auto()
    SETTINGS = auto()
    MUTE = auto()
    QUIT = auto()


FIXED_COMMANDS = {
    Button.A: Command.CONFIRM,
    Button.B: Command.BACK,
    Button.X: Command.CLEAR,
    Button.DPAD_UP: Command.UP,
    Button.DPAD_DOWN: Command.DOWN,
    Button.DPAD_LEFT: Command.LEFT,
    Button.DPAD_RIGHT: Command.RIGHT,
}
CONTROL_COMMANDS = {
    Control.FIRE: Command.FIRE,
    Control.PAUSE: Command.PAUSE,
    Control.SETTINGS: Command.SETTINGS,
    Control.MUTE: Command.MUTE,
    Control.QUIT: Command.QUIT,
}
MENU_STICK = {
    (Axis.LEFT_X, -1): Command.LEFT,
    (Axis.LEFT_X, 1): Command.RIGHT,
    (Axis.LEFT_Y, -1): Command.UP,  # SDL reports stick up as negative.
    (Axis.LEFT_Y, 1): Command.DOWN,
}
CLASSIC_STICK = {
    (Axis.LEFT_X, -1): Action.LEFT,
    (Axis.LEFT_X, 1): Action.RIGHT,
    (Axis.LEFT_Y, -1): Action.THRUST,
    (Axis.LEFT_Y, 1): Action.SHIELD,
}
TRIGGERS = {Axis.TRIGGER_LEFT: Button.LEFT_TRIGGER, Axis.TRIGGER_RIGHT: Button.RIGHT_TRIGGER}
STICKS = {"left": (Axis.LEFT_X, Axis.LEFT_Y), "right": (Axis.RIGHT_X, Axis.RIGHT_Y)}


class Gamepad:
    """What is held on the pad or pads, which can be several at once."""

    def __init__(self) -> None:
        self.bindings: Bindings = default_bindings()
        # True: a stick points the ship. False: classic, the left stick turns, thrusts and shields.
        self.stick_aims = True
        self.buttons: set[Button] = set()
        self.axes: dict[Axis, float] = {}  # -1 to 1, as last reported.
        self.pushed: dict[tuple[Axis, int], bool] = {key: False for key in MENU_STICK}
        self.aiming: dict[str, bool] = {"left": False, "right": False}
        # Where each aiming stick last pointed firmly. See `move` for why it is kept.
        self.targets: dict[str, float] = {}
        self.reach: dict[str, float] = {}  # How far each stick was pushed at the last step.
        self.stable: dict[str, float] = {}  # Where each pointed at the last step.
        self.returning: dict[str, float] = {}  # Sticks on their way back: how near the middle.
        self.pressed: Button | None = None  # The last button to go down, until it is taken.

    def clear(self) -> None:
        """Forget everything held, for when releases may never arrive (a pad unplugged)."""
        self.buttons.clear()
        self.axes.clear()
        self.pushed = {key: False for key in MENU_STICK}
        self.aiming = {"left": False, "right": False}
        self.targets.clear()
        self.reach.clear()
        self.stable.clear()
        self.returning.clear()
        self.pressed = None

    def take_pressed(self) -> Button | None:
        """The button that went down since this was last called, if any."""
        button, self.pressed = self.pressed, None
        return button

    def press(self, button: Button) -> list[Command]:
        self.buttons.add(button)
        self.pressed = button
        commands = []
        if button in FIXED_COMMANDS:
            commands.append(FIXED_COMMANDS[button])
        for control, bound in self.bindings.items():
            if button in bound and control in CONTROL_COMMANDS:
                commands.append(CONTROL_COMMANDS[control])
        return commands

    def release(self, button: Button) -> None:
        self.buttons.discard(button)

    def move(self, axis: Axis, raw: int) -> list[Command]:
        """An axis moved to `raw` (-32768 to 32767). Returns the commands it caused."""
        value = max(-1.0, min(1.0, raw / AXIS_MAX))
        self.axes[axis] = value
        if axis in TRIGGERS:
            button = TRIGGERS[axis]
            held = button in self.buttons
            if value > (TRIGGER_OFF if held else TRIGGER_ON):
                return [] if held else self.press(button)
            self.release(button)
            return []
        for side, (x, y) in STICKS.items():
            if axis in (x, y):
                magnitude = math.hypot(self.axes.get(x, 0.0), self.axes.get(y, 0.0))
                self.aiming[side] = magnitude > (STICK_OFF if self.aiming[side] else STICK_ON)
                if self.aiming[side] and magnitude >= STICK_ON and side not in self.returning:
                    dx, dy = self.axes.get(x, 0.0), self.axes.get(y, 0.0)
                    self.targets[side] = math.degrees(math.atan2(-dy + 0.0, dx))
                if not self.aiming[side]:
                    for memory in (self.targets, self.returning, self.stable):
                        memory.pop(side, None)
        commands = []
        for direction in (-1, 1):
            key = (axis, direction)
            if key not in self.pushed:
                continue
            pushed = self.pushed[key]
            now = value * direction > (STICK_OFF if pushed else STICK_ON)
            self.pushed[key] = now
            if now and not pushed:
                commands.append(MENU_STICK[key])
        return commands

    def tick(self) -> None:
        """Call once per game step. A released stick springs back through the middle and can swing
        past it, so its direction on the way back is noise. When a stick falls quickly toward the
        middle, the ship goes back to the direction it had a step ago and keeps it until the stick
        is pushed out again."""
        for side, (x, y) in STICKS.items():
            magnitude = math.hypot(self.axes.get(x, 0.0), self.axes.get(y, 0.0))
            if side in self.returning:
                self.returning[side] = min(self.returning[side], magnitude)
                if magnitude >= STICK_EDGE or magnitude > self.returning[side] + STICK_REGAIN:
                    del self.returning[side]  # Pushed out again, on purpose.
            elif magnitude < min(self.reach.get(side, 0.0) - STICK_RETREAT, STICK_EDGE):
                self.returning[side] = magnitude
                if side in self.stable:
                    self.targets[side] = self.stable[side]
            self.reach[side] = magnitude
            if self.aiming[side] and magnitude >= STICK_ON and side not in self.returning:
                # Trusted now, even if the reports that said so came before it was.
                dx, dy = self.axes.get(x, 0.0), self.axes.get(y, 0.0)
                self.targets[side] = math.degrees(math.atan2(-dy + 0.0, dx))
            if side in self.targets and side not in self.returning:
                self.stable[side] = self.targets[side]

    @property
    def aim(self) -> float | None:
        """The way the ship should point, in degrees (0 right, counter-clockwise positive), when a
        stick is pushed; None when neither is (or when sticks are set to classic). If both are,
        the one pushed further wins."""
        if not self.stick_aims:
            return None
        best: tuple[float, float] | None = None
        for side, (x, y) in STICKS.items():
            if not self.aiming[side] or side not in self.targets:
                continue
            magnitude = math.hypot(self.axes.get(x, 0.0), self.axes.get(y, 0.0))
            if best is None or magnitude > best[0]:
                best = (magnitude, self.targets[side])
        return None if best is None else best[1]

    @property
    def held(self) -> set[Action]:
        """The held play controls (turning, thrust, shield): from the bindings, and in classic
        stick mode also from the left stick."""
        held = {
            action
            for control, action in HELD.items()
            if any(button in self.buttons for button in self.bindings[control])
        }
        if not self.stick_aims:
            held |= {action for key, action in CLASSIC_STICK.items() if self.pushed[key]}
        return held
