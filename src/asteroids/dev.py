"""
Developer mode, for trying levels without playing up to them.

Desktop:  uv run python src/main.py --level 4    (or --dev to start at level 1)
Web:      add ?level=4 (or ?dev) to the page address

Scores are not saved in developer mode.

--touch (or ?touch) shows the touch controls without waiting for a touch. It is not developer
mode, so scores are still saved. In the game, T turns them on and off.

--padinfo (or ?padinfo) prints what the game sees of game controllers along the bottom of the screen,
for working out why a pad is not found. It is not developer mode either.
"""

import argparse
import sys
from dataclasses import dataclass
from urllib.parse import parse_qs

MAX_START_LEVEL = 99


def clamp_level(number: int) -> int:
    return max(1, min(MAX_START_LEVEL, number))


@dataclass
class DevOptions:
    enabled: bool = False
    start_level: int = 1
    touch: bool = False
    padinfo: bool = False


def from_args(args: list[str]) -> DevOptions:
    parser = argparse.ArgumentParser(description="An Asteroids-style arcade game.")
    parser.add_argument("--dev", action="store_true", help="developer mode")
    parser.add_argument("--level", type=int, help="start at this level (implies --dev)")
    parser.add_argument("--touch", action="store_true", help="show the touch controls")
    parser.add_argument("--padinfo", action="store_true", help="show what the game sees of pads")
    options = parser.parse_args(args)
    if options.level is None:
        return DevOptions(enabled=options.dev, touch=options.touch, padinfo=options.padinfo)
    return DevOptions(
        enabled=True,
        start_level=clamp_level(options.level),
        touch=options.touch,
        padinfo=options.padinfo,
    )


def from_query(query: str) -> DevOptions:
    """Read options from the page address. Anything unrecognised is ignored."""
    values = parse_qs(query.removeprefix("?"), keep_blank_values=True)
    touch = "touch" in values
    padinfo = "padinfo" in values
    if "level" not in values:
        return DevOptions(enabled="dev" in values, touch=touch, padinfo=padinfo)
    try:
        number = int(values["level"][0])
    except ValueError:
        number = 1
    return DevOptions(enabled=True, start_level=clamp_level(number), touch=touch, padinfo=padinfo)


def load_options() -> DevOptions:
    if sys.platform == "emscripten":
        import platform

        return from_query(str(platform.window.location.search))
    return from_args(sys.argv[1:])
