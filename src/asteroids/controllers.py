"""Connects pygame's game controller events to `Gamepad`.

Controllers are opened when they are found, at the start or when plugged in later, and forgotten
when unplugged. If this pygame has no controller support (some browser builds), there is simply
nothing to connect and the game plays with the keyboard and touch as before.
"""

from typing import Any

import pygame

from asteroids.gamepad import Axis, Button, Command, Gamepad

try:
    from pygame._sdl2 import controller as sdl_controller
except ImportError:  # No controller support in this build.
    sdl_controller = None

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
        self.buttons = _lookup(BUTTON_NAMES)
        self.axes = _lookup(AXIS_NAMES)
        self.types = {getattr(pygame, name) for name in EVENT_TYPES if hasattr(pygame, name)}
        if sdl_controller is not None:
            try:
                sdl_controller.init()
                for index in range(sdl_controller.get_count()):
                    self._attach(index)
            except Exception as error:  # A pad that cannot be read must not stop the game.
                print(f"Game controllers unavailable: {error}")

    @property
    def connected(self) -> bool:
        return bool(self.open)

    def _attach(self, index: int) -> None:
        if sdl_controller is None or not sdl_controller.is_controller(index):
            return  # A joystick SDL has no standard layout for (a flight stick, say).
        device = sdl_controller.Controller(index)
        self.open[device.as_joystick().get_instance_id()] = device

    def handles(self, event: pygame.event.Event) -> bool:
        return event.type in self.types

    def handle(self, event: pygame.event.Event) -> tuple[list[Command], bool]:
        """Take one controller event. Returns the commands it caused and whether the set of
        connected controllers changed."""
        kind = event.type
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
