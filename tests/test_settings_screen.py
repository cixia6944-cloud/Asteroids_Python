"""The settings screen: its layout, and how keys, clicks and taps drive it."""

import itertools

import pygame
import pytest

from asteroids import settings_view
from asteroids.constants import HEIGHT, WIDTH
from asteroids.game import State
from asteroids.i18n import LANGUAGES, t
from asteroids.settings import (
    EFFECTS,
    LABEL_KEYS,
    LANGUAGE_CHOICES,
    MAX_VOLUME,
    MUSIC,
    ROWS,
    SOUND,
    Settings,
)

MIN_TOUCH_TARGET = 44  # Pixels in the game's own 800 x 600; a finger needs about this much.


def press(game, code):
    game.handle_keydown(pygame.event.Event(pygame.KEYDOWN, key=code))


def tap(game, pos):
    """A finger down and up in one place, as the browser sends it (fractions of the canvas)."""
    x, y = pos[0] / WIDTH, pos[1] / HEIGHT
    for kind in (pygame.FINGERDOWN, pygame.FINGERUP):
        game.handle_finger(pygame.event.Event(kind, finger_id=1, x=x, y=y))


def open_settings(game):
    press(game, pygame.K_s)
    assert game.settings_open


def row(game, index):
    return game.settings_layout.rows[index]


# Layout


def test_the_panel_and_everything_in_it_is_on_screen_and_inside_the_panel(game):
    layout = game.settings_layout
    assert pygame.Rect(0, 0, WIDTH, HEIGHT).contains(layout.panel)
    for part in layout.rows:
        for rect in (part.rect, part.left, part.right, part.value):
            assert layout.panel.contains(rect)
            assert part.rect.contains(rect)
    assert layout.panel.contains(layout.back)


def test_rows_do_not_overlap(game):
    layout = game.settings_layout
    rects = [part.rect for part in layout.rows] + [layout.back]
    for first, second in itertools.combinations(rects, 2):
        assert not first.colliderect(second)


def test_the_arrows_and_the_value_do_not_overlap_in_a_row(game):
    for part in game.settings_layout.rows:
        assert part.left.right <= part.value.left and part.value.right <= part.right.left


def test_the_arrows_and_the_back_button_are_big_enough_for_a_finger(game):
    layout = game.settings_layout
    for part in layout.rows:
        for arrow in (part.left, part.right):
            assert arrow.width >= MIN_TOUCH_TARGET and arrow.height >= MIN_TOUCH_TARGET
    assert layout.back.height >= MIN_TOUCH_TARGET


def test_every_value_every_row_can_show_fits_between_its_arrows(game):
    """Each value in each language, not just the first: a long one ran into the arrows once."""
    longest = 0
    states = itertools.product(
        (False, True), range(MAX_VOLUME + 1), (0, MAX_VOLUME), LANGUAGE_CHOICES
    )
    for muted, music, effects, choice in states:
        settings = Settings(muted=muted, music=music, effects=effects, language=choice)
        for language in LANGUAGES:
            for name, part in zip(ROWS, game.settings_layout.rows, strict=True):
                words = settings.text(name, language, lambda key, lang=language: t(lang, key))
                width = game.label_font.size(words)[0]
                longest = max(longest, width)
                assert width <= part.value.width - 16, f"{words!r} for {name} in {language}"
    assert longest > 100, "the language names were measured"


def test_every_label_fits_to_the_left_of_the_arrows_in_every_language(game):
    for language in LANGUAGES:
        for name, part in zip(ROWS, game.settings_layout.rows, strict=True):
            words = t(language, LABEL_KEYS[name])
            label_right = part.rect.left + 20 + game.label_font.size(words)[0]
            assert label_right <= part.left.left - 8, f"{words!r} in {language}"


def test_hit_testing_finds_each_part_and_nothing_outside(game):
    layout = game.settings_layout
    for index, part in enumerate(layout.rows):
        assert settings_view.hit(layout, part.left.center) == (index, settings_view.LEFT)
        assert settings_view.hit(layout, part.right.center) == (index, settings_view.RIGHT)
        assert settings_view.hit(layout, (part.rect.left + 10, part.rect.centery)) == (
            index,
            settings_view.MIDDLE,
        )
    assert settings_view.hit(layout, layout.back.center) == (
        settings_view.BACK,
        settings_view.MIDDLE,
    )
    assert settings_view.hit(layout, (2, 2)) is None
    assert settings_view.hit(layout, (layout.panel.centerx, layout.panel.top + 10)) is None


# Opening and closing


def test_s_opens_settings_on_the_title_screen_and_leaves_it_there(game):
    open_settings(game)
    assert game.state is State.TITLE
    press(game, pygame.K_s)
    assert not game.settings_open and game.state is State.TITLE


def test_escape_closes_settings_without_starting_or_quitting(game):
    open_settings(game)
    press(game, pygame.K_ESCAPE)
    assert not game.settings_open and game.state is State.TITLE


def test_s_opens_settings_while_paused_and_the_game_stays_paused(game):
    game.start_game()
    game.toggle_pause()
    open_settings(game)
    score, time = game.score, game.time
    for _ in range(30):
        game.update()
    assert game.state is State.PAUSED and (game.score, game.time) == (score, time)
    press(game, pygame.K_ESCAPE)
    assert not game.settings_open and game.state is State.PAUSED, (
        "Esc closes settings, not the pause"
    )


def test_s_does_nothing_during_play(game):
    game.start_game()
    press(game, pygame.K_s)
    assert not game.settings_open and game.state is State.PLAYING


def test_s_types_an_initial_instead_when_entering_a_high_score(game):
    game.start_game()
    game.score = 500
    game.end_game()
    press(game, pygame.K_s)
    assert game.new_entry.initials == "S" and not game.settings_open


def test_opening_settings_forgets_held_keys_so_nothing_keeps_turning(game):
    game.held_keys.add(pygame.K_LEFT)
    open_settings(game)
    assert not game.held_keys


# Keys inside the screen


def test_up_and_down_move_the_selection_round_through_back(game):
    open_settings(game)
    assert game.settings_row == 0
    press(game, pygame.K_UP)
    assert game.settings_row == settings_view.BACK
    press(game, pygame.K_DOWN)
    assert game.settings_row == 0


def test_left_and_right_change_the_selected_volume_and_stop_at_the_ends(game):
    open_settings(game)
    press(game, pygame.K_DOWN)  # Music
    for _ in range(4):
        press(game, pygame.K_LEFT)
    assert game.settings.music == MAX_VOLUME - 4
    for _ in range(20):
        press(game, pygame.K_RIGHT)
    assert game.settings.music == MAX_VOLUME


def test_left_and_right_set_sound_off_and_on(game):
    open_settings(game)
    press(game, pygame.K_LEFT)
    assert game.muted
    press(game, pygame.K_RIGHT)
    assert not game.muted


def test_enter_flips_the_switch_and_does_not_start_the_game(game):
    open_settings(game)
    press(game, pygame.K_RETURN)
    assert game.muted
    press(game, pygame.K_RETURN)
    assert not game.muted
    assert game.state is State.TITLE


def test_enter_on_back_closes(game):
    open_settings(game)
    press(game, pygame.K_UP)
    press(game, pygame.K_RETURN)
    assert not game.settings_open


def test_m_still_mutes_from_inside_the_screen(game):
    open_settings(game)
    press(game, pygame.K_m)
    assert game.muted


def test_other_keys_do_nothing_in_settings_and_are_not_held(game):
    open_settings(game)
    for code in (pygame.K_SPACE, pygame.K_p, pygame.K_q, pygame.K_t, pygame.K_a):
        press(game, code)
    assert game.settings_open and game.state is State.TITLE and not game.held_keys


def test_the_arrow_keys_do_not_change_the_ship_behind_the_screen(game):
    ship = game.ship_name
    open_settings(game)
    press(game, pygame.K_RIGHT)
    assert game.ship_name == ship


def test_changes_are_applied_and_saved_at_once(game):
    open_settings(game)
    press(game, pygame.K_DOWN)
    press(game, pygame.K_DOWN)  # Effects
    press(game, pygame.K_LEFT)
    assert game.settings.effects == MAX_VOLUME - 1
    from asteroids.settings import load_settings

    assert load_settings(game.settings_storage).effects == MAX_VOLUME - 1


# Clicks


def test_clicking_the_settings_button_opens_it_and_back_closes_it(game):
    game.handle_mouseclick(game.settings_rect.center)
    assert game.settings_open and game.state is State.TITLE
    game.handle_mouseclick(game.settings_layout.back.center)
    assert not game.settings_open


def test_clicking_the_arrows_changes_the_value(game):
    open_settings(game)
    music = row(game, ROWS.index(MUSIC))
    game.handle_mouseclick(music.left.center)
    assert game.settings.music == MAX_VOLUME - 1
    game.handle_mouseclick(music.right.center)
    assert game.settings.music == MAX_VOLUME
    assert game.settings_row == ROWS.index(MUSIC), "clicking a row selects it"


def test_clicking_anywhere_on_the_sound_row_flips_it_but_not_a_volume_row(game):
    open_settings(game)
    game.handle_mouseclick((row(game, ROWS.index(SOUND)).rect.left + 10, row(game, 0).rect.centery))
    assert game.muted
    effects = row(game, ROWS.index(EFFECTS))
    game.handle_mouseclick((effects.rect.left + 10, effects.rect.centery))
    assert game.settings.effects == MAX_VOLUME, "a volume needs its arrows"


def test_clicks_outside_the_panel_change_nothing(game):
    open_settings(game)
    before = Settings(**vars(game.settings))
    game.handle_mouseclick((5, 5))
    game.handle_mouseclick(game.settings_rect.center)  # The title's own button is hidden too.
    assert not game.settings_layout.panel.collidepoint(game.settings_rect.center)
    assert game.settings_open and game.settings == before and game.state is State.TITLE


def test_the_title_screen_does_not_react_to_clicks_while_settings_are_open(game):
    open_settings(game)
    game.handle_mouseclick(game.next_ship_rect.center)
    assert game.state is State.TITLE


def test_a_paused_mouse_click_does_not_open_settings_without_touch(game):
    game.start_game()
    game.toggle_pause()
    game.handle_mouseclick(game.pause_settings_rect.center)
    assert not game.settings_open


# Touch


def test_a_tap_opens_settings_and_a_second_tap_changes_a_value_once(game):
    tap(game, game.settings_rect.center)
    assert game.settings_open
    tap(game, row(game, ROWS.index(MUSIC)).left.center)
    assert game.settings.music == MAX_VOLUME - 1, "one tap, one step"


def test_the_touch_pause_screen_has_a_settings_button_and_stays_paused(game):
    game.set_touch(True)
    game.start_game()
    game.toggle_pause()
    tap(game, game.pause_settings_rect.center)
    assert game.settings_open and game.state is State.PAUSED
    tap(game, game.settings_layout.back.center)
    assert not game.settings_open and game.state is State.PAUSED, "closing did not resume"


def test_the_touch_pause_buttons_do_not_overlap(game):
    assert not game.quit_rect.colliderect(game.pause_settings_rect)


# Drawing


@pytest.mark.parametrize("touch", [False, True])
def test_every_screen_draws_with_settings_open_or_closed(game, touch):
    game.set_touch(touch)
    for muted, row_index in itertools.product((False, True), range(len(ROWS) + 1)):
        game.settings.muted = muted
        game.settings_row = row_index
        game.settings_open = True
        game.draw()
    game.settings_open = False
    game.draw()
    game.start_game()
    game.toggle_pause()
    game.draw()
    game.settings_open = True
    game.draw()


def test_the_selected_row_is_drawn_differently_from_the_others(game):
    open_settings(game)
    game.draw()
    spot = (row(game, 0).rect.left + 4, row(game, 0).rect.centery)
    first = game.screen.get_at(spot)
    game.settings_row = 1
    game.draw()
    assert game.screen.get_at(spot) != first
