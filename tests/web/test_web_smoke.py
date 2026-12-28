"""Build the web version and play it in a headless browser.

Needs network access (pygbag loads its runtime from a CDN). Run with:
    uv run --group web pytest -m web
"""

import functools
import http.server
import json
import socket
import subprocess
import sys
import threading
import time
import urllib.request

import pygame
import pytest
from conftest import ROOT, SITE, read_head

from asteroids.constants import HEIGHT, WIDTH
from asteroids.scores import STORAGE_KEY
from asteroids.settings import SETTINGS_KEY
from asteroids.touch import Action, layout

sync_api = pytest.importorskip("playwright.sync_api")
axe = pytest.importorskip("axe_playwright_python.sync_playwright")
pytestmark = pytest.mark.web


class QuietHandler(http.server.SimpleHTTPRequestHandler):
    def log_message(self, format, *args):
        pass


@pytest.fixture(scope="module")
def site():
    command = [sys.executable, "-m", "pygbag", "--title", "Asteroids"]
    command += ["--template", "web/index.tmpl", "--icon", "web/favicon.png"]
    subprocess.run(command + ["--build", "src/main.py"], cwd=ROOT, check=True, capture_output=True)
    handler = functools.partial(QuietHandler, directory=str(ROOT / "src" / "build" / "web"))
    server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), handler)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    yield f"http://127.0.0.1:{server.server_port}/"
    server.shutdown()


def near_white_pixels(page, path, xs, ys):
    """Count near-white pixels, sampling every other one, in part of the screen."""
    page.screenshot(path=path)
    image = pygame.image.load(str(path))
    return sum(min(image.get_at((x, y))[:3]) > 200 for x in xs[::2] for y in ys[::2])


def wait_until(page, condition, seconds, action=None):
    deadline = time.monotonic() + seconds
    while time.monotonic() < deadline:
        if condition():
            return True
        if action:
            action()
        page.wait_for_timeout(250)
    return False


def test_built_page_serves_its_icons_and_link_preview(site):
    """Nothing the page declares may be missing from the build, or the tab shows a blank icon."""
    head = read_head(ROOT / "src" / "build" / "web" / "index.html")
    icons = [link["href"] for link in head.links if "icon" in link.get("rel", "")]
    assert len(icons) == 3
    paths = [*icons, head.meta["og:image"].removeprefix(SITE)]
    for path in paths:
        with urllib.request.urlopen(site + path) as response:
            assert response.status == 200, path
            assert len(response.read()) > 100, path


def test_web_build_starts_and_keeps_running(site, tmp_path):
    shot = tmp_path / "screen.png"
    with sync_api.sync_playwright() as playwright:
        browser = playwright.chromium.launch()
        page = browser.new_page(viewport={"width": WIDTH, "height": HEIGHT})
        saved = json.dumps([{"score": 88888, "date": "2000-01-01", "initials": "WWW", "level": 9}])
        page.add_init_script(f"localStorage.setItem({STORAGE_KEY!r}, {saved!r})")
        page.goto(site)
        title = page.locator("#game-title")
        assert page.title() == "Asteroids"
        assert title.count() == 1, "the custom page template wasn't used"

        def splash_showing():
            return near_white_pixels(page, shot, range(220, 580), range(175, 225)) > 250

        def click_corner():
            page.mouse.click(10, 10, delay=200)

        def click_splash():
            page.mouse.click(WIDTH // 2, HEIGHT // 2, delay=200)

        # A click unlocks audio. It must miss the splash, or it could start the game unseen.
        # The page's own loading title must go first: it sits where the splash title does.
        assert wait_until(page, title.is_hidden, 45, click_corner), "the game never loaded"
        assert wait_until(page, splash_showing, 5), "the splash screen never appeared"
        # The saved score is listed under the splash screen.
        assert near_white_pixels(page, shot, range(250, 550), range(465, 530)) > 100
        assert wait_until(page, lambda: not splash_showing(), 15, click_splash), (
            "clicking the splash screen did not start the game"
        )

        for key in ("ArrowLeft", "ArrowUp", "Space"):
            page.keyboard.press(key, delay=200)
        # Long enough for asteroids to spawn.
        page.wait_for_timeout(2500)

        page.keyboard.press("p", delay=200)
        page.wait_for_timeout(500)
        paused = page.screenshot()
        page.wait_for_timeout(500)
        assert page.screenshot() == paused, "pausing did not freeze the game"

        page.keyboard.press("p", delay=200)
        page.wait_for_timeout(500)
        assert page.screenshot() != paused, "the game loop stopped"

        page.evaluate("window.dispatchEvent(new FocusEvent('blur'))")
        page.wait_for_timeout(500)
        left = page.screenshot()
        page.wait_for_timeout(500)
        assert page.screenshot() == left, "leaving the window did not pause the game"

        # pygame renames the page to its window caption once the game runs.
        assert page.title() == "Asteroids"

        # A large window must not stretch the art past the limit set in the page template.
        page.set_viewport_size({"width": 1920, "height": 1080})
        page.wait_for_timeout(500)
        box = page.locator("#canvas").bounding_box()
        assert box is not None
        assert (box["width"], box["height"]) == (960, 720)
        browser.close()


def button(action):
    return next(b for b in layout() if b.action is action)


class PhoneScreen:
    """A phone held sideways, driven with real touches that can overlap."""

    def __init__(self, page, cdp):
        self.page, self.cdp = page, cdp
        self.box = page.locator("#canvas").bounding_box()
        assert self.box is not None
        self.scale = self.box["width"] / WIDTH

    def point(self, game_pos):
        return (self.box["x"] + game_pos[0] * self.scale, self.box["y"] + game_pos[1] * self.scale)

    def touch(self, kind, fingers):
        """fingers: {finger id: position in game pixels}"""
        points = [{"x": x, "y": y, "id": i} for i, g in fingers.items() for x, y in [self.point(g)]]
        self.cdp.send("Input.dispatchTouchEvent", {"type": kind, "touchPoints": points})

    def tap(self, game_pos):
        self.touch("touchStart", {7: game_pos})
        self.page.wait_for_timeout(80)
        self.touch("touchEnd", {})
        self.page.wait_for_timeout(120)

    def brightness(self, image, action):
        """How bright a button looks in a screenshot, sampled on its upper rim."""
        b = button(action)
        x, y = self.point((b.center[0], b.center[1] - b.radius * 0.8))
        rect = pygame.Rect(0, 0, 16 * self.scale, 10 * self.scale)
        rect.center = (round(x - self.box["x"]), round(y - self.box["y"]))
        return sum(pygame.transform.average_color(image, rect)[:3])

    def look(self, path):
        self.page.screenshot(path=path, clip=self.box)
        return pygame.image.load(str(path))


def test_touch_controls_work_in_a_phone_browser(site, tmp_path):
    """Several real fingers at once, on the real build: the buttons answer, and pausing with the
    button is not undone when the finger lifts."""
    with sync_api.sync_playwright() as playwright:
        browser = playwright.chromium.launch()
        context = browser.new_context(
            viewport={"width": 844, "height": 390}, has_touch=True, is_mobile=True
        )
        page = context.new_page()
        page.goto(site)
        assert page.evaluate("matchMedia('(pointer: coarse)').matches"), (
            "not seen as a touch device"
        )

        def tap_corner():
            page.touchscreen.tap(5, 5)

        assert wait_until(page, page.locator("#game-title").is_hidden, 45, tap_corner)
        phone = PhoneScreen(page, context.new_cdp_session(page))
        page.wait_for_timeout(1500)

        # Tap the splash screen: the game starts, and shows its buttons.
        phone.tap((WIDTH // 2, HEIGHT // 2 - 80))
        page.wait_for_timeout(300)
        before = phone.look(tmp_path / "before.png")

        # Turn left and thrust at once: two fingers down together. This happens during the
        # level banner, while there are no asteroids to pass behind the buttons.
        phone.touch(
            "touchStart",
            {1: button(Action.LEFT).center, 2: button(Action.THRUST).center},
        )
        page.wait_for_timeout(250)
        held = phone.look(tmp_path / "held.png")
        phone.touch("touchEnd", {})

        def lit(action):
            return phone.brightness(held, action) - phone.brightness(before, action)

        assert lit(Action.LEFT) > 60, "the left button did not light up"
        assert lit(Action.THRUST) > 60, "the thrust button did not light up with it"
        assert lit(Action.RIGHT) < 40, "a button nobody touched changed"
        assert lit(Action.FIRE) < 40, "a button nobody touched changed"
        page.wait_for_timeout(300)

        # Pause with the on-screen button. Lifting the finger sends a click as well, which
        # must not resume the game.
        phone.tap(button(Action.PAUSE).center)
        page.wait_for_timeout(500)
        paused = phone.look(tmp_path / "paused1.png")
        page.wait_for_timeout(700)
        assert pygame.image.tobytes(phone.look(tmp_path / "paused2.png"), "RGB") == (
            pygame.image.tobytes(paused, "RGB")
        ), "the game was running after the pause button was tapped"

        # Tap anywhere else to resume.
        phone.tap((WIDTH // 2, 520))
        page.wait_for_timeout(500)
        after = phone.look(tmp_path / "resumed1.png")
        page.wait_for_timeout(500)
        assert pygame.image.tobytes(phone.look(tmp_path / "resumed2.png"), "RGB") != (
            pygame.image.tobytes(after, "RGB")
        ), "tapping the paused game did not resume it"
        browser.close()


# pygbag puts a measuring element far off the screen to size its text. It isn't ours to change.
AXE_CONTEXT = {"exclude": [["div[style*='-50000px']"]]}


def accessibility_problems(page):
    results = axe.Axe().run(page, context=AXE_CONTEXT)
    return [
        f"[{v['impact']}] {v['id']}: {v['help']} -> {[n['html'][:80] for n in v['nodes']]}"
        for v in results.response["violations"]
    ]


def test_page_has_no_accessibility_problems_and_the_game_takes_keyboard_focus(site):
    """An automated scan while loading and while running, then the keyboard. It cannot replace a
    pass with a screen reader, which needs a person."""
    with sync_api.sync_playwright() as playwright:
        browser = playwright.chromium.launch()
        page = browser.new_page(viewport={"width": 1280, "height": 800})
        page.goto(site)
        page.locator("#game-title").wait_for(state="visible")
        assert accessibility_problems(page) == [], "while loading"

        def click_corner():
            page.mouse.click(10, 10, delay=200)

        assert wait_until(page, page.locator("#game-title").is_hidden, 45, click_corner)
        page.wait_for_timeout(1000)
        assert accessibility_problems(page) == [], "while running"

        # Tab must reach the game and, on the next press, leave it again.
        page.keyboard.press("Tab")
        assert page.evaluate("document.activeElement.id") == "canvas", "Tab did not reach the game"
        page.keyboard.press("Tab")
        assert page.evaluate("document.activeElement.id") != "canvas", (
            "the game traps keyboard focus"
        )
        browser.close()


RUNTIME_CACHE = "asteroids-runtime-v1"
# Every file the page took from pygbag's CDN must be stored, not just the big ones: a small one left
# out (the sound check, for example) stops the game from starting offline.
# browserfs.min.js is skipped because pygbag's template asks for a wrong address (a 404, online too).
RUNTIME_FILES_STORED = """(async () => {
    const cache = await caches.open("CACHE");
    const stored = (await cache.keys()).map((request) => request.url);
    const wanted = performance.getEntriesByType("resource").map((e) => e.name)
        .filter((n) => new URL(n).hostname === "pygame-web.github.io" && !n.includes("browserfs"));
    return wanted.length > 10 && wanted.every((n) => stored.includes(n))
        && ["main.wasm", "main.data", ".whl"].every((part) => stored.some((n) => n.includes(part)));
})()""".replace("CACHE", RUNTIME_CACHE)


def free_port():
    with socket.socket() as probe:
        probe.bind(("127.0.0.1", 0))
        return probe.getsockname()[1]


def test_the_game_starts_with_no_network_after_one_visit(site, tmp_path):
    """Visit once online, close the browser, stop the server and break name lookups, then open the
    same browser profile again: the page, the game and pygbag's runtime must all come from the
    service worker's caches."""
    port = free_port()
    url = f"http://127.0.0.1:{port}/"
    profile = str(tmp_path / "profile")
    shot = tmp_path / "offline.png"

    def start_when_ready(page):
        def click_corner():
            page.mouse.click(10, 10, delay=200)

        assert wait_until(page, page.locator("#game-title").is_hidden, 60, click_corner), (
            "the game never loaded"
        )

    with sync_api.sync_playwright() as playwright:
        handler = functools.partial(QuietHandler, directory=str(ROOT / "src" / "build" / "web"))
        server = http.server.ThreadingHTTPServer(("127.0.0.1", port), handler)
        threading.Thread(target=server.serve_forever, daemon=True).start()
        online = playwright.chromium.launch_persistent_context(
            profile, viewport={"width": WIDTH, "height": HEIGHT}
        )
        page = online.pages[0]
        page.goto(url)
        start_when_ready(page)
        page.evaluate("navigator.serviceWorker.ready.then(() => true)")
        assert wait_until(page, lambda: page.evaluate(RUNTIME_FILES_STORED), 90), (
            "the runtime was not stored for offline use"
        )
        online.close()
        server.shutdown()
        server.server_close()

        # No server for the game's own files, and no name lookup for the runtime's host.
        offline = playwright.chromium.launch_persistent_context(
            profile,
            viewport={"width": WIDTH, "height": HEIGHT},
            args=["--host-resolver-rules=MAP * ~NOTFOUND, EXCLUDE 127.0.0.1"],
        )
        page = offline.pages[0]
        problems = []
        page.on("pageerror", lambda error: problems.append(str(error)))
        page.on("console", lambda m: problems.append(m.text) if "Traceback" in m.text else None)
        page.goto(url)
        start_when_ready(page)
        assert wait_until(
            page, lambda: near_white_pixels(page, shot, range(220, 580), range(175, 225)) > 250, 15
        ), "the splash screen never appeared offline"
        assert problems == []
        # pygbag checks that sound may play by asking for part of a file; with no answer it waits
        # for a "user action" forever. Ranges must come from the stored copy (not the browser's own
        # HTTP cache, which can answer a plain visit and hide the problem).
        reply = page.evaluate(
            """(async () => {
                const entry = performance.getEntriesByType("resource")
                    .find((e) => e.name.endsWith("/empty.ogg"));
                if (!entry) return null;
                const r = await fetch(entry.name, { headers: { Range: "bytes=0-9" }, cache: "no-store" });
                return [r.status, (await r.arrayBuffer()).byteLength];
            })()"""
        )
        assert reply == [206, 10], f"a byte range was not answered offline: {reply}"
        offline.close()


def test_settings_are_loaded_from_and_saved_to_the_browser(site, tmp_path):
    """The saved mute shows on the title screen; the settings screen changes it and saves."""
    shot = tmp_path / "screen.png"
    with sync_api.sync_playwright() as playwright:
        browser = playwright.chromium.launch()
        page = browser.new_page(viewport={"width": WIDTH, "height": HEIGHT})
        saved = json.dumps({"muted": True, "music": 7, "effects": 10})
        page.add_init_script(f"localStorage.setItem({SETTINGS_KEY!r}, {saved!r})")
        page.goto(site)

        def click_corner():
            page.mouse.click(10, 10, delay=200)

        assert wait_until(page, page.locator("#game-title").is_hidden, 45, click_corner), (
            "the game never loaded"
        )

        def sound_off_showing():
            # "Sound off (M)" sits in the bottom right corner while muted.
            return near_white_pixels(page, shot, range(660, 780), range(570, 594)) > 40

        assert wait_until(page, sound_off_showing, 10), "the saved mute was not loaded"

        for key in ("s", "ArrowRight", "ArrowDown", "ArrowLeft", "ArrowLeft"):
            page.keyboard.press(key, delay=150)
        page.keyboard.press("Escape", delay=150)
        stored = json.loads(page.evaluate(f"localStorage.getItem({SETTINGS_KEY!r})"))
        # What was set, and the controller options at their defaults.
        assert {k: stored[k] for k in ("muted", "music", "effects", "language")} == {
            "muted": False,
            "music": 5,
            "effects": 10,
            "language": "auto",
        }, stored
        assert (stored["stick"], stored["turn"]) == ("aim", 5), stored
        assert stored["bindings"]["PAUSE"] == ["START"], stored
        assert wait_until(page, lambda: not sound_off_showing(), 5), "unmuting did not show"
        browser.close()


def prompt_strip(page, path):
    """The title prompt's row, as pixels (the background scrolls, so it is compared in a band)."""
    page.screenshot(path=path)
    image = pygame.image.load(str(path))
    y = HEIGHT // 2 + 100
    return [tuple(image.get_at((x, y)))[:3] for x in range(WIDTH // 2 - 150, WIDTH // 2 + 150, 3)]


def load_game(page, site):
    page.goto(site)

    def click_corner():
        page.mouse.click(10, 10, delay=200)

    assert wait_until(page, page.locator("#game-title").is_hidden, 45, click_corner), (
        "the game never loaded"
    )


@pytest.mark.parametrize("reduce", [True, False])
def test_the_game_holds_still_when_the_system_asks_for_less_motion(site, tmp_path, reduce):
    """The title prompt breathes. With "reduce motion" on it must not, and without it it must,
    or this test would pass whatever the setting did."""
    with sync_api.sync_playwright() as playwright:
        browser = playwright.chromium.launch()
        page = browser.new_page(viewport={"width": WIDTH, "height": HEIGHT})
        page.emulate_media(reduced_motion="reduce" if reduce else "no-preference")
        load_game(page, site)
        page.wait_for_timeout(500)
        # The prompt's brightness over about 3 seconds: a breath takes 2 seconds.
        brightest = set()
        for _ in range(8):
            strip = prompt_strip(page, tmp_path / "strip.png")
            brightest.add(max(sum(pixel) for pixel in strip))
            page.wait_for_timeout(400)
        assert (len(brightest) == 1) is reduce, brightest
        browser.close()


@pytest.mark.parametrize(
    ("emulation", "check"),
    [
        ({"forced_colors": "active"}, "forced"),
        ({"contrast": "more"}, "contrast"),
    ],
)
def test_the_loading_screen_follows_forced_colors_and_more_contrast(site, emulation, check):
    with sync_api.sync_playwright() as playwright:
        browser = playwright.chromium.launch()
        page = browser.new_page(viewport={"width": WIDTH, "height": HEIGHT})
        page.emulate_media(**emulation)
        page.goto(site)
        page.wait_for_selector("#infobox", state="attached")
        style = page.evaluate(
            """() => {
                const s = getComputedStyle(document.getElementById("infobox"));
                return { width: s.borderTopWidth, text: s.color, back: s.backgroundColor,
                         scheme: getComputedStyle(document.documentElement).colorScheme };
            }"""
        )
        # Both rules thicken the border, so a 2px border shows the rule is in force.
        assert style["width"] == "2px", style
        assert style["text"] != style["back"], style
        if check != "forced":  # The browser sets its own scheme while colors are forced.
            assert style["scheme"] == "dark", style
        browser.close()


@pytest.mark.parametrize(
    ("locale", "language"), [("de-DE", "de"), ("pt-BR", "pt"), ("ja-JP", "en")]
)
def test_the_game_speaks_the_browsers_language_or_english(site, tmp_path, locale, language):
    """The title prompt's width tells the languages apart: each is a different length."""
    from asteroids.assets import ASSET_DIR
    from asteroids.i18n import t

    pygame.font.init()
    font = pygame.font.Font(ASSET_DIR / "fonts" / "Audiowide-Regular.ttf", 22)
    widths = {code: font.size(t(code, "title.start"))[0] for code in ("en", "es", "fr", "de", "pt")}
    shot = tmp_path / "title.png"
    with sync_api.sync_playwright() as playwright:
        browser = playwright.chromium.launch()
        page = browser.new_page(viewport={"width": WIDTH, "height": HEIGHT}, locale=locale)
        load_game(page, site)
        page.wait_for_timeout(500)
        page.screenshot(path=shot)
        image = pygame.image.load(str(shot))
        y = HEIGHT // 2 + 100
        lit = [
            x
            for x in range(WIDTH // 2 - 190, WIDTH // 2 + 190)
            for dy in (-4, 0, 4)
            if min(image.get_at((x, y + dy))[:3]) > 110
        ]
        measured = max(lit) - min(lit)
        nearest = min(widths, key=lambda code: abs(widths[code] - measured))
        assert nearest == language, (measured, widths)
        browser.close()


# A standard gamepad as a browser presents it, which only shows up once something is pressed.
FAKE_GAMEPAD = """
(() => {
  const pad = {
    id: 'Xbox 360 Controller (STANDARD GAMEPAD Vendor: 045e Product: 028e)',
    index: 0, connected: true, mapping: 'standard', timestamp: 1, axes: [0, 0, 0, 0],
    // 18, as Chrome reports an Xbox Wireless controller (measured): the standard 17 and Share.
    buttons: Array.from({length: 18}, () => ({pressed: false, touched: false, value: 0})),
  };
  let plugged = false;
  navigator.getGamepads = () => [plugged ? pad : null, null, null, null];
  window.plugInGamepad = () => {
    plugged = true;
    window.dispatchEvent(Object.assign(new Event('gamepadconnected'), {gamepad: pad}));
  };
  window.holdGamepadButton = (index, down) => {
    pad.buttons[index] = {pressed: down, touched: down, value: down ? 1 : 0};
    pad.timestamp += 1;
  };
})();
"""
JOY_DPAD_RIGHT, JOY_A = 15, 0


def strip_distance(first, second):
    return sum(a != b for a, b in zip(first, second, strict=True))


def test_a_gamepad_that_appears_after_the_game_loaded_is_noticed_and_used(site, tmp_path):
    """pygbag's pygame has no controller module, only joysticks (measured), so the game reads the
    browser's standard pad that way. The hints change when it is found and with each device."""
    shot = tmp_path / "pad.png"
    with sync_api.sync_playwright() as playwright:
        browser = playwright.chromium.launch()
        # Reduced motion holds the title prompt still, so its pixels can be compared.
        page = browser.new_page(
            viewport={"width": WIDTH, "height": HEIGHT}, reduced_motion="reduce"
        )
        page.add_init_script(FAKE_GAMEPAD)
        load_game(page, site)
        page.wait_for_timeout(1500)
        keys = prompt_strip(page, shot)

        page.evaluate("window.plugInGamepad()")
        found = wait_until(page, lambda: strip_distance(prompt_strip(page, shot), keys) > 20, 8)
        assert found, "the game never noticed the pad (its hint did not change)"
        pad_hint = prompt_strip(page, shot)

        page.keyboard.press("ArrowRight", delay=100)
        assert wait_until(page, lambda: strip_distance(prompt_strip(page, shot), keys) < 20, 5), (
            "using the keyboard did not bring the keyboard hints back"
        )

        page.evaluate(f"window.holdGamepadButton({JOY_DPAD_RIGHT}, true)")
        page.wait_for_timeout(200)
        page.evaluate(f"window.holdGamepadButton({JOY_DPAD_RIGHT}, false)")
        assert wait_until(
            page, lambda: strip_distance(prompt_strip(page, shot), pad_hint) < 20, 5
        ), "a pad button press did not bring the pad hints back"

        page.evaluate(f"window.holdGamepadButton({JOY_A}, true)")
        page.wait_for_timeout(200)
        page.evaluate(f"window.holdGamepadButton({JOY_A}, false)")
        assert wait_until(
            page, lambda: strip_distance(prompt_strip(page, shot), pad_hint) > 40, 5
        ), "A on the pad did not start the game"
        browser.close()


# Headless Chromium lets a page play sound after a moment with no click, so the loading screen
# would never wait. A real browser refuses until the visitor has clicked, tapped or pressed a key
# (and never counts a controller), which this imitates.
BLOCK_AUTOPLAY = """
(() => {
  const play = HTMLMediaElement.prototype.play;
  let activated = false;
  for (const kind of ["pointerdown", "keydown", "touchend"]) {
    window.addEventListener(kind, () => { activated = true; }, true);
  }
  HTMLMediaElement.prototype.play = function () {
    if (!activated) return Promise.reject(new DOMException("blocked", "NotAllowedError"));
    return play.call(this);
  };
})();
"""


def test_a_controller_press_starts_the_game_from_the_loading_screen(site, tmp_path):
    """The loader waits for a click, tap or key press. A controller press now does it, with no
    click at all: it asks the browser properly and, if refused, starts the game anyway."""
    errors = []
    with sync_api.sync_playwright() as playwright:
        browser = playwright.chromium.launch()
        page = browser.new_page(viewport={"width": WIDTH, "height": HEIGHT})
        page.on("pageerror", lambda error: errors.append(str(error)))
        page.add_init_script(BLOCK_AUTOPLAY)
        page.add_init_script(FAKE_GAMEPAD)
        page.goto(site)
        infobox = page.locator("#infobox")
        assert wait_until(page, lambda: "play" in infobox.inner_text().lower(), 60), (
            "the loading screen never asked for a click"
        )
        assert infobox.inner_text() == "Click or tap to play", "no pad yet: the usual words"

        page.evaluate("window.plugInGamepad()")
        assert wait_until(page, lambda: "press a button" in infobox.inner_text(), 10), (
            "the prompt did not mention the controller once there was one"
        )
        assert page.locator("#game-title").is_visible(), "still on the loading screen"

        page.evaluate(f"window.holdGamepadButton({JOY_A}, true)")
        page.wait_for_timeout(300)
        page.evaluate(f"window.holdGamepadButton({JOY_A}, false)")
        assert wait_until(page, page.locator("#game-title").is_hidden, 45), (
            "a controller press did not start the game"
        )
        # The browser refused, as a real one does, and the game started anyway.
        assert page.evaluate("window.padStart") == "forced", "a controller is never real activation"
        browser.close()
    assert not errors, errors
