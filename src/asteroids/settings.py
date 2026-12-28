"""The player's settings. Plain data with one way to change it, and no pygame.

A setting is a field and a row id in `ROWS`. Saving and loading ignore anything missing or
damaged, so an old save never breaks a new version.
"""

import json
from collections.abc import Callable
from dataclasses import asdict, dataclass
from typing import Protocol

from asteroids.i18n import AUTO, LANGUAGES, language_name

# Bump the version if a field changes meaning, so old saves are not misread.
SETTINGS_KEY = "asteroids.settings.v1"
MAX_VOLUME = 10  # Volumes are whole steps, 0 to this, so every value reads cleanly on a row.

SOUND = "sound"  # The on/off switch; off is the same as muting with M.
MUSIC = "music"
EFFECTS = "effects"
LANGUAGE = "language"
ROWS = (SOUND, MUSIC, EFFECTS, LANGUAGE)
# The text of each row's label, by key (see i18n.py).
LABEL_KEYS = {
    SOUND: "settings.sound",
    MUSIC: "settings.music",
    EFFECTS: "settings.effects",
    LANGUAGE: "settings.language",
}
LANGUAGE_CHOICES = (AUTO, *LANGUAGES)  # Auto first: it follows the browser or system.


class Storage(Protocol):
    def load(self) -> str | None: ...
    def save(self, text: str) -> None: ...


@dataclass
class Settings:
    muted: bool = False
    music: int = MAX_VOLUME
    effects: int = MAX_VOLUME
    language: str = AUTO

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
        if name in (MUSIC, EFFECTS, LANGUAGE):
            return getattr(self, name)
        raise ValueError(f"no such setting: {name}")

    def text(self, name: str, language: str, translate: Callable[[str], str]) -> str:
        """What a row says in `language`: On or Off, the volume step, or a language's name."""
        value = self.value(name)
        if isinstance(value, bool):
            return translate("settings.on" if value else "settings.off")
        if name == LANGUAGE:
            return language_name(str(value), language)
        return str(value)

    def can_decrease(self, name: str) -> bool:
        """Whether the left arrow does anything, so that the screen can dim it."""
        value = self.value(name)
        if isinstance(value, bool):
            return value
        if isinstance(value, str):
            return LANGUAGE_CHOICES.index(value) > 0
        return value > 0

    def can_increase(self, name: str) -> bool:
        value = self.value(name)
        if isinstance(value, bool):
            return not value
        if isinstance(value, str):
            return LANGUAGE_CHOICES.index(value) < len(LANGUAGE_CHOICES) - 1
        return value < MAX_VOLUME

    def adjust(self, name: str, step: int, wrap: bool = False) -> None:
        """Change one setting. Left and right (step -1, +1) stop at the ends; Enter and clicks
        pass wrap=True, so a switch flips and a volume goes round."""
        if name == SOUND:
            # Flipping: sound becomes on exactly when it was muted.
            on = self.muted if wrap else step > 0
            self.muted = not on
        elif name in (MUSIC, EFFECTS):
            volume = getattr(self, name) + step
            if wrap:
                volume %= MAX_VOLUME + 1
            setattr(self, name, min(max(volume, 0), MAX_VOLUME))
        elif name == LANGUAGE:
            index = LANGUAGE_CHOICES.index(self.language) + step
            index = (
                index % len(LANGUAGE_CHOICES)
                if wrap
                else min(max(index, 0), len(LANGUAGE_CHOICES) - 1)
            )
            self.language = LANGUAGE_CHOICES[index]
        else:
            raise ValueError(f"no such setting: {name}")

    def to_json(self) -> str:
        return json.dumps(asdict(self))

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
        for name in (MUSIC, EFFECTS):
            volume = data.get(name)
            # bool is an int in Python, but True is not a volume.
            if isinstance(volume, int) and not isinstance(volume, bool):
                if 0 <= volume <= MAX_VOLUME:
                    setattr(settings, name, volume)
        return settings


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
