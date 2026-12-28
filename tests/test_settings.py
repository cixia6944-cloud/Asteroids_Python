"""Settings: the data, saving and loading, and what they do to the game's sound."""

import json
import sys

import pygame
import pytest

from asteroids.constants import SOUND_VOLUMES
from asteroids.scores import FileStorage, MemoryStorage
from asteroids.settings import (
    EFFECTS,
    MAX_VOLUME,
    MUSIC,
    ROWS,
    SOUND,
    Settings,
    load_settings,
    save_settings,
)


def press(game, code):
    game.handle_keydown(pygame.event.Event(pygame.KEYDOWN, key=code))


def test_the_defaults_leave_the_sound_as_it_was_before_settings_existed():
    settings = Settings()
    assert not settings.muted
    assert settings.music_volume == 1.0 and settings.effects_volume == 1.0


def test_volumes_step_and_stop_at_the_ends():
    settings = Settings()
    settings.adjust(MUSIC, +1)
    assert settings.music == MAX_VOLUME
    for _ in range(MAX_VOLUME + 3):
        settings.adjust(MUSIC, -1)
    assert settings.music == 0
    assert settings.music_volume == 0


def test_enter_and_clicks_take_a_volume_round_to_the_other_end():
    settings = Settings(effects=MAX_VOLUME)
    settings.adjust(EFFECTS, +1, wrap=True)
    assert settings.effects == 0
    settings.adjust(EFFECTS, -1, wrap=True)
    assert settings.effects == MAX_VOLUME


def test_the_sound_switch_follows_the_arrows_and_flips_on_enter():
    settings = Settings()
    settings.adjust(SOUND, -1)
    assert settings.muted and not settings.value(SOUND)
    settings.adjust(SOUND, -1)
    assert settings.muted, "left twice is still off"
    settings.adjust(SOUND, +1)
    assert not settings.muted
    settings.adjust(SOUND, +1, wrap=True)  # Enter flips it, whichever arrow it came with
    assert settings.muted
    settings.adjust(SOUND, -1, wrap=True)
    assert not settings.muted


def test_muting_silences_both_without_losing_the_volumes():
    settings = Settings(music=4, effects=7)
    settings.adjust(SOUND, -1)
    assert settings.music_volume == 0 and settings.effects_volume == 0
    settings.adjust(SOUND, +1)
    assert settings.music_volume == 0.4 and settings.effects_volume == 0.7


def test_an_unknown_setting_is_an_error():
    with pytest.raises(ValueError):
        Settings().adjust("brightness", 1)
    with pytest.raises(ValueError):
        Settings().value("brightness")


def test_every_row_can_be_read_and_changed():
    settings = Settings()
    for name in ROWS:
        settings.value(name)
        settings.adjust(name, -1)


def test_settings_survive_a_save_and_load():
    storage = MemoryStorage()
    save_settings(storage, Settings(muted=True, music=3, effects=9))
    assert load_settings(storage) == Settings(muted=True, music=3, effects=9)


def test_settings_survive_a_file(tmp_path):
    storage = FileStorage(tmp_path / "nested" / "settings.json")
    save_settings(storage, Settings(music=2))
    assert load_settings(storage).music == 2


@pytest.mark.parametrize(
    "text",
    [None, "", "not json", "[]", "7", "null", '{"music": "loud"}', '{"music": 11, "effects": -1}'],
)
def test_nothing_that_was_saved_can_break_loading(text):
    assert Settings.from_json(text) == Settings()


def test_a_save_with_a_missing_or_extra_field_keeps_the_rest():
    text = json.dumps({"music": 5, "something_new": True})
    assert Settings.from_json(text) == Settings(music=5)


def test_true_is_not_a_volume():
    assert Settings.from_json('{"music": true}').music == MAX_VOLUME
    assert Settings.from_json('{"muted": 1}').muted is False


def test_unreadable_or_unwritable_storage_is_ignored(capsys):
    class Broken:
        def load(self):
            raise OSError("disk on fire")

        def save(self, text):
            raise OSError("disk on fire")

    assert load_settings(Broken()) == Settings()
    save_settings(Broken(), Settings())
    assert capsys.readouterr().out.count("Could not") == 2


@pytest.mark.parametrize("module", ["settings", "i18n", "gamepad"])
def test_the_pure_modules_import_no_pygame_and_nothing_that_does(module):
    """Settings and the words must work without a window. Settings may use i18n, which is pure."""
    import ast
    from pathlib import Path

    import asteroids

    path = Path(asteroids.__file__).parent / f"{module}.py"
    imported = set()
    for node in ast.walk(ast.parse(path.read_text())):
        if isinstance(node, ast.Import):
            imported |= {alias.name for alias in node.names}
        elif isinstance(node, ast.ImportFrom) and node.module:
            imported.add(node.module)
    assert not {name for name in imported if name.split(".")[0] == "pygame"}
    assert imported & {"asteroids"} == set()
    assert {n for n in imported if n.startswith("asteroids.")} <= {
        "asteroids.i18n",
        "asteroids.gamepad",
        "asteroids.touch",
        "asteroids.constants",
    }


# What the settings do to the running game.


def test_changing_the_effects_volume_changes_every_sound_in_proportion(game):
    game.change_setting(EFFECTS, -5)
    assert game.settings.effects == 5
    for name, sound in game.assets.sounds.items():
        assert sound.get_volume() == pytest.approx(SOUND_VOLUMES[name] * 0.5, abs=0.01)
    assert pygame.mixer.music.get_volume() == 1.0, "the music has its own volume"


def test_changing_the_music_volume_leaves_the_effects_alone(game):
    game.change_setting(MUSIC, -7)
    assert pygame.mixer.music.get_volume() == pytest.approx(0.3, abs=0.01)
    shot = game.assets.sounds["shot"]
    assert shot.get_volume() == pytest.approx(SOUND_VOLUMES["shot"], abs=0.01)


def test_settings_are_saved_when_changed_and_loaded_at_the_next_start(tmp_path):
    from asteroids.game import AsteroidsGame
    from asteroids.scores import Scoreboard

    store = FileStorage(tmp_path / "settings.json")
    first = AsteroidsGame(Scoreboard(MemoryStorage()), settings_storage=store)
    first.change_setting(MUSIC, -4)
    press(first, pygame.K_m)
    pygame.mixer.music.set_volume(1.0)  # The music volume belongs to the process, not the game.
    second = AsteroidsGame(Scoreboard(MemoryStorage()), settings_storage=store)
    assert second.settings == Settings(muted=True, music=6, effects=MAX_VOLUME)
    assert second.muted
    assert pygame.mixer.music.get_volume() == 0, "it starts silent, as it was left"
    assert all(sound.get_volume() == 0 for sound in second.assets.sounds.values())


def test_the_tests_never_use_the_players_real_settings_file(game):
    assert isinstance(game.settings_storage, MemoryStorage)


def test_m_still_toggles_mute_and_it_is_remembered(game):
    press(game, pygame.K_m)
    assert game.muted
    assert load_settings(game.settings_storage).muted
    press(game, pygame.K_m)
    assert not load_settings(game.settings_storage).muted


@pytest.mark.skipif(sys.platform == "emscripten", reason="desktop path")
def test_default_settings_live_next_to_the_scores_under_their_own_name(monkeypatch, tmp_path):
    from asteroids import scores
    from asteroids.settings import SETTINGS_KEY

    monkeypatch.setattr(pygame.system, "get_pref_path", lambda *a: str(tmp_path))
    storage = scores.default_storage(SETTINGS_KEY)
    assert storage.path.name == f"{SETTINGS_KEY}.json"
    assert scores.default_storage().path.name != storage.path.name
