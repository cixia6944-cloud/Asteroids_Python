"""The player's settings. Plain data with one way to change it, and no pygame.

A setting is a field and a row id in `ROWS`. Saving and loading ignore anything missing or
damaged, so an old save never breaks a new version.
"""

import json
from collections.abc import Callable
from dataclasses import dataclass, field
from typing import Protocol

from asteroids.constants import TURN_SPEED_DEFAULT, TURN_SPEED_MAX, TURN_SPEED_MIN
from asteroids.gamepad import (
    CONTROLS,
    Bindings,
    Button,
    default_bindings,
    valid_bindings,
)
from asteroids.i18n import AUTO, LANGUAGES, language_name

# Bump the version if a field changes meaning, so old saves are not misread.
SETTINGS_KEY = "asteroids.settings.v1"
MAX_VOLUME = 10  # Volumes are whole steps, 0 to this, so every value reads cleanly on a row.

SOUND = "sound"  # The on/off switch; off is the same as muting with M.
MUSIC = "music"
EFFECTS = "effects"
LANGUAGE = "language"
STICK = "stick"  # What a controller's stick does: point the ship, or the classic turn and thrust.
TURN = "turn"  # How fast the ship turns toward a stick.
ROWS = (SOUND, MUSIC, EFFECTS, LANGUAGE)
CONTROLLER_ROWS = (STICK, TURN)  # Set on the Controller screen, with the buttons.
# The text of each row's label, by key (see i18n.py).
LABEL_KEYS = {
    SOUND: "settings.sound",
    MUSIC: "settings.music",
    EFFECTS: "settings.effects",
    LANGUAGE: "settings.language",
    STICK: "settings.stick",
    TURN: "settings.turn",
}
# The whole-number rows and their lowest and highest values.
RANGES = {MUSIC: (0, MAX_VOLUME), EFFECTS: (0, MAX_VOLUME), TURN: (TURN_SPEED_MIN, TURN_SPEED_MAX)}
LANGUAGE_CHOICES = (AUTO, *LANGUAGES)  # Auto first: it follows the browser or system.
AIM, CLASSIC = "aim", "classic"
STICK_CHOICES = (AIM, CLASSIC)
# The rows that go through a list of named choices, and the words for each choice.
CHOICES = {LANGUAGE: LANGUAGE_CHOICES, STICK: STICK_CHOICES}
STICK_KEYS = {AIM: "settings.stick_aim", CLASSIC: "settings.stick_classic"}


class Storage(Protocol):
    def load(self) -> str | None: ...
    def save(self, text: str) -> None: ...


@dataclass
class Settings:
    muted: bool = False
    music: int = MAX_VOLUME
    effects: int = MAX_VOLUME
    language: str = AUTO
    stick: str = AIM
    turn: int = TURN_SPEED_DEFAULT
    bindings: Bindings = field(default_factory=default_bindings)  # Controller buttons.

    @property
    def music_volume(self) -> float:
        return 0.0 if self.muted else self.music / MAX_VOLUME

    @property
    def effects_volume(self) -> float:
        return 0.0 if self.muted else self.effects / MAX_VOLUME

    def value(self, name: str) -> int | bool | str:
        """What a row holds: whether sound is on, a volume step, or a language choice."""
        if name == SOUND:
            return not self.muted
        if name in (*RANGES, *CHOICES):
            return getattr(self, name)
        raise ValueError(f"no such setting: {name}")

    def text(self, name: str, language: str, translate: Callable[[str], str]) -> str:
        """What a row says in `language`: On or Off, the volume step, or a language's name."""
        value = self.value(name)
        if isinstance(value, bool):
            return translate("settings.on" if value else "settings.off")
        if name == LANGUAGE:
            return language_name(str(value), language)
        if name == STICK:
            return translate(STICK_KEYS[str(value)])
        return str(value)

    def can_decrease(self, name: str) -> bool:
        """Whether the left arrow does anything, so that the screen can dim it."""
        value = self.value(name)
        if isinstance(value, bool):
            return value
        if isinstance(value, str):
            return CHOICES[name].index(value) > 0
        return value > RANGES[name][0]

    def can_increase(self, name: str) -> bool:
        value = self.value(name)
        if isinstance(value, bool):
            return not value
        if isinstance(value, str):
            return CHOICES[name].index(value) < len(CHOICES[name]) - 1
        return value < RANGES[name][1]

    def adjust(self, name: str, step: int, wrap: bool = False) -> None:
        """Change one setting. Left and right (step -1, +1) stop at the ends; Enter and clicks
        pass wrap=True, so a switch flips and a volume goes round."""
        if name == SOUND:
            # Flipping: sound becomes on exactly when it was muted.
            on = self.muted if wrap else step > 0
            self.muted = not on
        elif name in RANGES:
            low, high = RANGES[name]
            number = getattr(self, name) + step
            if wrap:
                number = low + (number - low) % (high - low + 1)
            setattr(self, name, min(max(number, low), high))
        elif name in CHOICES:
            choices = CHOICES[name]
            index = choices.index(getattr(self, name)) + step
            index = index % len(choices) if wrap else min(max(index, 0), len(choices) - 1)
            setattr(self, name, choices[index])
        else:
            raise ValueError(f"no such setting: {name}")

    def to_json(self) -> str:
        data: dict[str, object] = {
            "muted": self.muted,
            "music": self.music,
            "effects": self.effects,
            "language": self.language,
            "stick": self.stick,
            "turn": self.turn,
            "bindings": {
                control.name: [button.name for button in buttons]
                for control, buttons in self.bindings.items()
            },
        }
        return json.dumps(data)

    @classmethod
    def from_json(cls, text: str | None) -> "Settings":
        """Settings from saved text. Whatever is missing or invalid keeps its default."""
        settings = cls()
        try:
            data = json.loads(text) if text else {}
        except ValueError:
            return settings
        if not isinstance(data, dict):
            return settings
        if isinstance(data.get("muted"), bool):
            settings.muted = data["muted"]
        if data.get("language") in LANGUAGE_CHOICES:
            settings.language = data["language"]
        if data.get("stick") in STICK_CHOICES:
            settings.stick = data["stick"]
        settings.bindings = _read_bindings(data.get("bindings"))
        for name, (low, high) in RANGES.items():
            number = data.get(name)
            # bool is an int in Python, but True is not a volume.
            if isinstance(number, int) and not isinstance(number, bool) and low <= number <= high:
                setattr(settings, name, number)
        return settings


def _read_bindings(saved: object) -> Bindings:
    """Saved controller bindings, or the defaults if anything about them is wrong (a button
    that does not exist, a control with none, a button used twice)."""
    if not isinstance(saved, dict):
        return default_bindings()
    try:
        bindings = {
            control: tuple(Button[name] for name in saved[control.name]) for control in CONTROLS
        }
    except (KeyError, TypeError):
        return default_bindings()
    return bindings if valid_bindings(bindings) else default_bindings()


def load_settings(storage: Storage) -> Settings:
    try:
        return Settings.from_json(storage.load())
    except Exception as error:  # Unreadable storage: play with the defaults.
        print(f"Could not load settings: {error}")
        return Settings()


def save_settings(storage: Storage, settings: Settings) -> None:
    try:
        storage.save(settings.to_json())
    except Exception as error:  # Full disk, private browsing and so on.
        print(f"Could not save settings: {error}")
