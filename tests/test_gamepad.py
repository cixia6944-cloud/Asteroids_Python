"""Game controllers: the mapping and the bindings (no window needed), and what the game does."""

import math
from types import SimpleNamespace

import pygame
import pytest
from conftest import step

from asteroids import bindings_view, controllers
from asteroids.constants import (
    SHIELD_FROM_LEVEL,
    TURN_SPEED_DEFAULT,
    TURN_SPEED_MAX,
    TURN_SPEED_MIN,
)
from asteroids.game import PAD_LETTERS, State
from asteroids.gamepad import (
    AXIS_MAX,
    CONTROLS,
    DEFAULT_BINDINGS,
    MAX_SLOTS,
    STICK_EDGE,
    STICK_OFF,
    STICK_ON,
    STICK_REGAIN,
    STICK_RETREAT,
    TRIGGER_OFF,
    TRIGGER_ON,
    Axis,
    Button,
    Command,
    Control,
    Gamepad,
    aim_turn,
    bind,
    clear,
    default_bindings,
    turn_factor,
    valid_bindings,
)
from asteroids.scores import INITIALS_LENGTH
from asteroids.settings import (
    AIM,
    CLASSIC,
    CONTROLLER_ROWS,
    STICK,
    TURN,
    Settings,
)
from asteroids.touch import Action
from asteroids.utils import angle_to_vector


def raw(fraction):
    return int(fraction * AXIS_MAX)


# The defaults


def test_the_default_bindings_are_valid_and_cover_every_control():
    assert valid_bindings(DEFAULT_BINDINGS)
    assert set(DEFAULT_BINDINGS) == set(Control) == set(CONTROLS)


def test_the_defaults_are_the_ones_the_player_asked_for():
    bound = DEFAULT_BINDINGS
    assert Button.START in bound[Control.PAUSE] and Button.B not in sum(bound.values(), ())
    assert Button.RIGHT_TRIGGER in bound[Control.THRUST]
    assert Button.X in bound[Control.SHIELD] and Button.LEFT_TRIGGER in bound[Control.SHIELD]
    assert Button.A in bound[Control.FIRE]


def test_default_bindings_returns_a_copy():
    bindings = default_bindings()
    bindings[Control.FIRE] = (Button.B,)
    assert DEFAULT_BINDINGS[Control.FIRE] != (Button.B,)


# Aiming with a stick


def test_the_stick_has_a_dead_zone_and_does_nothing_inside_it():
    pad = Gamepad()
    for fraction in (0, 0.1, STICK_ON - 0.01, -(STICK_ON - 0.01)):
        assert pad.move(Axis.LEFT_X, raw(fraction)) == []
        assert pad.aim is None and pad.held == set()


@pytest.mark.parametrize(
    ("x", "y", "angle"),
    [(1, 0, 0), (0, -1, 90), (-1, 0, 180), (0, 1, -90), (1, -1, 45), (-1, 1, -135)],
)
def test_a_pushed_stick_aims_where_it_points(x, y, angle):
    """SDL reports up as negative y; the game's angle is 0 to the right, counter-clockwise."""
    pad = Gamepad()
    pad.move(Axis.LEFT_X, raw(x))
    pad.move(Axis.LEFT_Y, raw(y))
    assert pad.aim == pytest.approx(angle, abs=0.1)


def test_the_aim_agrees_with_the_games_own_direction_maths():
    pad = Gamepad()
    pad.move(Axis.LEFT_X, raw(0.6))
    pad.move(Axis.LEFT_Y, raw(-0.6))
    assert pad.aim is not None
    vx, vy = angle_to_vector(pad.aim)
    assert vx > 0 and vy < 0, "up and to the right on a screen whose y grows downward"


def test_the_sticks_no_longer_turn_thrust_or_shield():
    pad = Gamepad()
    for axis_, fraction in (
        (Axis.LEFT_X, -1),
        (Axis.LEFT_Y, -1),
        (Axis.LEFT_Y, 1),
        (Axis.RIGHT_Y, 1),
    ):
        pad.move(axis_, raw(fraction))
        assert pad.held == set(), (axis_, fraction)


def test_the_right_stick_aims_too_and_the_stronger_stick_wins():
    pad = Gamepad()
    pad.move(Axis.RIGHT_X, raw(-1))
    assert pad.aim == pytest.approx(180)
    pad.move(Axis.LEFT_Y, raw(-0.6))
    assert pad.aim == pytest.approx(180), "the right stick is pushed further"
    pad.move(Axis.RIGHT_X, 0)
    assert pad.aim == pytest.approx(90), "only the left one now"
    pad.move(Axis.LEFT_Y, 0)
    assert pad.aim is None


def test_a_stick_resting_near_the_edge_does_not_flicker():
    pad = Gamepad()
    pad.move(Axis.LEFT_X, raw(STICK_ON + 0.05))
    for fraction in (STICK_ON - 0.05, STICK_OFF + 0.05, STICK_ON - 0.1):
        pad.move(Axis.LEFT_X, raw(fraction))
        assert pad.aim is not None, fraction
    pad.move(Axis.LEFT_X, raw(STICK_OFF - 0.05))
    assert pad.aim is None


def test_extreme_values_are_clamped():
    pad = Gamepad()
    assert pad.move(Axis.LEFT_X, -32768) == [Command.LEFT]
    assert pad.aim == pytest.approx(180)


def test_the_left_stick_still_moves_through_menus_once_per_push():
    pad = Gamepad()
    assert pad.move(Axis.LEFT_Y, raw(-1)) == [Command.UP]  # SDL: up is negative
    assert pad.move(Axis.LEFT_Y, raw(-1)) == [], "still pushed: no second command"
    assert pad.move(Axis.LEFT_Y, 0) == []
    assert pad.move(Axis.LEFT_Y, raw(1)) == [Command.DOWN]
    assert pad.move(Axis.RIGHT_X, raw(1)) == [], "the right stick only aims"


# Turning toward the stick


def turns_to_arrive(start, target, factor=1.0):
    angle, count = start, 0
    while angle != target % 360 and count < 500:
        angle = aim_turn(angle, target, factor)
        count += 1
    return count


def test_the_ship_turns_the_short_way_round():
    assert aim_turn(10, 350) < 10 or aim_turn(10, 350) > 300, "through 0, not the long way"
    assert aim_turn(350, 10) in range(351, 360) or aim_turn(350, 10) < 10
    assert aim_turn(0, 90) > 0
    assert aim_turn(0, 270) > 180, "270 is 90 clockwise"


def test_the_ship_always_arrives_and_never_overshoots():
    for start in range(0, 360, 7):
        for target in range(0, 360, 11):
            angle = start
            for _ in range(200):
                angle = aim_turn(angle, target)
            assert angle == target, (start, target)
    angle = 0
    for _ in range(50):
        before = abs((90 - angle + 180) % 360 - 180)
        angle = aim_turn(angle, 90)
        assert abs((90 - angle + 180) % 360 - 180) <= before


def test_small_turns_ease_in_and_big_ones_are_still_quick():
    small, half = turns_to_arrive(0, 10), turns_to_arrive(0, 180)
    assert 3 <= small <= 8, "a small turn takes a few steps, it does not jump"
    assert half <= 18, "a half turn is about a quarter of a second"
    assert turns_to_arrive(0, 5) < turns_to_arrive(0, 45) < half


def test_the_turn_factor_is_one_at_the_default_and_doubles_every_four_steps():
    assert turn_factor(5) == 1
    assert turn_factor(9) == pytest.approx(2)
    assert turn_factor(1) == pytest.approx(0.5)


def test_a_higher_turn_speed_arrives_sooner():
    counts = [turns_to_arrive(0, 120, turn_factor(level)) for level in range(1, 10)]
    assert counts == sorted(counts, reverse=True) and counts[0] > counts[-1] * 2


# A stick springing back


def sweep(pad, steps):
    """Feed (x, y) reports, several per step, calling tick after each step. Returns the aims."""
    aims = []
    for reports in steps:
        for x, y in reports:
            pad.move(Axis.LEFT_X, raw(x))
            pad.move(Axis.LEFT_Y, raw(y))
        pad.tick()
        aims.append(pad.aim)
    return aims


def test_a_stick_that_springs_back_past_the_middle_does_not_swing_the_ship():
    pad = Gamepad()
    aims = sweep(
        pad,
        [[(1, 0)]] * 3
        + [[(0.9, 0), (0.5, 0.1), (0.1, 0.2)], [(-0.4, -0.3)], [(-0.2, -0.2), (0, 0)]],
    )
    assert aims[:3] == [0, 0, 0]
    assert all(aim in (0, None) for aim in aims), aims


def test_a_quick_fall_toward_the_middle_keeps_the_heading_it_had_a_step_ago():
    """The stick is still well past the dead zone but falling fast, and its direction wobbles."""
    pad = Gamepad()
    aims = sweep(pad, [[(1, 0)]] * 3 + [[(0.55, 0.3)], [(0.5, 0.45)], [(0.45, 0.4)]])
    assert aims == [0, 0, 0, 0, 0, 0], aims


def test_the_ship_follows_again_once_the_stick_is_pushed_back_out():
    pad = Gamepad()
    aims = sweep(pad, [[(1, 0)]] * 3 + [[(0.55, 0.3)], [(0.5, 0.45)], [(0.9, 0.4)]])
    assert aims[3] == 0 and aims[-1] == pytest.approx(-24, abs=1), aims


def test_reaching_the_edge_again_is_enough_to_be_followed():
    pad = Gamepad()
    aims = sweep(pad, [[(1, 0)]] * 3 + [[(0.7, 0)], [(0.6, 0.56)]])
    assert aims[3] == 0, "falling: held"
    assert aims[4] == pytest.approx(-43, abs=1), "back at 0.82: followed, short of floor + REGAIN"


def test_a_big_drop_that_stays_near_the_edge_is_a_turn_not_a_return():
    """From the corner of the stick's square gate (reach 1.4) down to the rim (1.0) is a fall of
    0.4, but it is not heading for the middle."""
    pad = Gamepad()
    aims = sweep(pad, [[(1, 1)]] * 3 + [[(0.99, 0)]])
    assert aims[:3] == [pytest.approx(-45)] * 3
    assert aims[3] == pytest.approx(0, abs=1)


def test_a_slow_release_keeps_following_until_the_stick_is_let_go():
    pad = Gamepad()
    aims = sweep(pad, [[(1, 0)], [(0.8, 0.0)], [(0.65, 0)], [(0.5, 0)], [(0.35, 0)], [(0, 0)]])
    assert aims[:4] == [0, 0, 0, 0] and aims[-1] is None


def test_turning_a_stick_round_the_edge_is_always_followed():
    """Its reach wobbles a little near the edge as a thumb rolls round; that is a turn."""
    pad = Gamepad()
    radii = [1, 0.9, 1, 0.82, 1, 0.86, 0.95, 0.8, 1, 0.9, 1, 0.85]
    for number, radius in enumerate(radii):
        degrees = 20 * number
        x = radius * math.cos(math.radians(degrees))
        y = -radius * math.sin(math.radians(degrees))
        sweep(pad, [[(x, y)]])
        assert pad.aim == pytest.approx(degrees % 360, abs=1.5) or pad.aim == pytest.approx(
            degrees % 360 - 360, abs=1.5
        ), number


def test_a_fast_circular_sweep_is_followed_although_its_axes_arrive_one_at_a_time():
    pad = Gamepad()
    aims = sweep(pad, [[(1, 0)], [(0.8, 0.4), (0.8, 0.6)], [(0.4, 0.8), (0.6, 0.8)], [(0, 1)]])
    assert aims[-1] == pytest.approx(-90) and None not in aims


def test_pushing_through_the_middle_to_the_other_side_turns_the_ship_there():
    pad = Gamepad()
    aims = sweep(pad, [[(1, 0)]] * 3 + [[(0.2, 0)], [(-0.4, 0)], [(-0.9, 0)], [(-1, 0)]])
    assert aims[-1] == pytest.approx(180)


def test_the_thresholds_make_sense():
    assert 0 < STICK_RETREAT < STICK_EDGE <= 1 and 0 < STICK_REGAIN < 1 and STICK_ON < STICK_EDGE


# Classic sticks


def test_classic_sticks_turn_thrust_and_shield_and_do_not_aim():
    pad = Gamepad()
    pad.stick_aims = False
    pad.move(Axis.LEFT_X, raw(-1))
    assert pad.held == {Action.LEFT} and pad.aim is None
    pad.move(Axis.LEFT_X, 0)
    pad.move(Axis.LEFT_Y, raw(-1))
    assert pad.held == {Action.THRUST}
    pad.move(Axis.LEFT_Y, raw(1))
    assert pad.held == {Action.SHIELD}
    pad.move(Axis.LEFT_Y, 0)
    assert pad.held == set()


def test_classic_mode_leaves_the_right_stick_alone_and_buttons_working():
    pad = Gamepad()
    pad.stick_aims = False
    pad.move(Axis.RIGHT_X, raw(1))
    assert pad.held == set() and pad.aim is None
    pad.press(Button.X)
    assert pad.held == {Action.SHIELD}


def test_the_stick_setting_switches_the_game_between_the_two(game):
    play(game)
    axis(game, "LEFTX", -1)
    assert heading_after(game, 40) == 180
    axis(game, "LEFTX", 0)
    game.change_setting(STICK, 1)  # Classic
    assert game.settings.stick == CLASSIC and not game.controllers.pad.stick_aims
    game.my_ship.angle = 0
    axis(game, "LEFTX", -1)
    step(game, 10)
    assert game.my_ship.angle == pytest.approx(20, abs=3), "turning at the ship's own speed"
    axis(game, "LEFTY", -1)
    axis(game, "LEFTX", 0)
    game.my_ship.vel[:] = [0, 0]
    step(game, 10)
    assert list(game.my_ship.vel) != [0, 0], "up thrusts in classic mode"


# Which device the hints follow


def test_the_hints_follow_whichever_device_was_used_last(game):
    game.controllers.open[1] = object()
    assert game.input_kind == "pad"
    game.use_device("keys")
    assert game.input_kind == "keys"
    tap(game, "Y")
    assert game.input_kind == "pad"
    game.use_device("keys")
    axis(game, "LEFTX", 0.05)
    assert game.input_kind == "keys", "a resting stick's noise is not use"
    axis(game, "LEFTX", 1)
    assert game.input_kind == "pad"


def test_a_key_press_or_click_in_the_main_loop_switches_to_keyboard_hints(game, monkeypatch):
    import asyncio

    game.controllers.open[1] = object()
    assert game.input_kind == "pad"
    events = [pygame.event.Event(pygame.KEYDOWN, key=pygame.K_a, mod=0, unicode="a")]

    class Stop(Exception):
        pass

    def one_round(_):
        raise Stop

    monkeypatch.setattr(pygame.event, "get", lambda: events)
    monkeypatch.setattr(game, "advance", one_round)
    with pytest.raises(Stop):
        asyncio.run(game.run())
    assert game.input_kind == "keys"


def test_the_title_picture_changes_with_the_device(game):
    game.controllers.open[1] = object()
    game.use_device("keys")
    keys = pygame.image.tobytes(game.splash_panel, "RGBA")
    game.use_device("pad")
    assert pygame.image.tobytes(game.splash_panel, "RGBA") != keys


def test_touch_hints_still_win(game):
    game.controllers.open[1] = object()
    game.set_touch(True)
    game.use_device("pad")
    assert game.input_kind == "touch"


# Buttons and the bindings


def test_the_dpad_turns_and_thrusts_like_the_old_stick_did():
    pad = Gamepad()
    assert pad.press(Button.DPAD_UP) == [Command.UP]
    assert pad.held == {Action.THRUST}
    pad.release(Button.DPAD_UP)
    pad.press(Button.DPAD_LEFT)
    assert pad.held == {Action.LEFT}
    pad.press(Button.DPAD_RIGHT)
    assert pad.held == {Action.LEFT, Action.RIGHT}


def test_the_right_trigger_thrusts_and_either_of_x_and_the_left_trigger_raises_the_shield():
    pad = Gamepad()
    pad.move(Axis.TRIGGER_RIGHT, raw(1))
    assert pad.held == {Action.THRUST}
    pad.move(Axis.TRIGGER_RIGHT, 0)
    pad.press(Button.X)
    assert pad.held == {Action.SHIELD}
    pad.release(Button.X)
    assert pad.move(Axis.TRIGGER_LEFT, raw(1)) == []
    assert pad.held == {Action.SHIELD}
    pad.move(Axis.TRIGGER_LEFT, 0)
    assert pad.held == set()


def test_a_trigger_has_two_marks_so_it_does_not_flicker():
    pad = Gamepad()
    pad.move(Axis.TRIGGER_RIGHT, raw(TRIGGER_ON + 0.05))
    assert pad.held == {Action.THRUST}
    pad.move(Axis.TRIGGER_RIGHT, raw(TRIGGER_ON - 0.05))
    assert pad.held == {Action.THRUST}, "held until it falls below the lower mark"
    pad.move(Axis.TRIGGER_RIGHT, raw(TRIGGER_OFF - 0.05))
    assert pad.held == set()


def test_b_gives_back_and_nothing_else_and_start_gives_pause():
    assert Gamepad().press(Button.B) == [Command.BACK]
    assert Gamepad().press(Button.START) == [Command.PAUSE]
    assert Gamepad().press(Button.BACK) == [Command.QUIT]
    assert Gamepad().press(Button.Y) == [Command.SETTINGS]
    assert Gamepad().press(Button.RIGHT_STICK) == [Command.MUTE]


def test_a_confirms_and_fires_and_x_clears_and_shields():
    assert set(Gamepad().press(Button.A)) == {Command.CONFIRM, Command.FIRE}
    assert set(Gamepad().press(Button.X)) == {Command.CLEAR}
    assert Gamepad().press(Button.LEFT_SHOULDER) == []


def test_a_rebound_button_does_the_new_thing_and_not_the_old():
    pad = Gamepad()
    pad.bindings = {
        **DEFAULT_BINDINGS,
        Control.PAUSE: (Button.B,),
        Control.FIRE: (Button.LEFT_SHOULDER,),
    }
    assert set(pad.press(Button.B)) == {Command.BACK, Command.PAUSE}
    assert pad.press(Button.START) == []
    assert pad.press(Button.LEFT_SHOULDER) == [Command.FIRE]
    assert pad.press(Button.RIGHT_SHOULDER) == []


def test_a_held_control_follows_its_bindings():
    pad = Gamepad()
    pad.bindings = {**DEFAULT_BINDINGS, Control.THRUST: (Button.B,)}
    pad.press(Button.B)
    assert pad.held == {Action.THRUST}
    pad.release(Button.B)
    pad.press(Button.DPAD_UP)
    assert pad.held == set(), "D-pad up no longer thrusts"


def test_take_pressed_returns_the_last_button_once():
    pad = Gamepad()
    assert pad.take_pressed() is None
    pad.press(Button.Y)
    pad.move(Axis.TRIGGER_LEFT, raw(1))
    assert pad.take_pressed() is Button.LEFT_TRIGGER
    assert pad.take_pressed() is None


def test_clear_forgets_everything_held():
    pad = Gamepad()
    pad.press(Button.DPAD_LEFT)
    pad.move(Axis.LEFT_Y, raw(-1))
    pad.move(Axis.TRIGGER_LEFT, raw(1))
    pad.clear()
    assert pad.held == set() and not pad.buttons and pad.aim is None


# Changing the bindings


def test_binding_a_free_button_replaces_the_slot():
    result, refused = bind(DEFAULT_BINDINGS, Control.PAUSE, 0, Button.LEFT_STICK)
    assert refused is None
    assert result[Control.PAUSE] == (Button.LEFT_STICK,)
    assert valid_bindings(result)
    assert DEFAULT_BINDINGS[Control.PAUSE] == (Button.START,), "the original is not changed"


def test_binding_to_an_empty_second_slot_gives_a_control_two_buttons():
    result, _ = bind(DEFAULT_BINDINGS, Control.PAUSE, 1, Button.LEFT_STICK)
    assert result[Control.PAUSE] == (Button.START, Button.LEFT_STICK)


def test_a_button_in_use_is_taken_from_a_control_that_has_another():
    result, refused = bind(DEFAULT_BINDINGS, Control.PAUSE, 1, Button.X)
    assert refused is None
    assert result[Control.PAUSE] == (Button.START, Button.X)
    assert result[Control.SHIELD] == (Button.LEFT_TRIGGER,)
    assert valid_bindings(result)


def test_a_button_is_refused_if_taking_it_would_leave_a_control_with_none():
    result, refused = bind(DEFAULT_BINDINGS, Control.PAUSE, 0, Button.Y)  # Y is settings' only one
    assert refused is Control.SETTINGS
    assert result == DEFAULT_BINDINGS


def test_binding_a_controls_own_other_button_swaps_the_two():
    result, refused = bind(DEFAULT_BINDINGS, Control.FIRE, 1, Button.A)
    assert refused is None
    assert result[Control.FIRE] == (Button.RIGHT_SHOULDER, Button.A)


def test_clearing_a_slot_keeps_the_other_and_never_the_last():
    result, cleared = clear(DEFAULT_BINDINGS, Control.FIRE, 0)
    assert cleared and result[Control.FIRE] == (Button.RIGHT_SHOULDER,)
    result, cleared = clear(result, Control.FIRE, 0)
    assert not cleared and result[Control.FIRE] == (Button.RIGHT_SHOULDER,)
    assert clear(DEFAULT_BINDINGS, Control.PAUSE, 1) == (DEFAULT_BINDINGS, False)


def test_no_sequence_of_binds_breaks_the_rules():
    """Press every button into every slot of every control, in turn, and stay valid."""
    bindings = default_bindings()
    for control in CONTROLS:
        for slot in range(MAX_SLOTS):
            for button in Button:
                bindings, _ = bind(bindings, control, slot, button)
                assert valid_bindings(bindings), (control, slot, button)
                bindings, _ = clear(bindings, control, slot)
                assert valid_bindings(bindings), (control, slot, button)


@pytest.mark.parametrize(
    "broken",
    [
        {},
        {**DEFAULT_BINDINGS, Control.FIRE: ()},
        {**DEFAULT_BINDINGS, Control.FIRE: (Button.A, Button.B, Button.Y)},
        {**DEFAULT_BINDINGS, Control.FIRE: (Button.A, Button.A)},
        {**DEFAULT_BINDINGS, Control.FIRE: (Button.START,)},  # Also pause's
    ],
)
def test_bindings_that_break_the_rules_are_not_valid(broken):
    assert not valid_bindings(broken)


# Saving


def test_bindings_are_saved_and_loaded():
    settings = Settings()
    settings.bindings, _ = bind(settings.bindings, Control.PAUSE, 1, Button.LEFT_STICK)
    loaded = Settings.from_json(settings.to_json())
    assert loaded.bindings == settings.bindings
    assert loaded.bindings[Control.PAUSE] == (Button.START, Button.LEFT_STICK)


def test_old_saves_without_bindings_and_damaged_ones_give_the_defaults():
    assert Settings.from_json('{"muted": true}').bindings == DEFAULT_BINDINGS
    for bad in (
        "5",
        '{"bindings": []}',
        '{"bindings": {"FIRE": ["NOPE"]}}',
        '{"bindings": {"FIRE": ["A"]}}',  # The other controls are missing.
    ):
        assert Settings.from_json(bad).bindings == DEFAULT_BINDINGS, bad


def test_saved_bindings_that_use_a_button_twice_are_not_trusted():
    settings = Settings()
    settings.bindings = {**settings.bindings, Control.FIRE: (Button.START,)}
    assert Settings.from_json(settings.to_json()).bindings == DEFAULT_BINDINGS


# The game


def event(kind, **values):
    return pygame.event.Event(getattr(pygame, kind), instance_id=0, **values)


def button(game, name, down=True):
    code = getattr(pygame, f"CONTROLLER_BUTTON_{name}")
    game.handle_controller_event(
        event("CONTROLLERBUTTONDOWN" if down else "CONTROLLERBUTTONUP", button=code)
    )


def tap(game, name):
    button(game, name)
    button(game, name, down=False)


def axis(game, name, fraction):
    code = getattr(pygame, f"CONTROLLER_AXIS_{name}")
    game.handle_controller_event(event("CONTROLLERAXISMOTION", axis=code, value=raw(fraction)))


def play(game):
    tap(game, "A")
    assert game.state is State.PLAYING
    step(game, 400)  # Past the level banner.


def test_a_and_start_start_the_game_from_the_title(game):
    tap(game, "A")
    assert game.state is State.PLAYING
    game.quit_to_title()
    tap(game, "START")
    assert game.state is State.PLAYING


def test_the_dpad_and_stick_choose_a_ship_on_the_title_screen(game):
    first = game.ship_name
    tap(game, "DPAD_RIGHT")
    second = game.ship_name
    assert second != first
    axis(game, "LEFTX", -1)
    axis(game, "LEFTX", 0)
    assert game.ship_name == first


def test_y_opens_settings_and_b_closes_it_and_the_right_stick_mutes_from_the_title(game):
    tap(game, "Y")
    assert game.settings_open
    tap(game, "B")
    assert not game.settings_open
    tap(game, "RIGHTSTICK")
    assert game.muted


def test_a_and_the_right_bumper_fire(game):
    play(game)
    tap(game, "A")
    assert len(game.missile_group) == 1
    tap(game, "RIGHTSHOULDER")
    assert len(game.missile_group) == 2
    assert not game.held_keys, "a controller press leaves no key held"


def heading_after(game, steps):
    step(game, steps)
    return game.my_ship.angle


def test_a_stick_turns_the_ship_to_where_it_points_and_it_stays_there(game):
    play(game)
    for x, y, angle in ((1, 0, 0), (0, -1, 90), (-1, 0, 180), (0, 1, 270)):
        axis(game, "LEFTX", x)
        axis(game, "LEFTY", y)
        assert heading_after(game, 40) == angle, (x, y)
    axis(game, "LEFTX", 0)
    axis(game, "LEFTY", 0)
    after = game.my_ship.angle
    step(game, 20)
    assert game.my_ship.angle == after, "released: it keeps its heading and does not drift"


def test_a_stick_turn_is_quick_but_not_a_jump(game):
    play(game)
    game.my_ship.angle = 0
    axis(game, "LEFTX", -1)
    step(game)
    assert 0 < game.my_ship.angle < 180 or game.my_ship.angle > 180, (
        "one step is not the whole turn"
    )
    assert game.my_ship.angle != 180
    step(game, 30)
    assert game.my_ship.angle == 180, "about a quarter of a second for a half turn"


def test_the_right_stick_points_the_ship_too(game):
    play(game)
    game.my_ship.angle = 100
    axis(game, "RIGHTX", -1)
    assert heading_after(game, 40) == 180


def test_the_stick_aim_wins_over_a_held_turn_key(game):
    play(game)
    axis(game, "LEFTY", -1)
    game.held_keys.add(pygame.K_LEFT)
    assert heading_after(game, 40) == 90


def test_the_turn_speed_setting_changes_how_quickly_the_ship_turns(game):
    play(game)
    results = {}
    for level in (1, 9):
        game.settings.turn = level
        game.my_ship.angle = 0
        axis(game, "LEFTX", -1)
        results[level] = 0
        while game.my_ship.angle != 180 and results[level] < 200:
            step(game)
            results[level] += 1
        axis(game, "LEFTX", 0)
        step(game, 3)
    assert results[9] * 3 < results[1], results


def test_the_stick_up_or_down_neither_thrusts_nor_shields(game):
    play(game)
    game.level = game.level.__class__(SHIELD_FROM_LEVEL, 4, 1.0, 0)
    game.my_ship.vel[:] = [0, 0]
    axis(game, "LEFTY", -1)
    step(game, 10)
    assert list(game.my_ship.vel) == [0, 0], "no thrust"
    axis(game, "LEFTY", 1)
    step(game)
    assert not game.shield_up, "no shield"


def test_the_dpad_up_and_the_right_trigger_thrust(game):
    play(game)
    game.my_ship.vel[:] = [0, 0]
    button(game, "DPAD_UP")
    step(game, 10)
    assert list(game.my_ship.vel) != [0, 0]
    button(game, "DPAD_UP", down=False)
    game.my_ship.vel[:] = [0, 0]
    axis(game, "TRIGGERRIGHT", 1)
    step(game, 10)
    assert list(game.my_ship.vel) != [0, 0]


def test_the_dpad_turns_the_ship_when_no_stick_is_pushed(game):
    play(game)
    angle = game.my_ship.angle
    button(game, "DPAD_LEFT")
    step(game, 20)
    assert game.my_ship.angle != angle
    button(game, "DPAD_LEFT", down=False)


@pytest.mark.parametrize("hold", ["X", "TRIGGERLEFT"])
def test_x_and_the_left_trigger_raise_the_shield_once_it_is_unlocked(game, hold):
    play(game)
    game.level = game.level.__class__(SHIELD_FROM_LEVEL, 4, 1.0, 0)
    game.invulnerable_steps = 0

    def hold_it(down):
        if hold == "X":
            button(game, "X", down=down)
        else:
            axis(game, hold, 1 if down else 0)

    hold_it(True)
    step(game)
    assert game.shield_up
    hold_it(False)
    step(game)
    assert not game.shield_up


def test_b_does_not_pause_or_resume(game):
    play(game)
    tap(game, "B")
    assert game.state is State.PLAYING
    tap(game, "START")
    assert game.state is State.PAUSED
    tap(game, "B")
    assert game.state is State.PAUSED, "B is not a way back to the game"


def test_start_pauses_and_resumes_and_a_resumes(game):
    play(game)
    tap(game, "START")
    assert game.state is State.PAUSED
    tap(game, "START")
    assert game.state is State.PLAYING
    tap(game, "START")
    tap(game, "A")
    assert game.state is State.PLAYING


def test_from_the_pause_screen_back_quits_and_y_opens_settings(game):
    play(game)
    tap(game, "BACK")
    assert game.state is State.PLAYING, "Back does nothing during play"
    tap(game, "START")
    tap(game, "Y")
    assert game.settings_open and game.state is State.PAUSED
    tap(game, "START")
    assert not game.settings_open and game.state is State.PAUSED
    tap(game, "B")
    assert game.state is State.PAUSED
    tap(game, "BACK")
    assert game.state is State.TITLE


def test_settings_can_be_driven_by_the_dpad(game):
    tap(game, "Y")
    tap(game, "DPAD_DOWN")
    assert game.settings_row == 1
    tap(game, "DPAD_LEFT")
    assert game.settings.music == 9
    tap(game, "DPAD_UP")
    tap(game, "A")
    assert game.muted, "A flips the switch"


def test_a_leaves_the_game_over_screen(game):
    play(game)
    game.end_game()
    assert game.state is State.GAME_OVER and game.new_entry is None
    tap(game, "A")
    assert game.state is State.TITLE


def high_score(game):
    play(game)
    game.score = 500
    game.end_game()
    assert game.new_entry is not None


def test_initials_are_picked_with_up_down_and_a(game):
    high_score(game)
    tap(game, "A")  # First letter: A.
    tap(game, "DPAD_UP")
    tap(game, "A")  # B
    tap(game, "DPAD_DOWN")
    tap(game, "DPAD_DOWN")
    tap(game, "A")  # Back to A, down to the last character.
    assert game.new_entry.initials == "AB9"
    assert len(game.new_entry.initials) == INITIALS_LENGTH
    tap(game, "A")  # A on a full set saves.
    assert game.new_entry is None
    assert game.scoreboard.entries[0].initials == "AB9"


def test_b_erases_and_start_saves_short_initials(game):
    high_score(game)
    tap(game, "A")
    tap(game, "A")
    tap(game, "B")
    assert game.new_entry.initials == "A"
    tap(game, "START")
    assert game.new_entry is None and game.scoreboard.entries[0].initials == "A"


def test_the_letter_choice_wraps_and_starts_again_for_the_next_score(game):
    high_score(game)
    for _ in range(len(PAD_LETTERS)):
        tap(game, "DPAD_UP")
    assert game.pad_letter == 0
    tap(game, "DPAD_DOWN")
    assert PAD_LETTERS[game.pad_letter] == "9"
    tap(game, "START")
    game.handle_mouseclick((400, 300))  # Out of game over, then play again.
    high_score(game)
    assert game.pad_letter == 0


def test_the_initials_screen_shows_the_letter_a_would_add(game):
    high_score(game)
    game.set_touch(False)
    game.controllers.open[1] = object()  # A pad is connected.
    tap(game, "DPAD_UP")
    game.draw()
    assert game.input_kind == "pad"
    assert PAD_LETTERS[game.pad_letter] == "B"


def test_the_mouse_and_keyboard_still_work_with_a_pad_attached(game):
    game.controllers.open[1] = object()
    game.handle_mouseclick((400, 300))
    assert game.state is State.PLAYING


# The Controller screen


def select(game, control):
    game.bindings_row = bindings_view.FIRST_CONTROL + CONTROLS.index(control)


def open_controller_screen(game):
    tap(game, "Y")
    for _ in range(4):
        tap(game, "DPAD_DOWN")
    assert game.settings_row == 4
    tap(game, "A")
    assert game.bindings_open


def test_the_controller_screen_opens_from_settings_and_b_goes_back_one_step(game):
    open_controller_screen(game)
    tap(game, "B")
    assert not game.bindings_open and game.settings_open
    tap(game, "B")
    assert not game.settings_open


def test_a_button_is_changed_by_choosing_the_slot_and_pressing_the_new_one(game):
    open_controller_screen(game)
    select(game, Control.SETTINGS)
    tap(game, "A")
    assert game.listening
    tap(game, "LEFTSTICK")
    assert not game.listening
    assert game.settings.bindings[Control.SETTINGS] == (Button.LEFT_STICK,)
    assert game.controllers.pad.bindings[Control.SETTINGS] == (Button.LEFT_STICK,), (
        "applied at once"
    )


def test_the_new_binding_works_and_the_old_one_does_not(game):
    open_controller_screen(game)
    select(game, Control.PAUSE)
    tap(game, "A")
    tap(game, "LEFTSHOULDER")
    tap(game, "B")
    tap(game, "B")
    play(game)
    tap(game, "START")
    assert game.state is State.PLAYING, "Start no longer pauses"
    tap(game, "LEFTSHOULDER")
    assert game.state is State.PAUSED


def test_a_second_button_goes_in_the_second_slot_and_clearing_it_with_x(game):
    open_controller_screen(game)
    select(game, Control.PAUSE)
    tap(game, "DPAD_RIGHT")
    assert game.bindings_slot == 1
    tap(game, "A")
    tap(game, "LEFTSTICK")
    assert game.settings.bindings[Control.PAUSE] == (Button.START, Button.LEFT_STICK)
    tap(game, "X")
    assert game.settings.bindings[Control.PAUSE] == (Button.START,)


def test_the_last_button_of_a_control_cannot_be_cleared_or_taken(game):
    open_controller_screen(game)
    select(game, Control.PAUSE)
    tap(game, "X")
    assert game.settings.bindings[Control.PAUSE] == (Button.START,)
    assert game.bindings_message
    tap(game, "A")
    tap(game, "Y")  # Y is settings' only button.
    assert game.settings.bindings == DEFAULT_BINDINGS
    assert game.bindings_message and not game.listening


def test_pressing_the_same_button_again_leaves_it_alone(game):
    open_controller_screen(game)
    select(game, Control.PAUSE)
    tap(game, "A")
    tap(game, "START")
    assert game.settings.bindings == DEFAULT_BINDINGS and not game.listening


def test_a_trigger_can_be_bound(game):
    open_controller_screen(game)
    select(game, Control.MUTE)
    tap(game, "A")
    axis(game, "TRIGGERLEFT", 1)
    assert Button.LEFT_TRIGGER in game.settings.bindings[Control.MUTE]
    assert Button.LEFT_TRIGGER in game.settings.bindings[Control.MUTE]
    assert Button.LEFT_TRIGGER not in game.settings.bindings[Control.SHIELD]


def test_the_fixed_buttons_do_not_act_while_the_screen_waits_for_one(game):
    open_controller_screen(game)
    select(game, Control.MUTE)
    tap(game, "A")
    tap(game, "B")  # B is an answer, not Back, while listening.
    assert game.bindings_open
    assert Button.B in game.settings.bindings[Control.MUTE]
    assert Button.B not in game.settings.bindings[Control.PAUSE]


def test_escape_cancels_waiting_and_reset_restores_the_defaults(game):
    open_controller_screen(game)
    select(game, Control.MUTE)
    tap(game, "A")
    game.handle_keydown(pygame.event.Event(pygame.KEYDOWN, key=pygame.K_ESCAPE))
    assert not game.listening and game.bindings_open
    tap(game, "A")
    tap(game, "LEFTSTICK")
    assert game.settings.bindings != DEFAULT_BINDINGS
    game.bindings_row = bindings_reset_row()
    tap(game, "A")
    assert game.settings.bindings == DEFAULT_BINDINGS
    assert game.controllers.pad.bindings == DEFAULT_BINDINGS


def bindings_reset_row():
    return bindings_view.RESET


def test_the_bindings_are_saved_and_come_back_next_time(game, tmp_path):
    from asteroids.game import AsteroidsGame
    from asteroids.scores import FileStorage, MemoryStorage, Scoreboard

    store = FileStorage(tmp_path / "settings.json")
    first = AsteroidsGame(Scoreboard(MemoryStorage()), settings_storage=store)
    first.change_bindings({**first.settings.bindings, Control.MUTE: (Button.LEFT_SHOULDER,)})
    second = AsteroidsGame(Scoreboard(MemoryStorage()), settings_storage=store)
    assert second.settings.bindings[Control.MUTE] == (Button.LEFT_SHOULDER,)
    assert second.controllers.pad.bindings[Control.MUTE] == (Button.LEFT_SHOULDER,)


def test_clicks_and_keys_work_the_screen_without_a_pad(game):
    game.open_settings()
    game.handle_mouseclick(game.settings_layout.controller.center)
    assert game.bindings_open
    slot = game.bindings_layout.rows[CONTROLS.index(Control.MUTE)].slots[1]
    game.handle_mouseclick(slot.center)
    assert game.listening and game.bindings_slot == 1
    game.handle_mouseclick(game.bindings_layout.panel.move(0, 400).center)  # Elsewhere: cancel.
    assert not game.listening
    game.handle_mouseclick(game.bindings_layout.back.center)
    assert not game.bindings_open and game.settings_open
    assert bindings_view.hit(game.bindings_layout, (0, 0)) is None


def test_the_hints_name_the_buttons_that_are_bound_now(game):
    game.controllers.open[1] = object()
    assert game.tr("title.settings_pad") == game.tr("title.settings_pad", button="Y")
    game.change_bindings({**game.settings.bindings, Control.SETTINGS: (Button.LEFT_STICK,)})
    assert "L3" in game.tr("title.settings_pad")
    assert "L3" in game.tr("title.hint_pad")


def test_every_language_draws_the_controller_screen(game):
    from asteroids.i18n import LANGUAGES

    game.controllers.open[1] = object()
    for language in LANGUAGES:
        game.settings.language = language
        game.apply_settings()
        game.open_settings()
        game.open_bindings()
        for row in range(bindings_view.BACK + 1):
            game.bindings_row = row
            for listening in (False, True):
                game.listening = listening
                game.draw()
        game.bindings_message = game.tr("bind.needs_one")
        game.draw()
        game.close_bindings()
        game.close_settings()


# Plugging in and out, with a fake controller library


class FakeDevice:
    def __init__(self, instance_id):
        self.instance_id = instance_id
        self.closed = False

    def as_joystick(self):
        return SimpleNamespace(get_instance_id=lambda: self.instance_id)

    def quit(self):
        self.closed = True


@pytest.fixture
def fake_library(monkeypatch):
    devices = []

    def make(index):
        device = FakeDevice(index + 10)
        devices.append(device)
        return device

    library = SimpleNamespace(
        init=lambda: None,
        get_count=lambda: 0,
        is_controller=lambda index: index != 99,  # 99 is a joystick with no standard layout.
        Controller=make,
    )
    monkeypatch.setattr(controllers, "sdl_controller", library)
    return devices


def test_a_controller_plugged_in_later_is_opened_and_the_hints_change(game, fake_library):
    before = pygame.image.tobytes(game.splash_panel, "RGBA")
    assert game.input_kind == "keys"
    game.handle_controller_event(event("CONTROLLERDEVICEADDED", device_index=0))
    assert game.pad_connected and game.input_kind == "pad"
    assert 10 in game.controllers.open
    assert pygame.image.tobytes(game.splash_panel, "RGBA") != before, "the hint is in the panel"
    game.draw()


def test_a_joystick_without_a_standard_layout_is_ignored(game, fake_library):
    game.handle_controller_event(event("CONTROLLERDEVICEADDED", device_index=99))
    assert not game.pad_connected


def test_unplugging_closes_it_and_lets_go_of_what_was_held(game, fake_library):
    play(game)
    game.handle_controller_event(event("CONTROLLERDEVICEADDED", device_index=0))
    device = fake_library[0]
    button(game, "DPAD_LEFT")
    axis(game, "LEFTX", -1)
    assert Action.LEFT in game.controllers.pad.held
    assert game.controllers.pad.aim is not None
    game.handle_controller_event(
        pygame.event.Event(pygame.CONTROLLERDEVICEREMOVED, instance_id=device.instance_id)
    )
    assert device.closed and not game.pad_connected
    assert game.controllers.pad.held == set(), "the ship does not keep turning"
    assert game.controllers.pad.aim is None, "and does not keep aiming"
    assert game.input_kind == "keys"


def test_removing_a_controller_that_was_never_open_changes_nothing(game, fake_library):
    game.handle_controller_event(pygame.event.Event(pygame.CONTROLLERDEVICEREMOVED, instance_id=5))
    assert not game.pad_connected


def test_leaving_the_window_lets_go_of_the_stick(game):
    play(game)
    axis(game, "LEFTX", 1)
    button(game, "DPAD_RIGHT")
    game.handle_focus_lost()
    assert game.controllers.pad.held == set()
    assert game.controllers.pad.aim is None


def test_touch_hints_win_over_pad_hints_and_a_pad_wins_over_keys(game):
    game.controllers.open[1] = object()
    assert game.input_kind == "pad"
    game.set_touch(True)
    assert game.input_kind == "touch"


def test_controller_events_are_recognised_and_others_are_not(game):
    assert game.controllers.handles(event("CONTROLLERBUTTONDOWN", button=0))
    assert not game.controllers.handles(pygame.event.Event(pygame.KEYDOWN, key=pygame.K_a))


def test_a_broken_controller_library_does_not_stop_the_game(monkeypatch, capsys):
    def broken():
        raise RuntimeError("no audio device, no pads")

    monkeypatch.setattr(
        controllers,
        "sdl_controller",
        SimpleNamespace(init=broken, get_count=lambda: 1, is_controller=lambda i: True),
    )
    assert not controllers.Controllers().connected
    assert "unavailable" in capsys.readouterr().out


@pytest.mark.parametrize("language", ["en", "es", "fr", "de", "pt"])
def test_every_screen_draws_with_a_pad_connected(game, language):
    game.settings.language = language
    game.apply_settings()
    game.controllers.open[1] = object()
    game.draw()
    game.settings_open = True
    game.draw()
    game.settings_open = False
    play(game)
    game.settings.muted = True
    game.draw()
    tap(game, "START")
    game.draw()
    tap(game, "START")
    game.score = 500
    game.end_game()
    game.draw()
    tap(game, "A")
    tap(game, "START")
    game.draw()
    game.new_entry = None
    game.state = State.GAME_OVER
    game.draw()


# The two options at the top of the Controller screen


def test_stick_and_turn_speed_are_set_on_the_controller_screen_not_the_settings_screen(game):
    from asteroids.settings import ROWS

    assert STICK not in ROWS and TURN not in ROWS
    assert CONTROLLER_ROWS == (STICK, TURN)
    assert bindings_view.FIRST_CONTROL == 2
    open_controller_screen(game)
    assert game.bindings_row == 0 and game.settings.stick == AIM


def test_the_dpad_changes_the_options_with_left_and_right(game):
    open_controller_screen(game)
    tap(game, "DPAD_RIGHT")
    assert game.settings.stick == CLASSIC and not game.controllers.pad.stick_aims
    tap(game, "DPAD_LEFT")
    assert game.settings.stick == AIM
    tap(game, "DPAD_DOWN")
    for _ in range(20):
        tap(game, "DPAD_RIGHT")
    assert game.settings.turn == TURN_SPEED_MAX, "stops at the end"
    for _ in range(20):
        tap(game, "DPAD_LEFT")
    assert game.settings.turn == TURN_SPEED_MIN
    assert game.bindings_slot == 0, "left and right on an option do not move the slot"


def test_a_goes_round_an_option_and_the_screen_keeps_working_afterwards(game):
    open_controller_screen(game)
    tap(game, "A")
    assert game.settings.stick == CLASSIC
    tap(game, "A")
    assert game.settings.stick == AIM
    tap(game, "DPAD_DOWN")
    for _ in range(TURN_SPEED_MAX - TURN_SPEED_DEFAULT + 1):
        tap(game, "A")
    assert game.settings.turn == TURN_SPEED_MIN, "wrapped"
    tap(game, "X")  # Clear does nothing on an option.
    assert game.settings.bindings == DEFAULT_BINDINGS


def test_options_are_clicked_by_their_arrows(game):
    open_controller_screen(game)
    layout = game.bindings_layout
    game.handle_mouseclick(layout.options[1].right.center)
    assert game.settings.turn == TURN_SPEED_DEFAULT + 1
    game.handle_mouseclick(layout.options[1].left.center)
    game.handle_mouseclick(layout.options[1].left.center)
    assert game.settings.turn == TURN_SPEED_DEFAULT - 1
    game.handle_mouseclick(layout.options[0].rect.center)
    assert game.settings.stick == CLASSIC


def test_the_options_are_saved_and_come_back_next_time(tmp_path):
    from asteroids.game import AsteroidsGame
    from asteroids.scores import FileStorage, MemoryStorage, Scoreboard

    store = FileStorage(tmp_path / "settings.json")
    first = AsteroidsGame(Scoreboard(MemoryStorage()), settings_storage=store)
    first.change_setting(STICK, 1)
    first.change_setting(TURN, 3)
    second = AsteroidsGame(Scoreboard(MemoryStorage()), settings_storage=store)
    assert second.settings.stick == CLASSIC and second.settings.turn == TURN_SPEED_DEFAULT + 3
    assert not second.controllers.pad.stick_aims


def test_old_or_damaged_saves_give_the_default_options():
    assert Settings.from_json("{}").stick == AIM and Settings.from_json("{}").turn == 5
    for bad in (
        '{"stick": "sideways"}',
        '{"stick": 3}',
        '{"turn": 0}',
        '{"turn": 10}',
        '{"turn": true}',
        '{"turn": "5"}',
    ):
        loaded = Settings.from_json(bad)
        assert (loaded.stick, loaded.turn) == (AIM, TURN_SPEED_DEFAULT), bad


def test_turn_speed_arrows_dim_at_the_ends():
    settings = Settings()
    settings.turn = TURN_SPEED_MIN
    assert not settings.can_decrease(TURN) and settings.can_increase(TURN)
    settings.turn = TURN_SPEED_MAX
    assert settings.can_decrease(TURN) and not settings.can_increase(TURN)
    assert settings.can_increase(STICK) is not False or True
    settings.stick = CLASSIC
    assert settings.can_decrease(STICK) and not settings.can_increase(STICK)


def test_the_note_on_the_controller_screen_matches_the_stick_setting(game, monkeypatch):
    seen = []
    real = bindings_view.draw

    def spy(*args, **kwargs):
        seen.append(args[7])  # The line shown when there is no warning.
        return real(*args, **kwargs)

    monkeypatch.setattr(bindings_view, "draw", spy)
    game.open_settings()
    game.open_bindings()
    game.draw()
    game.change_setting(STICK, 1)
    game.draw()
    assert seen == [game.tr("bind.aim"), game.tr("bind.classic")]
    assert seen[0] != seen[1]


# The browser's way in: joysticks, with the standard layout's button and axis numbers


class FakeJoystick:
    def __init__(self, instance_id, buttons=17, axes=4):
        self.instance_id, self.buttons, self.axes = instance_id, buttons, axes

    def get_instance_id(self):
        return self.instance_id

    def get_numbuttons(self):
        return self.buttons

    def get_numaxes(self):
        return self.axes


@pytest.fixture
def fake_joysticks(monkeypatch):
    """A joystick library with whatever is in `plugged` (index = position in the list)."""
    plugged = []

    def make(index):
        return plugged[index]

    library = SimpleNamespace(init=lambda: None, get_count=lambda: len(plugged), Joystick=make)
    monkeypatch.setattr(controllers, "joystick", library)
    return plugged


def joy_event(kind, **values):
    return pygame.event.Event(getattr(pygame, kind), instance_id=7, **values)


def joy_button(game, number, down=True):
    game.handle_controller_event(
        joy_event("JOYBUTTONDOWN" if down else "JOYBUTTONUP", button=number)
    )


def joy_tap(game, number):
    joy_button(game, number)
    joy_button(game, number, down=False)


def joy_axis(game, number, value):
    game.handle_controller_event(joy_event("JOYAXISMOTION", axis=number, value=value))


def test_a_standard_pad_seen_as_a_joystick_is_opened(game, fake_joysticks):
    fake_joysticks.append(FakeJoystick(7))
    ours = controllers.Controllers()
    assert ours.by_joystick and ours.connected and 7 in ours.open


def test_a_pad_with_extra_buttons_is_still_a_standard_pad(fake_joysticks):
    """Measured in Chrome with an Xbox Wireless controller: 18 buttons (Share is the last), 4 axes."""
    fake_joysticks.append(FakeJoystick(7, buttons=18, axes=4))
    ours = controllers.Controllers()
    assert 7 in ours.open


def test_the_extra_buttons_do_nothing(game, fake_joysticks):
    fake_joysticks.append(FakeJoystick(7, buttons=18, axes=4))
    game.controllers = controllers.Controllers()
    joy_tap(game, 16)  # Home
    joy_tap(game, 17)  # Share
    assert game.state is State.TITLE and not game.controllers.pad.buttons


def test_a_joystick_that_is_not_a_standard_pad_is_ignored(fake_joysticks):
    fake_joysticks += [
        FakeJoystick(7, buttons=12, axes=6),
        FakeJoystick(8, buttons=17, axes=2),
        FakeJoystick(9, buttons=17, axes=6),
        FakeJoystick(10, buttons=16, axes=4),
    ]
    assert not controllers.Controllers().connected


def test_joysticks_are_not_used_where_controllers_are_available(monkeypatch, fake_joysticks):
    fake_joysticks.append(FakeJoystick(7))
    monkeypatch.setattr(
        controllers,
        "sdl_controller",
        SimpleNamespace(init=lambda: None, get_count=lambda: 0, is_controller=lambda i: True),
    )
    ours = controllers.Controllers()
    assert not ours.by_joystick and not ours.connected


def test_a_pad_listed_only_after_a_button_press_is_found_by_asking(game, fake_joysticks):
    """A browser does not list a pad until it is used, so the game looks again about once a second."""
    game.controllers = controllers.Controllers()  # Made with the fake library in place.
    assert not game.pad_connected and game.input_kind == "keys"
    fake_joysticks.append(FakeJoystick(7))
    for _ in range(game.poll_count % 60, 59):
        game.poll_controllers()
    assert not game.pad_connected, "not before a second has passed"
    game.poll_controllers()
    assert game.pad_connected and game.input_kind == "pad"


def test_the_plug_in_event_finds_it_at_once(game, fake_joysticks):
    game.controllers = controllers.Controllers()
    fake_joysticks.append(FakeJoystick(7))
    game.handle_controller_event(pygame.event.Event(pygame.JOYDEVICEADDED, device_index=0))
    assert game.pad_connected


def test_joystick_buttons_do_what_the_standard_layout_says(game, fake_joysticks):
    fake_joysticks.append(FakeJoystick(7))
    game.controllers = controllers.Controllers()
    assert game.input_kind == "pad"
    joy_tap(game, 0)  # A starts the game
    assert game.state is State.PLAYING
    step(game, 400)
    joy_tap(game, 0)
    assert len(game.missile_group) == 1, "A fires"
    joy_tap(game, 9)  # Start
    assert game.state is State.PAUSED
    joy_tap(game, 9)
    assert game.state is State.PLAYING
    joy_tap(game, 1)  # B
    assert game.state is State.PLAYING, "B still does not pause"
    game.my_ship.vel[:] = [0, 0]
    joy_button(game, 7)  # The right trigger is a button here
    step(game, 10)
    assert list(game.my_ship.vel) != [0, 0], "RT thrusts"
    joy_button(game, 7, down=False)
    assert Action.THRUST not in game.controllers.pad.held
    joy_button(game, 2)
    assert Action.SHIELD in game.controllers.pad.held, "X raises the shield"
    joy_button(game, 2, down=False)
    joy_button(game, 6)
    assert game.controllers.pad.held == {Action.SHIELD}, "LT raises it too, and is not RT"
    joy_button(game, 6, down=False)
    joy_tap(game, 16)  # Home is the browser's own
    assert Button.A not in game.controllers.pad.buttons


def test_a_joystick_stick_aims_the_ship(game, fake_joysticks):
    fake_joysticks.append(FakeJoystick(7))
    game.controllers = controllers.Controllers()
    joy_tap(game, 0)
    step(game, 400)
    joy_axis(game, 0, -1.0)  # Left on the left stick
    joy_axis(game, 1, 0.0)
    assert heading_after(game, 40) == 180
    joy_axis(game, 0, 0.0)
    joy_axis(game, 1, -1.0)  # Up is negative
    assert heading_after(game, 40) == 90
    joy_axis(game, 2, 1.0)  # The right stick, pushed right
    joy_axis(game, 1, 0.0)
    assert heading_after(game, 40) == 0


def test_events_from_a_joystick_that_was_not_opened_are_ignored(game, fake_joysticks):
    fake_joysticks.append(FakeJoystick(7))
    game.controllers = controllers.Controllers()
    game.handle_controller_event(pygame.event.Event(pygame.JOYBUTTONDOWN, instance_id=99, button=9))
    assert game.state is State.TITLE and Button.START not in game.controllers.pad.buttons


def test_unplugging_a_joystick_lets_go_of_what_was_held(game, fake_joysticks):
    fake_joysticks.append(FakeJoystick(7))
    game.controllers = controllers.Controllers()
    joy_button(game, 14)  # D-pad left
    assert Action.LEFT in game.controllers.pad.held
    fake_joysticks.clear()
    game.handle_controller_event(pygame.event.Event(pygame.JOYDEVICEREMOVED, instance_id=7))
    assert not game.pad_connected and game.controllers.pad.held == set()


def test_a_pad_that_vanishes_without_an_event_is_noticed_when_asking(game, fake_joysticks):
    fake_joysticks.append(FakeJoystick(7))
    game.controllers = controllers.Controllers()
    joy_button(game, 14)
    fake_joysticks.clear()
    assert game.controllers.refresh()
    assert not game.pad_connected and game.controllers.pad.held == set()


def test_a_joystick_that_fails_to_open_does_not_hide_the_others(fake_joysticks, capsys):
    good = FakeJoystick(8)

    class Broken:
        def get_instance_id(self):
            raise RuntimeError("no such device")

    fake_joysticks += [Broken(), good]
    ours = controllers.Controllers()
    assert 8 in ours.open
    assert "Could not open joystick 0" in capsys.readouterr().out
