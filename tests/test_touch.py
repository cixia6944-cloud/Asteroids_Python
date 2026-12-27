"""Touch buttons: their layout and which fingers hold which. Needs no window."""

import ast

import pytest
from conftest import ROOT

from asteroids.constants import HEIGHT, TOUCH_PAUSE_REACH, TOUCH_REACH, WIDTH
from asteroids.touch import Action, TouchPad, layout


def center_of(action):
    return next(b.center for b in layout() if b.action is action)


def test_every_button_is_fully_on_the_screen():
    for button in layout():
        x, y = button.center
        assert button.radius <= x <= WIDTH - button.radius, button.action
        assert button.radius <= y <= HEIGHT - button.radius, button.action


def test_buttons_do_not_overlap():
    buttons = layout()
    for index, first in enumerate(buttons):
        for second in buttons[index + 1 :]:
            apart = (
                (first.center[0] - second.center[0]) ** 2
                + (first.center[1] - second.center[1]) ** 2
            ) ** 0.5
            assert apart >= first.radius + second.radius, (first.action, second.action)


def test_there_is_one_button_for_each_action():
    assert sorted(b.action.name for b in layout()) == sorted(a.name for a in Action)


@pytest.mark.parametrize("action", list(Action))
def test_the_center_of_a_button_is_that_button(action):
    assert TouchPad().button_at(center_of(action)) is action


def test_a_thumb_just_off_a_button_still_counts_but_far_off_does_not():
    pad = TouchPad()
    x, y = center_of(Action.FIRE)
    radius = next(b.radius for b in layout() if b.action is Action.FIRE)
    assert pad.button_at((x, y - radius * (TOUCH_REACH - 0.05))) is Action.FIRE
    assert pad.button_at((x, y - radius * (TOUCH_REACH + 0.3))) is None


def test_where_two_reaches_overlap_the_nearer_button_wins():
    pad = TouchPad()
    (left_x, y), (right_x, _) = center_of(Action.LEFT), center_of(Action.RIGHT)
    assert pad.button_at((left_x + 0.4 * (right_x - left_x), y)) is Action.LEFT
    assert pad.button_at((left_x + 0.6 * (right_x - left_x), y)) is Action.RIGHT


def test_pause_is_harder_to_hit_by_accident_than_the_rest():
    assert TOUCH_PAUSE_REACH < TOUCH_REACH


def test_two_fingers_hold_two_buttons_at_once():
    pad = TouchPad()
    assert pad.press(1, center_of(Action.LEFT)) is Action.LEFT
    assert pad.press(2, center_of(Action.THRUST)) is Action.THRUST
    assert pad.held == {Action.LEFT, Action.THRUST}
    pad.release(1)
    assert pad.held == {Action.THRUST}
    pad.release(2)
    assert pad.held == frozenset()


def test_a_finger_landing_on_nothing_holds_nothing():
    pad = TouchPad()
    assert pad.press(1, (WIDTH / 2, HEIGHT / 2)) is None
    assert pad.held == frozenset()


def test_moving_within_a_button_is_not_a_new_press():
    pad = TouchPad()
    x, y = center_of(Action.FIRE)
    assert pad.press(1, (x, y)) is Action.FIRE
    assert pad.move(1, (x + 5, y + 5)) is None
    assert pad.held == {Action.FIRE}


def test_a_thumb_can_roll_from_one_button_to_the_next():
    pad = TouchPad()
    pad.press(1, center_of(Action.LEFT))
    assert pad.move(1, center_of(Action.RIGHT)) is Action.RIGHT
    assert pad.held == {Action.RIGHT}


def test_sliding_off_every_button_lets_go():
    pad = TouchPad()
    pad.press(1, center_of(Action.LEFT))
    assert pad.move(1, (WIDTH / 2, HEIGHT / 2)) is None
    assert pad.held == frozenset()


def test_a_finger_can_slide_onto_a_button_from_empty_screen():
    pad = TouchPad()
    pad.press(1, (WIDTH / 2, HEIGHT / 2))
    assert pad.move(1, center_of(Action.FIRE)) is Action.FIRE


def test_a_disabled_button_cannot_be_pressed_or_held():
    pad = TouchPad()
    pad.disabled = {Action.SHIELD}
    assert pad.press(1, center_of(Action.SHIELD)) is None
    assert pad.held == frozenset()
    pad.disabled = set()
    assert pad.press(1, center_of(Action.SHIELD)) is Action.SHIELD
    pad.disabled = {Action.SHIELD}
    assert pad.held == frozenset(), "a button disabled while held stops counting"


def test_clear_lets_go_of_everything():
    pad = TouchPad()
    pad.press(1, center_of(Action.LEFT))
    pad.press(2, center_of(Action.FIRE))
    pad.clear()
    assert pad.held == frozenset()


def imported_modules(name):
    """Every module the named asteroids module imports, found by reading its source."""
    path = ROOT / "src" / (name.replace(".", "/") + ".py")
    found = set()
    for node in ast.walk(ast.parse(path.read_text())):
        if isinstance(node, ast.Import):
            found.update(alias.name for alias in node.names)
        elif isinstance(node, ast.ImportFrom) and node.module:
            found.add(node.module)
            # "from asteroids import x" may name a module.
            found.update(f"{node.module}.{alias.name}" for alias in node.names)
    return found


def test_the_module_does_not_need_pygame():
    """It is meant to be testable without a window, so nothing it imports may reach pygame.
    Read from the source, because starting a second Python from inside a test that has pygame's
    audio threads running once hung CI."""
    seen, queue = set(), ["asteroids.touch"]
    while queue:
        name = queue.pop()
        if name in seen:
            continue
        seen.add(name)
        for module in imported_modules(name):
            assert module.split(".")[0] != "pygame", f"{name} imports {module}"
            if (
                module.startswith("asteroids.")
                and (ROOT / "src" / (module.replace(".", "/") + ".py")).exists()
            ):
                queue.append(module)
    assert {"asteroids.touch", "asteroids.constants"} <= seen
