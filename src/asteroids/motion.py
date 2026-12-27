"""Whether the player asked their system for less movement. No pygame."""

import sys


def prefers_reduced_motion() -> bool:
    """True in a browser whose "reduce motion" setting is on. Desktop pygame cannot ask, so False."""
    if sys.platform != "emscripten":
        return False
    try:
        import platform

        return bool(platform.window.matchMedia("(prefers-reduced-motion: reduce)").matches)
    except Exception:  # No such window object: leave the motion on.
        return False
