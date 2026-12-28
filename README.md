# Asteroids Game
A Python implementation of the classic Asteroids game, built with pygame.

[![Tests](https://github.com/deuvarney/Asteroids_Python/actions/workflows/test.yml/badge.svg?branch=dev1)](https://github.com/deuvarney/Asteroids_Python/actions/workflows/test.yml)

[Play it in your browser](https://deuvarney.github.io/Asteroids_Python)

<img src="docs/screenshot-title.jpg" width="49%" alt="The title screen, where you choose a ship"> <img src="docs/screenshot-play.jpg" width="49%" alt="Level 1, with the ship among drifting asteroids">

## Features
* A ship that rotates, thrusts and drifts, in [six designs](docs/ships.png)
* Levels with more and faster asteroids as you go
* From level 4, asteroids that break into smaller, quicker pieces
* A brief moment of safety after you're hit, and an extra life every 5,000 points
* A recharging shield from level 2
* A high score table, saved on your computer or in your browser
* Touch controls for phones and tablets
* Game controller support (an Xbox, PlayStation or Switch pad) with buttons you can change
* Follows the system's reduced motion, contrast and forced colors settings in the browser
* Installable from the browser, and playable offline after one visit
* Music and sound effects, with volume settings that are remembered
* English, Spanish, French, German and Portuguese, chosen from your browser or system language (or in Settings). The translations were written by an AI and have not been reviewed by native speakers; [corrections are welcome](CONTRIBUTING.md#translations). The loading screen and the page's own messages are English only

Planned work is tracked in the [issues](https://github.com/deuvarney/Asteroids_Python/issues). Want to help? See [CONTRIBUTING.md](CONTRIBUTING.md).

## Controls
| Action | Input |
|---|---|
| Choose a ship (title screen) | Left / Right arrow |
| Start game | Enter, or click the splash screen |
| Rotate | Left / Right arrow |
| Thrust | Up arrow |
| Fire | Space |
| Shield (from level 2) | Hold Down arrow |
| Pause / resume | P or Esc (also pauses when you leave the window) |
| Quit to the title screen | Q while paused (the score is not saved) |
| Sound on / off | M (remembered) |
| Settings: sound on / off, music and effects volume, language | S on the title and pause screens, or click or tap Settings. Up / Down choose a row, Left / Right change it, Esc goes back |
| Enter initials for a high score | Letters or numbers, then Enter |
| Leave the game over screen | Click or Enter |

### Game controller
Plug in or pair an Xbox, PlayStation or Switch controller and the game notices it (the on-screen hints change to name its buttons). Names below are the Xbox ones; Back is the small button on the left (View).

| Action | Default button |
|---|---|
| Point the ship | Either stick: the ship faces the way the stick points, at once |
| Rotate | D-pad left / right |
| Thrust | Right trigger, or D-pad up |
| Shield (from level 2) | X, or left trigger |
| Fire | A, or right bumper |
| Pause / resume, and start the game | Start |
| Quit to the title screen (while paused) | Back |
| Settings | Y (on the title and pause screens) |
| Sound on / off | Press in the right stick |
| Menus | D-pad or left stick to move, A to choose, B to go back |
| Enter initials | D-pad up / down picks a letter, A adds it, B erases, Start saves |

B never pauses. In Settings, Controls you can also choose how a stick works: **Aim** (the default) or **Classic** (the left stick turns, thrusts with up and raises the shield with down, like the D-pad), and set the turn speed from 1 to 9 (5 is the default; each four steps doubles or halves the speed, so a half turn takes about a quarter of a second at 5). The ship takes the way a stick points a moment after you push it, and ignores the swing of a stick that is let go.

To change a button, open Settings, choose Controls, pick a slot (each control has two) and press the new button; X clears a slot. Every control keeps at least one button, and a button belongs to one control, so a button already in use is moved to the new one when that leaves the old one with another button, and refused when it would not. Reset to default puts it all back. This screen also works with the keyboard and mouse. The on-screen hints follow whichever of the keyboard and the controller you used last. Controllers work on the desktop and in the browser build. In the browser a pad only becomes visible to a page after you press a button on it, and then the game finds it within about a second. On the loading screen, press a button to start (a browser does not count a controller as the "click" it asks for before playing sound, so if it refuses, the game starts without sound until you next click, tap or press a key). The browser only exposes a "standard" layout pad (most Xbox, PlayStation and Switch pads are); that was checked with a simulated pad in Chromium, not yet with a real one in a browser.

### Touch controls
![The touch buttons: left and thrust held](docs/touch-controls.jpg)

On a phone or tablet, buttons appear on the screen once you start playing: left and right at the bottom left, thrust and fire at the bottom right, the shield above thrust (from level 2) and a pause button at the top. Use as many fingers at once as you need. Rolling a thumb from one button to the next works. Tap the arrows on the title screen to choose a ship, tap to resume when paused, and tap the Quit box to leave a run.

Turn the phone sideways: held upright, the game is a small strip. On a computer with a touch screen the buttons appear at your first touch. Press T to show or hide them, or add `?touch` to the page address (or `--touch` on the desktop) to show them from the start.

A new high score can't be typed on a touch screen yet, so a tap saves it with blank initials.

## How to play
Destroy every asteroid to clear a level. From level 4 large ones break into two medium ones, and from level 6 those break into two small ones.

| Destroying | Points |
|---|---|
| Large asteroid | 10 |
| Medium asteroid | 20 |
| Small asteroid | 40 |
| Clearing a level | 100 x level number |

You get an extra life every 5,000 points.

## How it works
The same code runs on the desktop and in the browser. Every frame the game reads input, works out how much time has passed and runs that many fixed steps of 1/60 of a second. Drawing happens once at the end, so the speed of the game never depends on the speed of the screen.

```mermaid
flowchart LR
    frame["Frame"] --> events["Read input"]
    events --> advance["advance()"]
    advance --> steps["update() x N<br/>(1/60 s each)"]
    steps --> draw["draw()"]
    draw --> yield["Yield to<br/>the browser"]
    yield --> frame
```

For the web, [pygbag](https://pygame-web.github.io/) packs `src/` and runs it in the browser with Python compiled to WebAssembly. A manually started workflow tests the code, builds it and publishes it to GitHub Pages. The browser runtime itself is loaded from pygbag's CDN, so the web version, and the web test in CI, need the internet (CI runs that test twice before failing).

```mermaid
flowchart LR
    src["src/ + web/index.tmpl"] --> pygbag["pygbag --build"]
    pygbag --> site["src/build/web"]
    site --> pages["gh-pages branch<br/>(GitHub Pages)"]
    tests["Ruff + tests +<br/>browser smoke test"] -. "must pass first" .-> pygbag
```

### Why it's built this way
* **Fixed steps, not frame time.** Movement, friction and timers are counted in steps, so the game plays the same on a 144 Hz monitor as on a slow phone, and tests can step it exactly.
* **Held keys are read every step.** Turning and thrust come from which keys are down now, not from key events, so a missed "key up" in the browser can't leave the ship spinning.
* **pygame-ce with pygbag.** One code base for the desktop and the web, with no server to run. The price is that parts of pygame are missing in the browser (for example `pygame.time.set_timer`), so the game avoids them.
* **uv.** The Python version and every dependency are pinned in `uv.lock`, so `uv run` works on a fresh clone and CI installs the same versions.
* **High scores stay on your device:** a file on the desktop and `localStorage` in the browser.
* **Only freely redistributable sounds.** The repository is public, so the sounds are public domain.

## Running locally
You need [uv](https://docs.astral.sh/uv/getting-started/installation/). It installs the right Python version and the dependencies into a local `.venv`.

```sh
git clone https://github.com/deuvarney/Asteroids_Python.git
cd Asteroids_Python
uv run python src/main.py
```

## Developer mode
To try a level without playing up to it:

```sh
uv run python src/main.py --level 4
```

On the web, add `?level=4` to the page address. (`--touch` and `?touch` only show the touch buttons, and `--padinfo` and `?padinfo` print what the game sees of game controllers along the bottom of the screen; neither is developer mode.) On the title screen Up and Down change the starting level. During play, N and B go to the next or previous level and I makes the ship invincible. Scores are not saved in this mode.

## Tests
```sh
uv run ruff check . && uv run ruff format --check .
uv run ty check                      # types
uv run pytest                        # unit and end-to-end tests
uv run --group web pytest -m web     # builds the web version and plays it in a headless browser
```

Before the first web test, install the browser with `uv run --group web playwright install chromium`.

## Web build and deployment
To build the browser version:

```sh
uv run python -m pygbag --title Asteroids --template web/index.tmpl --icon web/favicon.png --build src/main.py
```

The output is in `src/build/web`. To publish it to GitHub Pages, run the `pygbag_build` workflow from the Actions tab.

### Install and offline
The page has a web app manifest and a service worker (`src/static/sw.js`), so a browser can install it as an app. After one visit with the network on, the game starts without a connection: the worker keeps the page, the game files and, which is the part that is easy to miss, pygbag's runtime from its CDN (about 22 MB, the Python interpreter compiled to WebAssembly). The page and game files are fetched from the network first, so a new deploy reaches players the next time they are online. The browser test visits once, takes the network away and starts the game again.

## Credits
* Ship designs other than `classic` are original to this project, drawn by [tools/generate_ships.py](tools/generate_ships.py)
* Font: Audiowide, under the [SIL Open Font License](src/assets/fonts/Audiowide-OFL.txt)
* Other art by Kim Lathrop, free to reuse in non-commercial projects with credit
* Sounds and music by Kenney, rubberduck and yd, public domain (CC0): [sound credits](src/assets/sound/CREDITS.md)

## License
The source code is under the [MIT License](LICENSE). The art, font and sounds in `src/assets` are not covered by it and keep the terms listed under Credits. In particular, the art by Kim Lathrop is free for non-commercial use only, so check those terms before reusing the game as a whole.
