# Contributing

Thanks for wanting to help. This is a small hobby game, so the process is light.

## Set up
You need [uv](https://docs.astral.sh/uv/getting-started/installation/).

```sh
git clone https://github.com/deuvarney/Asteroids_Python.git
cd Asteroids_Python
uv sync
uv run python src/main.py      # play
uv run pytest                  # tests, headless
```

The [README](README.md) explains how the game is built, and [AGENTS.md](AGENTS.md) lists the conventions and the details that are easy to break (the web build in particular). It is written for coding agents but is just as useful to people.

## Before you open a pull request
1. Branch from `dev1`, which is the default branch.
2. Keep one concern per pull request. Small ones are reviewed and merged faster.
3. Run the checks CI will run:
   ```sh
   uv run ruff check . && uv run ruff format --check .
   uv run ty check
   uv run pytest
   ```
   If you changed the main loop, the page template or used a pygame feature for the first time, also run the browser test (`uv run --group web pytest -m web`, after `uv run --group web playwright install chromium`).
4. Add a test for what you change. A test for a bug should fail without the fix.
5. Say in the description what changed and why, and how you checked it.

CI must pass before a pull request can be merged.

## Translations
The game speaks English, Spanish, French, German and Portuguese. The words are in `src/asteroids/i18n.py`, one table per language. The non-English ones were written by an AI and have **not** been checked by a native speaker, so corrections are very welcome: change the text in that file and open a pull request (or an issue naming the string and a better wording). Keep each string about as short as the English one: a test measures every string in every language against the space it is drawn in, and fails with the string and the width if one is too long.

Only Latin-script languages are possible for now because the bundled font, Audiowide, has no other letters. To add a language, copy the English table, translate it, and add the language to `LANGUAGES` and `NAMES`; the tests tell you what is missing.

## Assets
The repository is public, so only add images, sounds and fonts whose license allows redistribution. Credit them in the README or `src/assets/sound/CREDITS.md`. Public domain (CC0) is the simplest. If you are not sure about a license, ask first in an issue.

## Reporting bugs and suggesting ideas
Use the [issue templates](https://github.com/deuvarney/Asteroids_Python/issues/new/choose). For a security problem, see [SECURITY.md](SECURITY.md) instead.
