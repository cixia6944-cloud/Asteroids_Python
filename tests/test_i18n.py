"""Translations: every language complete, every string fitting where it is drawn."""

import re
import string
import sys
from pathlib import Path
from types import SimpleNamespace

import pygame
import pytest
from conftest import ROOT, step

from asteroids.constants import SPLASH_SIZE, WIDTH
from asteroids.game import State
from asteroids.i18n import (
    AUTO,
    DEFAULT,
    LANGUAGES,
    NAMES,
    STRINGS,
    language_name,
    parse_language,
    resolve,
    system_language,
    t,
)
from asteroids.settings import LANGUAGE, Settings

ENGLISH = STRINGS[DEFAULT]
OTHERS = [language for language in LANGUAGES if language != DEFAULT]
WIDE = WIDTH - 80  # Lines drawn in the middle of the screen, with a margin each side.
# The worst cases a placeholder can take.
SAMPLE = {
    "level": 99,
    "bonus": 99999,
    "score": 999999,
    "initials": "A B C",
    # The longest name a button can have on the Controller screen.
    "button": "D-Right",
    "settings": "D-Right",
    "mute": "D-Right",
}


def placeholders(text):
    return {name for _, name, _, _ in string.Formatter().parse(text) if name}


# Where each string is drawn: its font (a game attribute) and the most width it may take.
# A string missing here fails test_every_string_is_measured, so new ones cannot skip the check.
# Limits that depend on the game are given as functions of it.
FITS = {
    "title.start": ("label_font", lambda g: SPLASH_SIZE[0] - 40),
    "title.start_touch": ("label_font", lambda g: SPLASH_SIZE[0] - 40),
    "title.hint": ("small_font", lambda g: SPLASH_SIZE[0] - 24),
    "title.hint_touch": ("small_font", lambda g: SPLASH_SIZE[0] - 24),
    "title.settings": ("small_font", lambda g: g.settings_rect.width - 24),
    "title.settings_touch": ("small_font", lambda g: g.settings_rect.width - 24),
    "title.start_pad": ("label_font", lambda g: SPLASH_SIZE[0] - 40),
    "title.hint_pad": ("small_font", lambda g: SPLASH_SIZE[0] - 24),
    "title.settings_pad": ("small_font", lambda g: g.settings_rect.width - 24),
    "hud.sound_off_pad": ("small_font", lambda g: 250),
    "pause.pad_resume": ("font", lambda g: WIDE),
    "pause.pad_settings": ("font", lambda g: WIDE),
    "pause.pad_quit": ("font", lambda g: WIDE),
    "over.leave_pad": ("font", lambda g: WIDE),
    "over.save_pad": ("font", lambda g: WIDE),
    "hud.lives": ("font", lambda g: 120),
    "hud.score": ("font", lambda g: 120),
    "hud.level": ("font", lambda g: 200),
    "hud.sound_off": ("small_font", lambda g: 250),
    "hud.shield": ("small_font", lambda g: 90),
    "banner.level": ("large_font", lambda g: WIDE),
    "banner.clear": ("font", lambda g: WIDE),
    "banner.shield": ("font", lambda g: WIDE),
    "banner.shield_how_touch": ("font", lambda g: WIDE),
    "banner.shield_how_key": ("font", lambda g: WIDE),
    "play.extra_life": ("label_font", lambda g: 300),
    "pause.title": ("large_font", lambda g: WIDE),
    "pause.tap_resume": ("font", lambda g: WIDE),
    "pause.press_resume": ("font", lambda g: WIDE),
    "pause.press_settings": ("font", lambda g: WIDE),
    "pause.press_quit": ("font", lambda g: WIDE),
    "pause.quit_button": ("font", lambda g: g.quit_rect.width - 24),
    "pause.settings_button": ("font", lambda g: g.pause_settings_rect.width - 24),
    "over.title": ("large_font", lambda g: WIDE),
    "over.reached": ("font", lambda g: WIDE),
    "over.leave_touch": ("font", lambda g: WIDE),
    "over.leave_key": ("font", lambda g: WIDE),
    "over.new_high": ("large_font", lambda g: WIDE),
    "over.initials": ("font", lambda g: WIDE),
    "over.save_touch": ("font", lambda g: WIDE),
    "over.save_key": ("font", lambda g: WIDE),
    "scores.title": ("font", lambda g: 300),
    "settings.title": ("large_font", lambda g: g.settings_layout.panel.width - 60),
    "settings.sound": ("label_font", lambda g: 150),
    "settings.music": ("label_font", lambda g: 150),
    "settings.effects": ("label_font", lambda g: 150),
    "settings.language": ("label_font", lambda g: 150),
    "settings.on": ("label_font", lambda g: 140),
    "settings.off": ("label_font", lambda g: 140),
    "settings.auto": ("label_font", lambda g: 140),
    "settings.back": ("label_font", lambda g: 300),
    "settings.stick": ("font", lambda g: 260),
    "settings.stick_aim": ("font", lambda g: g.bindings_layout.options[0].value.width - 10),
    "settings.stick_classic": ("font", lambda g: g.bindings_layout.options[0].value.width - 10),
    "settings.turn": ("font", lambda g: 260),
    "settings.controller": ("label_font", lambda g: 300),
    "bind.title": ("label_font", lambda g: g.bindings_layout.panel.width - 60),
    "bind.turn_left": ("font", lambda g: 280),
    "bind.turn_right": ("font", lambda g: 280),
    "bind.thrust": ("font", lambda g: 280),
    "bind.shield": ("font", lambda g: 280),
    "bind.fire": ("font", lambda g: 280),
    "bind.pause": ("font", lambda g: 280),
    "bind.settings": ("font", lambda g: 280),
    "bind.mute": ("font", lambda g: 280),
    "bind.quit": ("font", lambda g: 280),
    "bind.reset": ("font", lambda g: g.bindings_layout.reset.width - 24),
    "bind.listening": ("font", lambda g: g.bindings_layout.rows[0].slots[0].width - 12),
    "bind.hint_pad": ("small_font", lambda g: g.bindings_layout.panel.width - 40),
    "bind.hint_key": ("small_font", lambda g: g.bindings_layout.panel.width - 40),
    "bind.needs_one": ("small_font", lambda g: g.bindings_layout.panel.width - 40),
    "bind.aim": ("small_font", lambda g: g.bindings_layout.panel.width - 40),
    "bind.classic": ("small_font", lambda g: g.bindings_layout.panel.width - 40),
}


def test_every_language_has_exactly_the_same_strings_as_english():
    for language in OTHERS:
        assert set(STRINGS[language]) == set(ENGLISH), language


def test_every_language_is_named_and_listed():
    assert set(STRINGS) == set(LANGUAGES) == set(NAMES)
    assert LANGUAGES[0] == DEFAULT


def test_placeholders_match_english_in_every_language():
    for key, english in ENGLISH.items():
        for language in OTHERS:
            assert placeholders(STRINGS[language][key]) == placeholders(english), (language, key)


def test_no_string_is_empty_or_padded_at_the_ends():
    for language, table in STRINGS.items():
        for key, text in table.items():
            assert text and text == text.strip(), (language, key)


# A few words are the same in a language by nature (Score in French, Level in German).
SAME_AS_ENGLISH = {
    "settings.auto",
    "fr:hud.score",
    "de:hud.level",
    "de:banner.level",
    "fr:settings.stick",
    "de:settings.stick",
    "de:settings.controller",  # German says Controller too.
    "de:bind.title",
}


def test_no_language_is_left_with_english_by_accident():
    for language in OTHERS:
        for key, text in STRINGS[language].items():
            if text == ENGLISH[key]:
                assert key in SAME_AS_ENGLISH or f"{language}:{key}" in SAME_AS_ENGLISH, (
                    f"{language} {key} is still English: {text!r}"
                )


def test_every_string_is_measured():
    assert set(FITS) == set(ENGLISH)


@pytest.mark.parametrize("language", LANGUAGES)
def test_every_string_fits_where_it_is_drawn(game, language):
    too_wide = []
    for key, (font_name, limit) in FITS.items():
        font = getattr(game, font_name)
        text = t(
            language, key, **{k: v for k, v in SAMPLE.items() if k in placeholders(ENGLISH[key])}
        )
        if key == "banner.shield":
            how = max(
                (t(language, "banner.shield_how_touch"), t(language, "banner.shield_how_key")),
                key=font.size,
            )
            text = t(language, key, how=how)
        width = font.size(text)[0]
        if width > limit(game):
            too_wide.append(f"{key}: {width}px > {limit(game)}px  {text!r}")
    assert not too_wide, f"in {language}:\n" + "\n".join(too_wide)


def test_the_hud_lines_do_not_run_into_each_other(game):
    """Lives and Score sit in the corners, the level between them."""
    for language in LANGUAGES:
        left = game.font.size(t(language, "hud.lives"))[0]
        right = game.font.size(t(language, "hud.score"))[0]
        middle = game.font.size(t(language, "hud.level", level=99))[0]
        assert 20 + left < WIDTH / 2 - middle / 2 - 20, language
        assert 20 + right < WIDTH / 2 - middle / 2 - 20, language


def test_every_letter_used_exists_in_the_font(game):
    """A missing glyph is drawn as a box."""
    for language, table in STRINGS.items():
        for key, text in table.items():
            for character in text.upper() + text:
                assert game.font.metrics(character)[0] is not None, (language, key, character)
    for name in NAMES.values():
        for character in name:
            assert game.font.metrics(character)[0] is not None, name


def test_every_key_in_the_source_exists_and_every_key_is_used():
    # Only words that start like one of our keys, so file names such as "soundtrack.ogg" don't count.
    groups = "|".join(sorted({key.split(".")[0] for key in ENGLISH}))
    pattern = re.compile(rf'"((?:{groups})\.[a-z_]+)"')
    used = set()
    for path in (ROOT / "src" / "asteroids").glob("*.py"):
        text = path.read_text()
        if path.name == "i18n.py":
            text = text[text.index("def t(") :]  # The code, not the tables of words.
        used |= set(pattern.findall(text))
    assert used <= set(ENGLISH), f"unknown keys: {used - set(ENGLISH)}"
    assert set(ENGLISH) <= used, f"keys nothing uses: {set(ENGLISH) - used}"


# The functions


def test_t_fills_placeholders_and_falls_back_to_english():
    assert t("es", "banner.level", level=7) == "NIVEL 7"
    assert t("xx", "banner.level", level=7) == "LEVEL 7"
    assert t("fr", "title.settings") == STRINGS["fr"]["title.settings"]


def test_a_missing_key_in_a_language_falls_back_to_english(monkeypatch):
    monkeypatch.delitem(STRINGS["de"], "scores.title")
    assert t("de", "scores.title") == ENGLISH["scores.title"]


@pytest.mark.parametrize(
    ("tag", "expected"),
    [
        ("es", "es"),
        ("es-MX", "es"),
        ("pt_BR.UTF-8", "pt"),
        ("FR-ca", "fr"),
        ("de_DE:en_US", "de"),
        ("zh-CN", None),
        ("C", None),
        ("", None),
        (None, None),
    ],
)
def test_parse_language(tag, expected):
    assert parse_language(tag) == expected


def test_the_desktop_language_comes_from_the_environment(monkeypatch):
    for name in ("LC_ALL", "LC_MESSAGES", "LANGUAGE", "LANG"):
        monkeypatch.delenv(name, raising=False)
    assert system_language() == "en"
    monkeypatch.setenv("LANG", "de_DE.UTF-8")
    assert system_language() == "de"
    monkeypatch.setenv("LC_ALL", "C")  # Not ours: the next one is looked at.
    assert system_language() == "de"
    monkeypatch.setenv("LANGUAGE", "ja:pt_BR:en")
    assert system_language() == "pt"


def test_the_browsers_language_list_is_read_in_order(monkeypatch):
    navigator = SimpleNamespace(
        language="zh-CN",
        languages=SimpleNamespace(length=3, **{"0": "zh-CN", "1": "fr-CA", "2": "en"}),
    )

    class Languages:
        length = 3
        items = ("zh-CN", "fr-CA", "en")

        def __getitem__(self, index):
            return self.items[index]

    navigator.languages = Languages()
    monkeypatch.setattr(sys, "platform", "emscripten")
    monkeypatch.setitem(
        sys.modules, "platform", SimpleNamespace(window=SimpleNamespace(navigator=navigator))
    )
    assert system_language() == "fr"


def test_a_browser_that_cannot_say_gives_english(monkeypatch):
    monkeypatch.setattr(sys, "platform", "emscripten")
    monkeypatch.setitem(sys.modules, "platform", SimpleNamespace(window=SimpleNamespace()))
    assert system_language() == DEFAULT


def test_resolve_prefers_the_choice_and_falls_back_to_the_system():
    assert resolve(AUTO, "fr") == "fr"
    assert resolve("de", "fr") == "de"
    assert resolve("klingon", "fr") == "fr"


def test_language_names_are_their_own_and_auto_is_translated():
    assert language_name("pt", "de") == "Português"
    assert language_name(AUTO, "es") == STRINGS["es"]["settings.auto"]


# The game


def test_the_game_follows_the_system_language_until_one_is_chosen(monkeypatch, tmp_path):
    from asteroids.game import AsteroidsGame
    from asteroids.scores import MemoryStorage, Scoreboard

    monkeypatch.setattr("asteroids.game.system_language", lambda: "de")
    german = AsteroidsGame(Scoreboard(MemoryStorage()))
    assert german.language == "de" and german.tr("pause.title") == STRINGS["de"]["pause.title"]
    chosen = AsteroidsGame(
        Scoreboard(MemoryStorage()), settings_storage=MemoryStorage('{"language": "es"}')
    )
    assert chosen.language == "es"


def test_changing_the_language_row_changes_the_words_and_the_title_panel_at_once(game):
    before = pygame.image.tobytes(game.splash_panel, "RGBA")
    game.change_setting(LANGUAGE, 1)  # Auto, to English.
    game.change_setting(LANGUAGE, 1)  # English, to Spanish.
    assert game.settings.language == "es" and game.language == "es"
    assert game.tr("pause.title") == STRINGS["es"]["pause.title"]
    assert pygame.image.tobytes(game.splash_panel, "RGBA") != before, "the hint is in the panel"


def test_the_language_is_remembered(game):
    game.change_setting(LANGUAGE, 3)  # Auto, English, Spanish, French.
    from asteroids.settings import load_settings

    assert load_settings(game.settings_storage).language == "fr"


@pytest.mark.parametrize("touch", [False, True])
@pytest.mark.parametrize("language", LANGUAGES)
def test_every_screen_draws_in_every_language(game, language, touch):
    game.settings.language = language
    game.apply_settings()
    game.set_touch(touch)
    game.draw()  # Title.
    game.settings_open = True
    game.draw()
    game.settings_open = False
    game.start_game()
    game.level = game.level.__class__(2, 5, 1.0, 0)
    game.cleared_bonus = 12345
    game.banner_steps = 100
    game.draw()  # Banner with a clear bonus.
    game.start_level(2, 100)
    game.draw()
    game.start_level(2, 100)
    from asteroids.constants import SHIELD_FROM_LEVEL

    game.start_level(SHIELD_FROM_LEVEL, 100)
    game.draw()  # Shield banner.
    game.award(5000)
    game.draw()  # Extra life cue.
    game.toggle_pause()
    game.draw()
    game.settings.muted = True
    game.draw()  # Sound off, while paused.
    game.score = 500
    game.state = State.PLAYING
    game.end_game()
    game.draw()  # New high score, typing.
    game.new_entry = None
    game.state = State.GAME_OVER
    game.draw()
    step(game)


def test_a_new_language_choice_is_one_step_through_the_list(game):
    settings = Settings()
    seen = [settings.language]
    for _ in range(len(LANGUAGES)):
        settings.adjust(LANGUAGE, +1)
        seen.append(settings.language)
    assert seen == [AUTO, *LANGUAGES]
    settings.adjust(LANGUAGE, +1, wrap=True)
    assert settings.language == AUTO, "Enter goes round"
    assert not settings.can_decrease(LANGUAGE) and settings.can_increase(LANGUAGE)


def test_a_saved_language_that_is_not_ours_is_ignored():
    assert Settings.from_json('{"language": "tlh"}').language == AUTO
    assert Settings.from_json('{"language": 5}').language == AUTO
    assert Settings.from_json('{"language": "fr"}').language == "fr"


def test_the_contributing_guide_says_how_to_correct_a_translation():
    text = Path(ROOT / "CONTRIBUTING.md").read_text()
    assert "i18n.py" in text
