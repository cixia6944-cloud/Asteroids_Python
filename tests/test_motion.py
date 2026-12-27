"""Less movement when the system asks for it."""

import sys
from types import SimpleNamespace

import pygame
import pytest
from conftest import step

from asteroids.constants import EXTRA_LIFE_CUE_STEPS, EXTRA_LIFE_EVERY, HEIGHT, WIDTH
from asteroids.game import State
from asteroids.motion import prefers_reduced_motion


def in_browser(monkeypatch, window):
    monkeypatch.setattr(sys, "platform", "emscripten")
    monkeypatch.setitem(sys.modules, "platform", SimpleNamespace(window=window))


def media(matches):
    asked = []

    def match_media(query):
        asked.append(query)
        return SimpleNamespace(matches=matches)

    return SimpleNamespace(matchMedia=match_media), asked


def test_the_desktop_cannot_ask_so_motion_stays_on():
    assert prefers_reduced_motion() is False


@pytest.mark.parametrize("matches", [True, False])
def test_a_browser_is_asked_and_its_answer_is_used(monkeypatch, matches):
    window, asked = media(matches)
    in_browser(monkeypatch, window)
    assert prefers_reduced_motion() is matches
    assert asked == ["(prefers-reduced-motion: reduce)"]


def test_a_browser_that_cannot_answer_leaves_motion_on(monkeypatch):
    in_browser(monkeypatch, SimpleNamespace())  # No matchMedia at all.
    assert prefers_reduced_motion() is False

    def broken(query):
        raise RuntimeError("no")

    in_browser(monkeypatch, SimpleNamespace(matchMedia=broken))
    assert prefers_reduced_motion() is False


def prompt_pixels(game):
    game.draw()
    row = HEIGHT // 2 + 100
    return [
        tuple(game.screen.get_at((x, row))) for x in range(WIDTH // 2 - 150, WIDTH // 2 + 150, 3)
    ]


def test_the_title_prompt_breathes_unless_motion_is_reduced(game):
    seen = set()
    for _ in range(12):
        seen.add(tuple(prompt_pixels(game)))
        step(game, 20)
    assert len(seen) > 3, "it normally changes"

    game.reduce_motion = True

    # The nebula scrolls behind it, so compare only the letters' own brightest pixels.
    def brightest():
        return max(sum(p[:3]) for p in prompt_pixels(game))

    values = set()
    for _ in range(12):
        values.add(brightest())
        step(game, 20)
    assert len(values) == 1, f"it held still: {values}"


def test_the_extra_life_cue_does_not_blink_when_motion_is_reduced(game):
    game.handle_mouseclick((WIDTH / 2, HEIGHT / 2))
    assert game.state is State.PLAYING
    game.reduce_motion = True
    game.award(EXTRA_LIFE_EVERY)

    def cue_visible():
        game.draw()
        return any(game.screen.get_at((x, 70))[:3] == (255, 215, 80) for x in range(300, 500))

    shown = []
    for _ in range(EXTRA_LIFE_CUE_STEPS - 2):
        shown.append(cue_visible())
        step(game)
    assert all(shown), "steady from the first frame"


def test_a_game_reads_the_preference_when_it_starts(game, monkeypatch, tmp_path):
    from asteroids.game import AsteroidsGame
    from asteroids.scores import MemoryStorage, Scoreboard

    monkeypatch.setattr("asteroids.game.prefers_reduced_motion", lambda: True)
    assert AsteroidsGame(Scoreboard(MemoryStorage())).reduce_motion is True
    assert pygame.display.get_surface() is not None
