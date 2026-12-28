"""The words the game shows, in each language. No pygame.

English is the original. The other languages were written by an AI and have not been checked by
a native speaker: corrections are welcome (see CONTRIBUTING.md). Only Latin-script languages are
here because the bundled font, Audiowide, has no other letters.

To add a string: put it in every language below (a test checks they all have the same keys and
the same {placeholders}), use it with `t(language, key, name=value)`, and add its drawing space to
`FITS` in tests/test_i18n.py so that it is measured in every language.
"""

import os
import sys

AUTO = "auto"  # The setting's value for "use the system's language".
DEFAULT = "en"
LANGUAGES = ("en", "es", "fr", "de", "pt")
# Each language's own name, as its speakers write it.
NAMES = {
    "en": "English",
    "es": "Español",
    "fr": "Français",
    "de": "Deutsch",
    "pt": "Português",
}

STRINGS: dict[str, dict[str, str]] = {
    "en": {
        "title.start": "CLICK OR PRESS ENTER",
        "title.start_touch": "TAP TO START",
        "title.hint": "Left/Right: ship   Space: fire   P: pause   M: mute",
        "title.hint_touch": "Tap the arrows to choose a ship",
        "title.settings": "SETTINGS  (S)",
        "title.settings_touch": "SETTINGS",
        "hud.lives": "Lives",
        "hud.score": "Score",
        "hud.level": "Level {level}",
        "hud.sound_off": "Sound off (M)",
        "hud.shield": "Shield",
        "banner.level": "LEVEL {level}",
        "banner.clear": "Level clear  +{bonus}",
        "banner.shield": "Shield online: {how}",
        "banner.shield_how_touch": "hold the shield button",
        "banner.shield_how_key": "hold Down",
        "play.extra_life": "EXTRA LIFE",
        "pause.title": "PAUSED",
        "pause.tap_resume": "Tap to resume",
        "pause.press_resume": "Press P to resume",
        "pause.press_settings": "Press S for settings",
        "pause.press_quit": "Press Q to quit (score not saved)",
        "pause.quit_button": "QUIT  (score not saved)",
        "pause.settings_button": "SETTINGS",
        "over.title": "GAME OVER",
        "over.reached": "Score: {score}   Level: {level}",
        "over.leave_touch": "Tap or press Enter",
        "over.leave_key": "Click or press Enter",
        "over.new_high": "NEW HIGH SCORE",
        "over.initials": "Initials: {initials}",
        "over.save_touch": "Tap or press Enter to save",
        "over.save_key": "Press Enter to save",
        "scores.title": "HIGH SCORES",
        "settings.title": "SETTINGS",
        "settings.sound": "Sound",
        "settings.music": "Music",
        "settings.effects": "Effects",
        "settings.language": "Language",
        "settings.on": "On",
        "settings.off": "Off",
        "settings.auto": "Auto",
        "settings.back": "BACK",
    },
    "es": {
        "title.start": "CLIC O ENTER",
        "title.start_touch": "TOCA PARA EMPEZAR",
        "title.hint": "Izq/Der: nave   Espacio: disparo   P: pausa   M: mudo",
        "title.hint_touch": "Toca las flechas para elegir nave",
        "title.settings": "AJUSTES  (S)",
        "title.settings_touch": "AJUSTES",
        "hud.lives": "Vidas",
        "hud.score": "Puntos",
        "hud.level": "Nivel {level}",
        "hud.sound_off": "Sin sonido (M)",
        "hud.shield": "Escudo",
        "banner.level": "NIVEL {level}",
        "banner.clear": "Nivel superado  +{bonus}",
        "banner.shield": "Escudo activo: {how}",
        "banner.shield_how_touch": "mantén el botón del escudo",
        "banner.shield_how_key": "mantén Abajo",
        "play.extra_life": "VIDA EXTRA",
        "pause.title": "PAUSA",
        "pause.tap_resume": "Toca para continuar",
        "pause.press_resume": "Pulsa P para continuar",
        "pause.press_settings": "Pulsa S para los ajustes",
        "pause.press_quit": "Pulsa Q para salir (no se guarda)",
        "pause.quit_button": "SALIR  (no se guarda)",
        "pause.settings_button": "AJUSTES",
        "over.title": "FIN DEL JUEGO",
        "over.reached": "Puntos: {score}   Nivel: {level}",
        "over.leave_touch": "Toca o pulsa Enter",
        "over.leave_key": "Haz clic o pulsa Enter",
        "over.new_high": "NUEVO RÉCORD",
        "over.initials": "Iniciales: {initials}",
        "over.save_touch": "Toca o pulsa Enter para guardar",
        "over.save_key": "Pulsa Enter para guardar",
        "scores.title": "RÉCORDS",
        "settings.title": "AJUSTES",
        "settings.sound": "Sonido",
        "settings.music": "Música",
        "settings.effects": "Efectos",
        "settings.language": "Idioma",
        "settings.on": "Sí",
        "settings.off": "No",
        "settings.auto": "Auto",
        "settings.back": "ATRÁS",
    },
    "fr": {
        "title.start": "CLIC OU ENTRÉE",
        "title.start_touch": "TOUCHEZ POUR JOUER",
        "title.hint": "G/D : vaisseau   Espace : tir   P : pause   M : muet",
        "title.hint_touch": "Touchez les flèches : choix du vaisseau",
        "title.settings": "OPTIONS  (S)",
        "title.settings_touch": "OPTIONS",
        "hud.lives": "Vies",
        "hud.score": "Score",
        "hud.level": "Niveau {level}",
        "hud.sound_off": "Son coupé (M)",
        "hud.shield": "Bouclier",
        "banner.level": "NIVEAU {level}",
        "banner.clear": "Niveau terminé  +{bonus}",
        "banner.shield": "Bouclier actif : {how}",
        "banner.shield_how_touch": "maintenez le bouton du bouclier",
        "banner.shield_how_key": "maintenez Bas",
        "play.extra_life": "VIE BONUS",
        "pause.title": "PAUSE",
        "pause.tap_resume": "Touchez pour reprendre",
        "pause.press_resume": "Appuyez sur P pour reprendre",
        "pause.press_settings": "Appuyez sur S pour les options",
        "pause.press_quit": "Appuyez sur Q pour quitter (score perdu)",
        "pause.quit_button": "QUITTER  (score perdu)",
        "pause.settings_button": "OPTIONS",
        "over.title": "PARTIE TERMINÉE",
        "over.reached": "Score : {score}   Niveau : {level}",
        "over.leave_touch": "Touchez ou appuyez sur Entrée",
        "over.leave_key": "Cliquez ou appuyez sur Entrée",
        "over.new_high": "NOUVEAU RECORD",
        "over.initials": "Initiales : {initials}",
        "over.save_touch": "Touchez ou Entrée pour enregistrer",
        "over.save_key": "Entrée pour enregistrer",
        "scores.title": "MEILLEURS SCORES",
        "settings.title": "OPTIONS",
        "settings.sound": "Son",
        "settings.music": "Musique",
        "settings.effects": "Effets",
        "settings.language": "Langue",
        "settings.on": "Oui",
        "settings.off": "Non",
        "settings.auto": "Auto",
        "settings.back": "RETOUR",
    },
    "de": {
        "title.start": "KLICK ODER ENTER",
        "title.start_touch": "ZUM STARTEN TIPPEN",
        "title.hint": "Pfeile: Schiff   Leertaste: Feuer   P: Pause   M: Ton",
        "title.hint_touch": "Pfeile antippen, um ein Schiff zu wählen",
        "title.settings": "OPTIONEN  (S)",
        "title.settings_touch": "OPTIONEN",
        "hud.lives": "Leben",
        "hud.score": "Punkte",
        "hud.level": "Level {level}",
        "hud.sound_off": "Ton aus (M)",
        "hud.shield": "Schild",
        "banner.level": "LEVEL {level}",
        "banner.clear": "Level geschafft  +{bonus}",
        "banner.shield": "Schild bereit: {how}",
        "banner.shield_how_touch": "Schildtaste gedrückt halten",
        "banner.shield_how_key": "Pfeil nach unten halten",
        "play.extra_life": "EXTRALEBEN",
        "pause.title": "PAUSE",
        "pause.tap_resume": "Zum Fortsetzen tippen",
        "pause.press_resume": "P drücken zum Fortsetzen",
        "pause.press_settings": "S drücken für Optionen",
        "pause.press_quit": "Q drücken zum Beenden (ohne Speichern)",
        "pause.quit_button": "BEENDEN  (ohne Speichern)",
        "pause.settings_button": "OPTIONEN",
        "over.title": "SPIEL VORBEI",
        "over.reached": "Punkte: {score}   Level: {level}",
        "over.leave_touch": "Tippen oder Enter drücken",
        "over.leave_key": "Klicken oder Enter drücken",
        "over.new_high": "NEUER HIGHSCORE",
        "over.initials": "Initialen: {initials}",
        "over.save_touch": "Tippen oder Enter zum Speichern",
        "over.save_key": "Enter zum Speichern",
        "scores.title": "BESTENLISTE",
        "settings.title": "OPTIONEN",
        "settings.sound": "Ton",
        "settings.music": "Musik",
        "settings.effects": "Effekte",
        "settings.language": "Sprache",
        "settings.on": "An",
        "settings.off": "Aus",
        "settings.auto": "Auto",
        "settings.back": "ZURÜCK",
    },
    "pt": {
        "title.start": "CLIQUE OU ENTER",
        "title.start_touch": "TOQUE PARA COMEÇAR",
        "title.hint": "Esq/Dir: nave   Espaço: tiro   P: pausa   M: mudo",
        "title.hint_touch": "Toque nas setas para escolher a nave",
        "title.settings": "OPÇÕES  (S)",
        "title.settings_touch": "OPÇÕES",
        "hud.lives": "Vidas",
        "hud.score": "Pontos",
        "hud.level": "Nível {level}",
        "hud.sound_off": "Sem som (M)",
        "hud.shield": "Escudo",
        "banner.level": "NÍVEL {level}",
        "banner.clear": "Nível concluído  +{bonus}",
        "banner.shield": "Escudo ativo: {how}",
        "banner.shield_how_touch": "segure o botão do escudo",
        "banner.shield_how_key": "segure Baixo",
        "play.extra_life": "VIDA EXTRA",
        "pause.title": "PAUSADO",
        "pause.tap_resume": "Toque para continuar",
        "pause.press_resume": "Pressione P para continuar",
        "pause.press_settings": "Pressione S para opções",
        "pause.press_quit": "Pressione Q para sair (não salva)",
        "pause.quit_button": "SAIR  (não salva)",
        "pause.settings_button": "OPÇÕES",
        "over.title": "FIM DE JOGO",
        "over.reached": "Pontos: {score}   Nível: {level}",
        "over.leave_touch": "Toque ou pressione Enter",
        "over.leave_key": "Clique ou pressione Enter",
        "over.new_high": "NOVO RECORDE",
        "over.initials": "Iniciais: {initials}",
        "over.save_touch": "Toque ou Enter para salvar",
        "over.save_key": "Pressione Enter para salvar",
        "scores.title": "RECORDES",
        "settings.title": "OPÇÕES",
        "settings.sound": "Som",
        "settings.music": "Música",
        "settings.effects": "Efeitos",
        "settings.language": "Idioma",
        "settings.on": "Sim",
        "settings.off": "Não",
        "settings.auto": "Auto",
        "settings.back": "VOLTAR",
    },
}


def t(language: str, key: str, **values: object) -> str:
    """The text for `key` in `language`, with {placeholders} filled in from `values`.

    A language or key that is missing falls back to English, so a gap never shows a blank.
    """
    text = STRINGS.get(language, {}).get(key) or STRINGS[DEFAULT][key]
    return text.format(**values) if values else text


def language_name(choice: str, language: str) -> str:
    """What the language row says for a choice: a language's own name, or Auto in `language`."""
    return t(language, "settings.auto") if choice == AUTO else NAMES[choice]


def parse_language(tag: str | None) -> str | None:
    """A supported language from a tag such as "es-MX", "pt_BR.UTF-8" or "fr", else None."""
    if not tag:
        return None
    code = tag.replace("_", "-").split(".")[0].split("-")[0].lower()
    return code if code in LANGUAGES else None


def system_language() -> str:
    """The language of the browser or the system, if it is one of ours, else English."""
    if sys.platform == "emscripten":
        try:
            import platform

            tags = [str(platform.window.navigator.language)]
            languages = platform.window.navigator.languages
            tags += [str(languages[i]) for i in range(int(languages.length))]
        except Exception:  # No navigator to ask.
            tags = []
    else:
        tags = [
            os.environ.get(name) or "" for name in ("LC_ALL", "LC_MESSAGES", "LANGUAGE", "LANG")
        ]
        tags = [tag for value in tags for tag in value.split(":")]
    return next((code for code in map(parse_language, tags) if code), DEFAULT)


def resolve(choice: str, system: str) -> str:
    """The language to use: the player's choice, or the system's when the choice is Auto."""
    return choice if choice in LANGUAGES else system
