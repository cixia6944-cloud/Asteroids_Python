"""An extra life for every EXTRA_LIFE_EVERY points."""

import pygame
from conftest import step

from asteroids.constants import (
    EXTRA_LIFE_CUE_STEPS,
    EXTRA_LIFE_EVERY,
    INITIAL_LIVES,
    LEVEL_BANNER_STEPS,
)
from asteroids.entities.asteroid import Asteroid
from asteroids.entities.sprite import Sprite
from asteroids.game import State
from asteroids.levels import LARGE, level


def playing(game):
    game.handle_mouseclick((400, 300))
    assert game.state is State.PLAYING
    return game


def test_no_life_before_the_first_milestone(game):
    playing(game).award(EXTRA_LIFE_EVERY - 1)
    assert game.lives == INITIAL_LIVES and not game.extra_life_steps


def test_reaching_the_milestone_gives_one_life_and_the_cue(game):
    playing(game).award(EXTRA_LIFE_EVERY)
    assert game.lives == INITIAL_LIVES + 1
    assert game.extra_life_steps == EXTRA_LIFE_CUE_STEPS


def test_each_milestone_pays_once(game):
    playing(game).award(EXTRA_LIFE_EVERY)
    game.award(10)
    game.award(10)
    assert game.lives == INITIAL_LIVES + 1
    game.award(EXTRA_LIFE_EVERY - 20)  # Now at the second milestone exactly.
    assert game.lives == INITIAL_LIVES + 2


def test_one_big_award_that_passes_two_milestones_pays_both(game):
    playing(game).award(EXTRA_LIFE_EVERY - 10)
    game.award(EXTRA_LIFE_EVERY + 20)
    assert game.score == EXTRA_LIFE_EVERY * 2 + 10
    assert game.lives == INITIAL_LIVES + 2


def test_losing_a_life_does_not_move_the_next_milestone(game):
    playing(game).award(EXTRA_LIFE_EVERY)
    game.lives -= 2
    game.award(EXTRA_LIFE_EVERY - 1)
    assert game.next_extra_life == EXTRA_LIFE_EVERY * 2
    game.award(1)
    # Three, plus one for the first milestone, minus two lost, plus one for the second.
    assert game.lives == INITIAL_LIVES + 1 - 2 + 1


def test_a_shot_that_reaches_the_milestone_pays(game):
    playing(game)
    game.level = level(1)
    game.score = EXTRA_LIFE_EVERY - 1
    rock = Asteroid(
        (100, 100),
        [0, 0],
        0,
        LARGE,
        game.assets.asteroid_images[LARGE],
        game.assets.asteroid_infos[LARGE],
    )
    game.rock_group.add(rock)
    info = game.assets.missile_info
    center = rock.pos_center
    missile = Sprite(
        [center[0] - info.get_center()[0], center[1] - info.get_center()[1]],
        [0, 0],
        0,
        0,
        game.assets.missile_image,
        info,
        wraps=False,
    )
    game.missile_group.add(missile)
    step(game)
    assert game.score == EXTRA_LIFE_EVERY - 1 + LARGE.points
    assert game.lives == INITIAL_LIVES + 1


def test_a_level_clear_bonus_that_reaches_the_milestone_pays(game):
    playing(game)
    step(game, LEVEL_BANNER_STEPS)
    game.score = EXTRA_LIFE_EVERY - 1
    game.rock_group.clear()
    step(game)
    assert game.level.number == 2
    assert game.lives == INITIAL_LIVES + 1


def test_a_new_game_starts_again_from_three_lives_and_the_first_milestone(game):
    playing(game).award(EXTRA_LIFE_EVERY * 2)
    game.handle_keydown(pygame.event.Event(pygame.KEYDOWN, key=pygame.K_p))
    game.handle_keydown(pygame.event.Event(pygame.KEYDOWN, key=pygame.K_q))
    assert game.state is State.TITLE
    playing(game)
    assert game.lives == INITIAL_LIVES
    assert game.next_extra_life == EXTRA_LIFE_EVERY
    assert game.extra_life_steps == 0
    game.award(EXTRA_LIFE_EVERY)
    assert game.lives == INITIAL_LIVES + 1


def test_the_cue_counts_down_only_while_playing_and_is_drawn(game):
    playing(game).award(EXTRA_LIFE_EVERY)
    step(game, 10)
    assert game.extra_life_steps == EXTRA_LIFE_CUE_STEPS - 10
    game.handle_keydown(pygame.event.Event(pygame.KEYDOWN, key=pygame.K_p))
    step(game, 30)
    assert game.extra_life_steps == EXTRA_LIFE_CUE_STEPS - 10, "paused: it waits"
    game.handle_keydown(pygame.event.Event(pygame.KEYDOWN, key=pygame.K_p))
    for _ in range(EXTRA_LIFE_CUE_STEPS):
        game.draw()  # Every phase of the blink draws without trouble.
        step(game)
    assert game.extra_life_steps == 0


def test_the_cue_blinks_at_first_then_stays_on(game):
    playing(game).award(EXTRA_LIFE_EVERY)

    def cue_pixels():
        game.draw()
        region = pygame.Rect(250, 55, 300, 30)
        return sum(
            game.screen.get_at((x, y))[:3] == (255, 215, 80)
            for x in range(region.left, region.right)
            for y in range(region.top, region.bottom)
        )

    seen = []
    for _ in range(40):
        seen.append(cue_pixels() > 20)
        step(game)
    assert True in seen and False in seen, "it blinks while new"
    step(game, 20)
    assert cue_pixels() > 20 and (step(game, 5) or cue_pixels() > 20), "then it stays"


def test_a_life_earned_with_one_left_keeps_the_game_going(game):
    playing(game)
    game.lives = 1
    game.award(EXTRA_LIFE_EVERY)
    assert game.lives == 2
    assert game.state is State.PLAYING
