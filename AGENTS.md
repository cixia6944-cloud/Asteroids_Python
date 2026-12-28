# AGENTS.md

Guidance for coding agents and contributors. `CLAUDE.md` imports this file, so edit only this one.

An Asteroids-style arcade game in Python with pygame, also built for the browser with pygbag.

## Commands

Run commands from the repository root. They need [uv](https://docs.astral.sh/uv/).

```sh
uv sync                                  # create .venv from uv.lock
uv run python src/main.py                # desktop game
uv run python src/main.py --level 4      # developer mode, starting at level 4
uv run ruff check . && uv run ruff format .
uv run ty check                          # types
uv run pytest                            # unit and end-to-end tests, headless
uv run --group web pytest -m web         # web smoke test, needs network
uv run python tools/generate_ships.py    # redraw ships, site icons, link preview and docs/ships.png

# web build, output in src/build/web
uv run python -m pygbag --title Asteroids --template web/index.tmpl --icon web/favicon.png --build src/main.py
```

Before committing, run Ruff, `ty` and the tests. Run the web test after changing the main loop, the page template, or using a pygame feature for the first time. Its first run needs `uv run --group web playwright install chromium`.

## Layout

`src/` is what pygbag bundles for the web, so it holds only what the game needs.

| Path | Contents |
|---|---|
| `src/main.py` | Entry point for desktop and web |
| `src/asteroids/game.py` | `AsteroidsGame`: states, input, update, levels, collisions, drawing, main loop |
| `src/asteroids/levels.py` | Level rules and asteroid sizes |
| `src/asteroids/dev.py` | Developer mode options, and `--touch` |
| `src/asteroids/touch.py` | Touch button layout and which finger holds which button (no pygame) |
| `src/asteroids/touch_view.py` | Draws the touch buttons |
| `src/asteroids/entities/` | `Sprite` base class, `Ship` and `Asteroid` |
| `src/asteroids/assets.py` | `load_assets()`: images, sounds and font path |
| `src/asteroids/scores.py` | High score table, and the storage classes: a file on desktop, `localStorage` on web, memory for tests |
| `src/asteroids/settings.py` | Player settings (sound on/off, music and effects volume), saved as JSON; no pygame |
| `src/asteroids/i18n.py` | Every word the game draws, in English, Spanish, French, German and Portuguese; language detection; no pygame |
| `src/asteroids/gamepad.py` | Controller buttons, axes, bindings, stick aim; no pygame |
| `src/asteroids/controllers.py` | Glue between pygame's controller events and `gamepad.py` |
| `src/asteroids/bindings_view.py` | The Controls screen's layout and drawing |
| `src/asteroids/settings_view.py` | The settings screen's layout (used for drawing and for clicks) and drawing |
| `src/asteroids/constants.py` | Tuning values and type aliases |
| `src/asteroids/utils.py` | Vector, distance and rotation helpers |
| `src/assets/` | Images, sounds and fonts |
| `src/static/` | Copied next to the web page: a link to the font, and the generated icons and link preview |
| `tools/` | Scripts that generate art |
| `sounds_for_later/` | Sounds for features not built yet |
| `web/` | Page template and favicon for the web build |
| `tests/` | Unit and end-to-end tests; `tests/web/` is the browser test |
| `docs/ROADMAP.md` | Level design and order of work |

## Things to know

### Game loop
- `AsteroidsGame.state` is a `State`: title, playing, paused or game over.
- `update()` advances one fixed step (60 a second) and `draw()` only renders. `advance()` turns elapsed time into steps.
- Movement, friction, lifespans and timers are counted in steps.
- Turning and thrust come from `held_keys` on each step, so a missed key event can't leave the ship turning.
- A level starts with a banner; its asteroids spawn when the banner ends. It is cleared when `rock_group` empties.

### Developer mode
`--level N` or `--dev` on desktop, `?level=N` or `?dev` on the web (`dev.py`). On the title screen Up and Down pick the starting level. In play, N and B change level and I toggles invincibility. Scores are not saved.

### Touch
- In the browser each finger arrives as `FINGERDOWN/MOTION/UP` with a `finger_id` and `x`, `y` as fractions of the canvas (0 to 1), so multiply by `WIDTH` and `HEIGHT`. This was measured in the pygbag build with real multi-touch (Chromium, CDP). A touch is also sent as a mouse click with `touch=True`, which carries only the first finger.
- The game uses the finger events, and `run()` ignores mouse clicks with `touch=True`. Acting on both would resume a paused game the moment the pause button's finger lifted; the browser test fails if this breaks.
- A touch that starts outside the canvas is never delivered, so the buttons are drawn on the canvas, in game pixels, and the page tells phone users to turn sideways.
- `TouchPad` (`touch.py`) tracks fingers by id. Buttons stand in for keys through `AsteroidsGame.is_held()`, so keyboard and touch work together. Fire is a press, not a hold, like Space.
- Menus use taps: `handle_mouseclick()` serves both clicks and taps. A finger that went down on a play button is not also a tap.
- The controls appear on the first touch, or at the start if the browser's pointer is coarse, or with `--touch` / `?touch`. T toggles them (useful on a desktop).
- Not built: typing high score initials by touch (a tap saves blank initials), and a mute button.

### Settings screen
- It is a layer over the title or the pause screen (`settings_open`), not a `State`, so the game underneath stays as it was: a paused game stays paused. Esc closes it, not the pause.
- `S` opens it, on the title and pause screens only (S is also a letter for high score initials, which is checked first). A button opens it by click or tap: `settings_rect` on the title, `pause_settings_rect` on the touch pause screen.
- Rows are `ROWS` in `settings.py`; the layout in `settings_view.py` is the one source for drawing and hit tests. Left and right step without wrapping; Enter, and a click on the Sound row, flip or go round. A test fits every value between its arrows, so check it when adding a row or a longer value.
- A **Controls** row after the settings rows opens the bindings screen (`bindings_open`, a layer over the settings screen, like settings over the pause). Stick and turn speed (`CONTROLLER_ROWS`) are the first two rows of that screen, with arrows like the settings rows, above the controls, Reset and Back (`bindings_view.FIRST_CONTROL`, `RESET`, `BACK`).
- Not built from #47: turn sensitivity, ship choice and clearing scores here.

### Game controller
- `gamepad.py` is pure: `Button`, `Axis`, `Control` (what a player can do), `Gamepad` (what is held) and `bind`/`clear`. `controllers.py` is the thin glue to `pygame._sdl2.controller`. pygbag's pygame (2.5.7) has no such module (measured: `ImportError`), so there it falls back to `pygame.joystick`, which the browser's Gamepad API feeds: only a pad with the standard layout (17 or more buttons, since an Xbox Wireless controller has 18 in Chrome, measured, and exactly 4 axes) is used, buttons by the W3C numbers in `JOY_BUTTONS` (the triggers are buttons 6 and 7, there is no trigger axis) and axis values -1 to 1 scaled to the controller's range. A browser lists a pad only after a button press on it, so `Controllers.refresh()` looks again about once a second (`poll_controllers`) rather than relying on the plug-in event. `bindings_view.py` is the Controller screen.
- Either stick **aims**: `Gamepad.aim` is the angle the stick points, and `apply_controls` turns the ship toward it with `aim_turn()` (a share of the gap each step, at least `AIM_TURN_MIN` and at most `AIM_TURN_STEP` degrees, scaled by `turn_factor(Settings.turn)`), so up and down on a stick are not thrust or shield. Those are buttons. SDL reports stick up as negative. Settings, Controller sets `stick` (`aim`, or `classic`: the left stick turns, thrusts and shields like the D-pad) and `turn` (1 to 9).
- A released stick springs back through the middle and can swing past it, so its direction on the way back is noise. `Gamepad.tick()`, called once a step, notices a fast fall toward the middle and keeps the heading from a step ago (`STICK_RETREAT`, `STICK_EDGE`, `STICK_REGAIN`). It is judged per step, not per report, because the two axes of a stick arrive one at a time; and not near the edge, where the reach wobbles while turning. The tests feed it recorded shapes; tune with a real pad.
- The hints follow the device used last (`last_device`, `use_device()`): a key or click in `run()` sets keyboard, a pad press or a pushed stick sets pad. It is not set in `handle_keydown`, because `press_key()` calls that for pad commands.
- Triggers are axes; `Gamepad` turns them into the `LEFT_TRIGGER` and `RIGHT_TRIGGER` buttons (with two marks, so they do not flicker) so they can be bound like any other.
- Bindings: each `Control` has one or two buttons (`Settings.bindings`, saved as button names; anything invalid gives the defaults). A button belongs to one control. `bind()` and `clear()` keep every control with at least one button; test_no_sequence_of_binds_breaks_the_rules tries everything. Fixed and not rebindable: A confirm, B back, X clear (on the Controller screen), the D-pad and left stick in menus.
- B does not pause: the defaults were chosen after playing on a real Xbox Series X pad. Start is pause and start.
- A controller has no key-up for menus, so `press_key()` does a key's press and lets go. Hints that name a button go through `tr()`, which fills `{button}` from the current bindings (`PAD_HINT_CONTROLS`).
- macOS delivers controller events only to the focused window, unless `SDL_JOYSTICK_ALLOW_BACKGROUND_EVENTS=1` is set. Fine for the game; it matters when probing from a script.
- The loading screen waits for the loader's "user media engagement" (`MM.UME`), which a browser grants only for a click, tap or key press, never a controller. The page script (`web/index.tmpl`, `padStart`) polls `navigator.getGamepads()`; a press tries the loader's own silent-sound probe and, if refused, sets `MM.UME = true` anyway (`window.padStart` is `granted` or `forced`), so the game starts but its sound stays locked until a real click, tap or key. The loader's `MM.UME` starts out `true` before it is set properly, so don't stop polling on it. Headless Chromium grants autoplay on its own, so the web test imitates a browser's refusal (`BLOCK_AUTOPLAY`). Not checked: what a real browser does with sound after a forced start (needs ears).
- `?padinfo` / `--padinfo` (`dev.py`) draws `Controllers.describe()` at the bottom: how many pads the browser lists, each one's name, button and axis counts and whether it is used, and the last event. Use it first when a pad is not found; it is how the 18-button pad was diagnosed.
- The web test drives the built page with a mocked `navigator.getGamepads` (a real browser pad cannot be scripted); it was checked to fail without the joystick fallback. Not checked: a real pad in a real browser, Firefox and Safari.
- Not built: rumble, binding the sticks, a per-pad layout.

### Extra lives
Every score change goes through `AsteroidsGame.award()`, which gives a life for each multiple of `EXTRA_LIFE_EVERY` passed and starts the on-screen cue. Don't add to `score` directly. The threshold and the cue reset with `reset()`. The points table did not change, so `STORAGE_KEY` was not bumped.

### Translations
- Text is drawn with `game.tr(key, **values)`, never a literal. Add the string to every language in `i18n.py`; `tests/test_i18n.py` fails if a language lacks a key or a `{placeholder}`, if a non-English text is still English, if a key is unused or unknown, and if any string is wider than its space. Add the new key to `FITS` there with its font and limit.
- The language is `Settings.language`: `auto` (the browser's `navigator.languages`, or `LANG` and friends on the desktop; English if none match) or one of `LANGUAGES`. Changing it rebuilds the title panel, whose hint is part of its picture.
- Only Latin-script languages: Audiowide has no other letters. The non-English texts are unreviewed AI translations. Developer-mode text, ship names and the page template's own text (noscript, rotate hint, loading prompt) are English only.

### Shield
From `SHIELD_FROM_LEVEL`, holding Down raises it. A hit breaks the asteroid and costs charge instead of a life. Its numbers are in `constants.py`.

### Sprites
- `Sprite.pos` is the top-left corner. Use `pos_center` for geometry, and `wrapped_dist` since the screen wraps.
- The ship's hit circle is `SHIP_RADIUS`, the shield's is `SHIELD_RADIUS`. Missiles start at the front of the art, measured when the `Ship` is made.
- Sprites wrap at the edges unless created with `wraps=False`, as missiles are.
- Angles are in degrees: 0 points right, positive is counter-clockwise.

### Web build
- The main loop must stay `async` and `await asyncio.sleep(0)` every frame, or the page freezes.
- Parts of pygame are missing in the browser, such as `pygame.time.set_timer`.
- `src/main.py` must keep `import pygame`, which pygbag uses to decide what to load.
- The browser runs Python 3.12. Development uses 3.13 (`.python-version`), so don't use newer syntax.
- Accessibility: the page has a `main` landmark and a hidden `h1` (the large loading title is `aria-hidden`), the canvas is `role=\"application\"` with a described name, and the web test runs an axe scan while loading and while running. pygbag cancels Tab, which would trap keyboard users, so the template lets it through; keep it, and keep `tabindex` at 0 (a positive value fails the scan). The scan skips pygbag's own off-screen measuring element. A screen reader pass needs a person.
- System preferences: there is deliberately no light theme (the art is a night sky); the page declares `color-scheme: dark`. It follows `prefers-reduced-motion` (page and, through `motion.py`, the canvas: the title prompt and the extra life cue hold still), `prefers-contrast: more` and `forced-colors` (CSS in the template). Decorative motion in the game should check `self.reduce_motion`; the ship's blink after a hit is gameplay feedback and is left. The web test emulates each preference. Desktop pygame cannot ask the system, so reduced motion is web only.
- Offline and install: `src/static/manifest.webmanifest` and `sw.js`, registered by the template. The service worker only controls pages loaded after it is installed, and pygbag fetches its runtime (`pygame-web.github.io`: Python as WebAssembly, about 22 MB) before that, so the page tells the worker which CDN URLs it used once the game has loaded (`keep-runtime`). Without that the first visit would not work offline. Every name in `sw.js`'s `SHELL` must exist in the build, or the install fails and nothing is stored (`tests/test_pwa.py` checks this). Own files are fetched network first so a deploy reaches players; CDN files are cache first. If you change what the worker stores, bump `CACHE_VERSION` in `sw.js` and the cache name in the web test. The web test goes offline with `--host-resolver-rules`; a `file` or `http` test alone would not catch a cache that is only half filled.
- `web/index.tmpl` is pygbag 0.9.3's default template, restyled. Compare again when upgrading pygbag.
- The page's description, canonical address and link preview use the GitHub Pages address, which is hard-coded in the template and in `tests/conftest.py`. Icon links must stay relative, because the site lives under `/Asteroids_Python/`. Change the icons in `tools/generate_ships.py`, not by hand.

### Other
- The dependency is `pygame-ce`, imported as `pygame`.
- `load_assets()` needs the display mode set first. `AsteroidsGame` does both.
- Tests must not touch the player's high scores: use the `game` fixture, which stores them in a temporary folder.
- If scoring rules change, bump `STORAGE_KEY` in `scores.py`.
- A new setting is a field in `Settings`, an id in `ROWS` and a branch in `adjust()`; saving and loading follow. Apply it in `AsteroidsGame.apply_settings()`, the one place that hands settings to the sound, and change it through `change_setting()`, which also saves. Loading ignores anything missing or invalid, so an old save never breaks. If a field changes meaning, bump `SETTINGS_KEY`.
- The tests replace `default_storage` with a memory store (`tests/conftest.py`), so they never read or write the player's real files; a game built in a test still needs the `game` fixture or its own stores.

## Conventions

- Put tuning values in `constants.py`, and level and asteroid rules in `levels.py`.
- All text uses the bundled Audiowide font (`Assets.font_path`), not system fonts.
- To add a sound, put an OGG in `src/assets/sound`, list it in `SOUND_VOLUMES` and credit it in `CREDITS.md`. Only public domain (CC0) sounds are used so far.
- To add a ship, add it to `tools/generate_ships.py` and `SHIP_NAMES`.
- The game's name is `GAME_TITLE` in constants, and `--title` in the web build commands.
- Keep game rules separate from rendering where practical, which would ease a later port (issue #7).

## Workflow

- The default branch is `dev1`.
- Work is tracked in GitHub issues, labelled by type (`bug`, `enhancement`) and `area: *`.
- CI (`.github/workflows/test.yml`) runs Ruff and all tests on pull requests. Dependabot opens update PRs.
- Third-party actions are pinned to a commit SHA with the version in a comment (`tests/test_workflows.py` checks this). Dependabot updates both together.
- `dev1` is protected: Ruff, the unit tests and the web smoke test must pass before a merge.
- Releases are tagged `vX.Y.Z`; the steps are at the top of `CHANGELOG.md`. Add user-visible changes to its Unreleased section as you go.
- Deployment to GitHub Pages is the manually triggered `.github/workflows/pygbag.yml`, which publishes to `gh-pages`.
- The repository is public. Only add assets whose license allows redistribution (issue #6).
