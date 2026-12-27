"""The game driven by touch: finger events in, ship, menus and pause out."""

import asyncio

import pygame
import pytest
from conftest import step

from asteroids.constants import HEIGHT, LEVEL_BANNER_STEPS, SHIELD_FROM_LEVEL, WIDTH
from asteroids.dev import DevOptions, from_args, from_query
from asteroids.game import State
from asteroids.levels import level
from asteroids.touch import Action, layout


def center_of(action):
    return next(b.center for b in layout() if b.action is action)


def finger(game, kind, finger_id, pos):
    """Send a finger event. The game gets positions as fractions of the screen."""
    event = pygame.event.Event(
        kind, finger_id=finger_id, touch_id=1, x=pos[0] / WIDTH, y=pos[1] / HEIGHT
    )
    game.handle_finger(event)


def touch_down(game, finger_id, pos):
    finger(game, pygame.FINGERDOWN, finger_id, pos)


def touch_up(game, finger_id, pos):
    finger(game, pygame.FINGERUP, finger_id, pos)


def tap(game, pos, finger_id=9):
    touch_down(game, finger_id, pos)
    touch_up(game, finger_id, pos)


def start_playing(game, number=1):
    game.set_touch(True)
    game.first_level = number
    tap(game, (WIDTH // 2, HEIGHT // 2 - 80))
    assert game.state is State.PLAYING
    step(game, LEVEL_BANNER_STEPS)
    game.rock_group.clear()


def test_touch_controls_start_hidden_on_a_desktop(game):
    assert game.touch_enabled is False


def test_the_first_touch_shows_the_touch_controls(game):
    touch_down(game, 1, (10, 10))
    assert game.touch_enabled is True


def test_the_touch_option_shows_them_from_the_start(tmp_path):
    from asteroids.game import AsteroidsGame
    from asteroids.scores import FileStorage, Scoreboard

    game = AsteroidsGame(Scoreboard(FileStorage(tmp_path / "s.json")), DevOptions(touch=True))
    assert game.touch_enabled is True
    assert game.dev.enabled is False, "the touch option is not developer mode"


def test_t_turns_the_touch_controls_on_and_off(game):
    game.handle_keydown(pygame.event.Event(pygame.KEYDOWN, key=pygame.K_t))
    assert game.touch_enabled is True
    game.handle_keydown(pygame.event.Event(pygame.KEYDOWN, key=pygame.K_t))
    assert game.touch_enabled is False


def test_switching_the_controls_off_lets_go_of_any_held_button(game):
    start_playing(game)
    touch_down(game, 1, center_of(Action.THRUST))
    game.handle_keydown(pygame.event.Event(pygame.KEYDOWN, key=pygame.K_t))
    assert game.touch_enabled is False
    assert game.pad.held == frozenset()


def test_tapping_the_splash_starts_the_game(game):
    tap(game, (WIDTH // 2, HEIGHT // 2 - 80))
    assert game.state is State.PLAYING


def test_tapping_outside_the_splash_does_not(game):
    tap(game, (20, 300))
    assert game.state is State.TITLE


def test_a_drag_across_the_splash_is_not_a_tap(game):
    touch_down(game, 1, (WIDTH // 2 - 100, HEIGHT // 2 - 80))
    touch_up(game, 1, (WIDTH // 2 + 100, HEIGHT // 2 - 80))
    assert game.state is State.TITLE


def test_tapping_the_arrows_chooses_a_ship(game):
    first = game.ship_name
    tap(game, game.next_ship_rect.center)
    second = game.ship_name
    assert second != first
    tap(game, game.previous_ship_rect.center)
    assert game.ship_name == first
    assert game.state is State.TITLE


def test_holding_left_and_thrust_together_turns_and_thrusts(game):
    start_playing(game)
    angle, position = game.my_ship.angle, list(game.my_ship.pos)
    touch_down(game, 1, center_of(Action.LEFT))
    touch_down(game, 2, center_of(Action.THRUST))
    step(game, 10)
    assert game.my_ship.angle != angle
    assert game.my_ship.thrust is True
    assert game.my_ship.pos != position


def test_right_turns_the_other_way_from_left(game):
    start_playing(game)
    touch_down(game, 1, center_of(Action.LEFT))
    step(game, 5)
    left = game.my_ship.angle_vel
    touch_up(game, 1, center_of(Action.LEFT))
    touch_down(game, 2, center_of(Action.RIGHT))
    step(game, 5)
    assert game.my_ship.angle_vel == -left != 0


def test_lifting_a_finger_stops_that_control(game):
    start_playing(game)
    touch_down(game, 1, center_of(Action.THRUST))
    step(game, 3)
    assert game.my_ship.thrust is True
    touch_up(game, 1, center_of(Action.THRUST))
    step(game, 1)
    assert game.my_ship.thrust is False


def test_the_fire_button_fires_once_per_press(game):
    start_playing(game)
    touch_down(game, 1, center_of(Action.FIRE))
    assert len(game.missile_group) == 1
    step(game, 20)
    assert len(game.missile_group) == 1, "holding does not repeat"
    touch_up(game, 1, center_of(Action.FIRE))
    touch_down(game, 1, center_of(Action.FIRE))
    assert len(game.missile_group) == 2


def test_firing_while_turning_and_thrusting_uses_three_fingers(game):
    start_playing(game)
    for finger_id, action in enumerate((Action.LEFT, Action.THRUST, Action.FIRE), start=1):
        touch_down(game, finger_id, center_of(action))
    step(game, 2)
    assert game.pad.held == {Action.LEFT, Action.THRUST, Action.FIRE}
    assert game.my_ship.thrust and game.my_ship.angle_vel != 0 and game.missile_group


def test_the_shield_button_works_only_from_the_shield_level(game):
    start_playing(game, 1)
    touch_down(game, 1, center_of(Action.SHIELD))
    step(game, 3)
    assert game.shield_up is False
    touch_up(game, 1, center_of(Action.SHIELD))

    game.start_level(SHIELD_FROM_LEVEL)
    step(game, LEVEL_BANNER_STEPS)
    game.rock_group.clear()
    touch_down(game, 1, center_of(Action.SHIELD))
    step(game, 3)
    assert game.shield_up is True
    touch_up(game, 1, center_of(Action.SHIELD))
    step(game, 1)
    assert game.shield_up is False


def test_the_shield_button_appears_when_the_level_is_reached(game):
    start_playing(game, 1)
    assert Action.SHIELD in game.pad.disabled
    game.level = level(SHIELD_FROM_LEVEL)
    game.sync_shield_button()
    assert Action.SHIELD not in game.pad.disabled


def test_the_keyboard_still_works_with_touch_controls_showing(game):
    start_playing(game)
    game.handle_keydown(pygame.event.Event(pygame.KEYDOWN, key=pygame.K_UP))
    step(game, 3)
    assert game.my_ship.thrust is True
    game.handle_keyup(pygame.event.Event(pygame.KEYUP, key=pygame.K_UP))
    step(game, 1)
    assert game.my_ship.thrust is False


def test_the_pause_button_pauses_and_lifting_the_finger_does_not_resume(game):
    start_playing(game)
    touch_down(game, 1, center_of(Action.PAUSE))
    assert game.state is State.PAUSED
    touch_up(game, 1, center_of(Action.PAUSE))
    assert game.state is State.PAUSED


def click_during_one_frame(game, **event_fields):
    """Run the real loop for a frame with a mouse click waiting."""

    async def one_frame():
        pygame.event.clear()
        pygame.event.post(pygame.event.Event(pygame.MOUSEBUTTONUP, button=1, **event_fields))
        task = asyncio.create_task(game.run())
        await asyncio.sleep(0)
        await asyncio.sleep(0)
        task.cancel()

    asyncio.run(one_frame())


@pytest.fixture
def mouse_at_middle(monkeypatch):
    monkeypatch.setattr(pygame.mouse, "get_pos", lambda: (WIDTH // 2, 500))


def test_the_click_that_comes_with_a_finger_is_ignored(game, mouse_at_middle):
    """A touch arrives as a finger and as a click flagged as a touch. Acting on both would
    resume the game the instant the pause button's finger lifts."""
    start_playing(game)
    game.toggle_pause()
    click_during_one_frame(game, touch=True)
    assert game.state is State.PAUSED


def test_a_real_mouse_click_is_not_ignored(game, mouse_at_middle):
    start_playing(game)
    game.toggle_pause()
    click_during_one_frame(game, touch=False)
    assert game.state is State.PLAYING


def test_tapping_the_paused_game_resumes_it(game):
    start_playing(game)
    game.toggle_pause()
    tap(game, (WIDTH // 2, 500))
    assert game.state is State.PLAYING


def test_tapping_quit_on_the_pause_screen_returns_to_the_title(game):
    start_playing(game)
    game.toggle_pause()
    tap(game, game.quit_rect.center)
    assert game.state is State.TITLE
    assert game.scoreboard.entries == [], "quitting does not record the score"


def test_a_paused_mouse_click_still_does_nothing_without_touch(game):
    game.state = State.PLAYING
    game.toggle_pause()
    game.handle_mouseclick((WIDTH // 2, 500))
    assert game.state is State.PAUSED


def test_a_finger_still_down_when_the_window_loses_focus_is_forgotten(game):
    start_playing(game)
    touch_down(game, 1, center_of(Action.THRUST))
    game.handle_focus_lost()
    assert game.pad.held == frozenset()
    game.toggle_pause()
    step(game, 3)
    assert game.my_ship.thrust is False


def test_quitting_forgets_the_fingers(game):
    start_playing(game)
    touch_down(game, 1, center_of(Action.LEFT))
    game.toggle_pause()
    game.quit_to_title()
    assert game.pad.held == frozenset()


def test_tapping_after_a_game_over_returns_to_the_title(game):
    start_playing(game)
    game.end_game()
    game.new_entry = None
    tap(game, (400, 300))
    assert game.state is State.TITLE


def drawn_brightness(game, action):
    """How bright a button looks, sampled in a ring around its symbol."""
    game.draw()
    button = next(b for b in layout() if b.action is action)
    x, y = button.center
    rect = pygame.Rect(0, 0, 16, 10)
    rect.center = (x, y - button.radius * 0.8)
    color = pygame.transform.average_color(game.screen, rect)
    return sum(color[:3])


@pytest.mark.parametrize("action", [Action.LEFT, Action.RIGHT, Action.THRUST, Action.FIRE])
def test_a_held_button_is_drawn_brighter_than_a_resting_one(game, action):
    start_playing(game)
    rest = drawn_brightness(game, action)
    game.pad.fingers[1] = action
    assert drawn_brightness(game, action) > rest + 40


def test_buttons_are_not_drawn_unless_touch_is_on(game):
    start_playing(game)
    game.set_touch(False)
    game.draw()
    without = pygame.image.tobytes(game.screen, "RGB")
    game.set_touch(True)
    game.draw()
    assert pygame.image.tobytes(game.screen, "RGB") != without


def test_every_screen_draws_with_touch_on(game):
    game.set_touch(True)
    game.draw()
    start_playing(game)
    game.start_level(SHIELD_FROM_LEVEL)
    game.draw()
    game.toggle_pause()
    game.draw()
    game.toggle_pause()
    game.end_game()
    game.draw()
    game.new_entry = game.scoreboard.add(5)
    game.draw()


def test_command_line_and_page_address_options():
    assert from_args(["--touch"]) == DevOptions(touch=True)
    assert from_args(["--level", "3", "--touch"]) == DevOptions(True, 3, True)
    assert from_args([]).touch is False
    assert from_query("?touch") == DevOptions(touch=True)
    assert from_query("?level=3&touch") == DevOptions(True, 3, True)
    assert from_query("").touch is False
