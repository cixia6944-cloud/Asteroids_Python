"""Run the game headlessly for tests."""

import os
import random
from html.parser import HTMLParser
from pathlib import Path

import pygame
import pytest

ROOT = Path(__file__).resolve().parent.parent
# Where the web version is published: link previews need absolute addresses.
SITE = "https://deuvarney.github.io/Asteroids_Python/"

os.environ["SDL_VIDEODRIVER"] = "dummy"
os.environ["SDL_AUDIODRIVER"] = "dummy"

from asteroids.game import AsteroidsGame
from asteroids.scores import FileStorage, MemoryStorage, Scoreboard


class Head(HTMLParser):
    """The <link> and <meta> tags of a web page."""

    def __init__(self):
        super().__init__()
        self.links = []
        self.meta = {}

    def handle_starttag(self, tag, attrs):
        attrs = dict(attrs)
        if tag == "link":
            self.links.append(attrs)
        elif tag == "meta":
            self.meta[attrs.get("name") or attrs.get("property")] = attrs.get("content")


def read_head(path):
    head = Head()
    head.feed(Path(path).read_text())
    return head


@pytest.fixture(autouse=True)
def no_real_settings(monkeypatch):
    """A game made without a store of its own would read and write the player's real files."""
    monkeypatch.setattr("asteroids.game.default_storage", lambda key=None: MemoryStorage())


@pytest.fixture(autouse=True)
def no_real_controllers(monkeypatch):
    """Whether a controller is plugged into the machine running the tests must not matter."""
    monkeypatch.setattr("asteroids.controllers.sdl_controller", None)
    monkeypatch.setattr("asteroids.controllers.joystick", None)  # The browser's way in.


@pytest.fixture(autouse=True)
def no_native_music_pause(monkeypatch):
    """Pausing music under SDL's dummy audio driver sometimes blocks for good (issue #69), which
    stalled the suite on CI and here. Nothing asserts on the pause itself, only on the game state
    that comes with it, so the native call is replaced with one that does nothing."""
    monkeypatch.setattr(pygame.mixer.music, "pause", lambda: None)
    monkeypatch.setattr(pygame.mixer.music, "unpause", lambda: None)


@pytest.fixture
def game(tmp_path):
    random.seed(1)
    # Never touch the player's real high scores.
    game = AsteroidsGame(Scoreboard(FileStorage(tmp_path / "scores.json")))
    yield game
    pygame.event.clear()


def step(game, steps=1):
    """Advance the game by a number of fixed steps."""
    for _ in range(steps):
        game.update()
