"""Connects pygame's game controller events to `Gamepad`.

Controllers are opened when they are found, at the start or when plugged in later, and forgotten
when unplugged.

Two ways in. Where pygame has `pygame._sdl2.controller` (the desktop), SDL describes any pad as the
standard layout. The browser build does not have it (measured on pygbag 0.9.3: pygame-ce 2.5.7,
SDL 2.28), but it does have `pygame.joystick`, fed by the browser's Gamepad API, and a browser
"standard" pad arrives there as 17 or more buttons and 4 axes, the first ones in a fixed order
(JOY_BUTTONS, JOY_AXES). A
joystick with any other shape is ignored, as is everything if there is no joystick support at all:
the game then plays with the keyboard and touch as before.
"""

from typing import Any

import pygame

from asteroids.gamepad import AXIS_MAX, Axis, Button, Command, Gamepad

try:
    from pygame._sdl2 import controller as sdl_controller
except ImportError:  # No controller support in this build.
    sdl_controller = None
joystick = pygame.joystick  # Replaced in tests, like sdl_controller.

# The browser's standard gamepad: https://w3c.github.io/gamepad/#remapping
JOY_BUTTONS = {
    0: Button.A,
    1: Button.B,
    2: Button.X,
    3: Button.Y,
    4: Button.LEFT_SHOULDER,
    5: Button.RIGHT_SHOULDER,
    6: Button.LEFT_TRIGGER,  # Triggers are buttons here, with no axis.
    7: Button.RIGHT_TRIGGER,
    8: Button.BACK,
    9: Button.START,
    10: Button.LEFT_STICK,
    11: Button.RIGHT_STICK,
    12: Button.DPAD_UP,
    13: Button.DPAD_DOWN,
    14: Button.DPAD_LEFT,
    15: Button.DPAD_RIGHT,
}  # 16 is the Home button, which the browser keeps for itself.
JOY_AXES = {0: Axis.LEFT_X, 1: Axis.LEFT_Y, 2: Axis.RIGHT_X, 3: Axis.RIGHT_Y}
# A standard pad has 17 buttons and 4 axes. Some have more buttons after those (the Xbox Wireless
# controller reports 18 in Chrome: the Share button), and the first 17 are still the standard ones.
JOY_MIN_BUTTONS = 17
JOY_AXIS_COUNT = 4


def is_standard_shape(buttons: int, axes: int) -> bool:
    return buttons >= JOY_MIN_BUTTONS and axes == JOY_AXIS_COUNT


JOY_EVENT_TYPES = (
    "JOYDEVICEADDED",
    "JOYDEVICEREMOVED",
    "JOYBUTTONDOWN",
    "JOYBUTTONUP",
    "JOYAXISMOTION",
)

# pygame's constants by name, looked up when used: a build without some of them still imports.
BUTTON_NAMES = {
    Button.A: "CONTROLLER_BUTTON_A",
    Button.B: "CONTROLLER_BUTTON_B",
    Button.X: "CONTROLLER_BUTTON_X",
    Button.Y: "CONTROLLER_BUTTON_Y",
    Button.BACK: "CONTROLLER_BUTTON_BACK",
    Button.START: "CONTROLLER_BUTTON_START",
    Button.LEFT_SHOULDER: "CONTROLLER_BUTTON_LEFTSHOULDER",
    Button.LEFT_STICK: "CONTROLLER_BUTTON_LEFTSTICK",
    Button.RIGHT_STICK: "CONTROLLER_BUTTON_RIGHTSTICK",
    Button.RIGHT_SHOULDER: "CONTROLLER_BUTTON_RIGHTSHOULDER",
    Button.DPAD_UP: "CONTROLLER_BUTTON_DPAD_UP",
    Button.DPAD_DOWN: "CONTROLLER_BUTTON_DPAD_DOWN",
    Button.DPAD_LEFT: "CONTROLLER_BUTTON_DPAD_LEFT",
    Button.DPAD_RIGHT: "CONTROLLER_BUTTON_DPAD_RIGHT",
}
AXIS_NAMES = {
    Axis.LEFT_X: "CONTROLLER_AXIS_LEFTX",
    Axis.LEFT_Y: "CONTROLLER_AXIS_LEFTY",
    Axis.RIGHT_X: "CONTROLLER_AXIS_RIGHTX",
    Axis.RIGHT_Y: "CONTROLLER_AXIS_RIGHTY",
    Axis.TRIGGER_LEFT: "CONTROLLER_AXIS_TRIGGERLEFT",
    Axis.TRIGGER_RIGHT: "CONTROLLER_AXIS_TRIGGERRIGHT",
}
EVENT_TYPES = (
    "CONTROLLERDEVICEADDED",
    "CONTROLLERDEVICEREMOVED",
    "CONTROLLERBUTTONDOWN",
    "CONTROLLERBUTTONUP",
    "CONTROLLERAXISMOTION",
)


def _lookup[K](names: dict[K, str]) -> dict[int, K]:
    return {getattr(pygame, name): key for key, name in names.items() if hasattr(pygame, name)}


class Controllers:
    def __init__(self) -> None:
        self.pad = Gamepad()
        self.open: dict[int, Any] = {}  # Opened controllers, by instance id.
        self.last_event = ""  # For `describe`: the latest controller event, however it ended up.
        self.events_seen = 0
        self.buttons = _lookup(BUTTON_NAMES)
        self.axes = _lookup(AXIS_NAMES)
        # Joysticks stand in only where there is no controller support.
        self.by_joystick = sdl_controller is None and joystick is not None
        names = JOY_EVENT_TYPES if self.by_joystick else EVENT_TYPES
        self.types = {getattr(pygame, name) for name in names if hasattr(pygame, name)}
        try:
            if sdl_controller is not None:
                sdl_controller.init()
                for index in range(sdl_controller.get_count()):
                    self._attach(index)
            elif joystick is not None:
                joystick.init()
                self.refresh()
        except Exception as error:  # A pad that cannot be read must not stop the game.
            print(f"Game controllers unavailable: {error}")

    @property
    def connected(self) -> bool:
        return bool(self.open)

    def _attach(self, index: int) -> None:
        if self.by_joystick:
            device = joystick.Joystick(index)
            if not is_standard_shape(device.get_numbuttons(), device.get_numaxes()):
                return  # Not a standard pad: its buttons would mean something else.
            self.open[device.get_instance_id()] = device
            return
        if sdl_controller is None or not sdl_controller.is_controller(index):
            return  # A joystick SDL has no standard layout for (a flight stick, say).
        device = sdl_controller.Controller(index)
        self.open[device.as_joystick().get_instance_id()] = device

    def describe(self) -> list[str]:
        """What this found, in a few short lines, for the ?padinfo readout."""
        how = "joysticks" if self.by_joystick else "controllers"
        lines = [f"pads via {how}; open: {len(self.open)}; events seen: {self.events_seen}"]
        if self.by_joystick and joystick is not None:
            try:
                listed = joystick.get_count()
                lines.append(f"listed by the browser: {listed}")
                for index in range(listed):
                    device = joystick.Joystick(index)
                    shape = (device.get_numbuttons(), device.get_numaxes())
                    verdict = "used" if is_standard_shape(*shape) else "ignored (need b17+ a4)"
                    lines.append(
                        f"{index}: {device.get_name()[:40]} b{shape[0]} a{shape[1]} {verdict}"
                    )
            except Exception as error:
                lines.append(f"could not list joysticks: {error}")
        lines.append(f"last: {self.last_event}"[:110])
        return lines

    def refresh(self) -> bool:
        """Look for joysticks that are there but not open yet, and for open ones that went away.
        A browser lists a pad only after its first button press, and asking now and then does not
        depend on pygame's plug-in event arriving. Returns whether the set changed. Does nothing
        with controllers, which announce themselves."""
        if not self.by_joystick or joystick is None:
            return False
        before = set(self.open)
        listed = set()
        for index in range(joystick.get_count()):
            try:
                device = joystick.Joystick(index)
                listed.add(device.get_instance_id())
                if device.get_instance_id() not in self.open:
                    self._attach(index)
            except Exception as error:  # One bad device must not hide the others.
                print(f"Could not open joystick {index}: {error}")
        for gone in set(self.open) - listed:
            self.open.pop(gone)
            self.pad.clear()
        return set(self.open) != before

    def handles(self, event: pygame.event.Event) -> bool:
        return event.type in self.types

    def handle(self, event: pygame.event.Event) -> tuple[list[Command], bool]:
        """Take one controller event. Returns the commands it caused and whether the set of
        connected controllers changed."""
        kind = event.type
        self.events_seen += 1
        self.last_event = f"{pygame.event.event_name(kind)} {event.dict}"
        if self.by_joystick:
            return self._handle_joystick(event)
        if kind == getattr(pygame, "CONTROLLERDEVICEADDED", None):
            before = len(self.open)
            try:
                self._attach(event.device_index)
            except Exception as error:
                print(f"Could not open the controller: {error}")
            return [], len(self.open) != before
        if kind == getattr(pygame, "CONTROLLERDEVICEREMOVED", None):
            device = self.open.pop(event.instance_id, None)
            if device is not None:
                try:
                    device.quit()
                except Exception:  # Already gone.
                    pass
            # A button held when the pad vanished would otherwise stay held.
            self.pad.clear()
            return [], device is not None
        if kind == getattr(pygame, "CONTROLLERBUTTONDOWN", None):
            button = self.buttons.get(event.button)
            return (self.pad.press(button) if button is not None else []), False
        if kind == getattr(pygame, "CONTROLLERBUTTONUP", None):
            button = self.buttons.get(event.button)
            if button is not None:
                self.pad.release(button)
            return [], False
        if kind == getattr(pygame, "CONTROLLERAXISMOTION", None):
            axis = self.axes.get(event.axis)
            return (self.pad.move(axis, event.value) if axis is not None else []), False
        return [], False

    def _handle_joystick(self, event: pygame.event.Event) -> tuple[list[Command], bool]:
        kind = event.type
        if kind in (
            getattr(pygame, "JOYDEVICEADDED", None),
            getattr(pygame, "JOYDEVICEREMOVED", None),
        ):
            return [], self.refresh()
        who = getattr(event, "instance_id", getattr(event, "joy", None))
        if who not in self.open:
            return [], False  # A joystick that is not a standard pad.
        if kind == getattr(pygame, "JOYBUTTONDOWN", None):
            button = JOY_BUTTONS.get(event.button)
            return (self.pad.press(button) if button is not None else []), False
        if kind == getattr(pygame, "JOYBUTTONUP", None):
            button = JOY_BUTTONS.get(event.button)
            if button is not None:
                self.pad.release(button)
            return [], False
        if kind == getattr(pygame, "JOYAXISMOTION", None):
            axis = JOY_AXES.get(event.axis)
            # A joystick reports -1.0 to 1.0, a controller -32768 to 32767.
            return (
                self.pad.move(axis, int(event.value * AXIS_MAX)) if axis is not None else []
            ), False
        return [], False
