"""The web page's icons and link preview: what the template declares must exist."""

import re
from pathlib import Path

import pygame
import pytest
from conftest import ROOT, SITE, read_head

# pygbag copies these next to the page: --icon puts favicon.png there, and src/static the rest.
SOURCES = [ROOT / "src" / "static", ROOT / "web"]


def source_file(name):
    for folder in SOURCES:
        if (folder / name).is_file():
            return folder / name
    raise AssertionError(f"{name} is declared by the page but is not in {SOURCES}")


@pytest.fixture(scope="module")
def head():
    return read_head(ROOT / "web" / "index.tmpl")


def test_page_describes_itself_for_search_and_sharing(head):
    assert head.meta["description"]
    assert head.meta["og:title"] and head.meta["og:description"]
    assert head.meta["twitter:card"] == "summary_large_image"
    canonical = [link["href"] for link in head.links if link.get("rel") == "canonical"]
    assert canonical == [SITE]
    assert head.meta["og:url"] == SITE


def test_link_preview_is_absolute_and_the_declared_size(head):
    address = head.meta["og:image"]
    assert address.startswith(SITE)
    image = pygame.image.load(str(source_file(address.removeprefix(SITE))))
    assert image.get_size() == (int(head.meta["og:image:width"]), int(head.meta["og:image:height"]))
    assert head.meta["og:image:alt"]


def test_every_icon_exists(head):
    icons = [link for link in head.links if "icon" in link.get("rel", "")]
    assert {Path(link["href"]).name for link in icons} == {
        "favicon.ico",
        "favicon.png",
        "apple-touch-icon.png",
    }
    for link in icons:
        # A leading slash or a full address would ignore the /Asteroids_Python/ sub-path.
        assert "/" not in link["href"], f"{link['href']} must be relative to the page"
        assert source_file(link["href"]).stat().st_size > 0


def test_touch_icon_is_opaque_and_180_pixels(head):
    image = pygame.image.load(str(source_file("apple-touch-icon.png")))
    assert image.get_size() == (180, 180)
    assert all(image.get_at(point).a == 255 for point in [(0, 0), (179, 0), (0, 179), (179, 179)])


def test_ico_holds_the_sizes_browsers_ask_for():
    data = source_file("favicon.ico").read_bytes()
    count = int.from_bytes(data[4:6], "little")
    assert data[:4] == b"\x00\x00\x01\x00"
    assert sorted(data[6 + 16 * i] for i in range(count)) == [16, 32, 48]


def test_banner_has_no_template_placeholders():
    text = (ROOT / "web" / "index.tmpl").read_text()
    assert "cookiecutter.authors" not in text
    assert "cookiecutter.spdx" not in text


def test_page_has_one_viewport_and_describes_its_canvas():
    text = (ROOT / "web" / "index.tmpl").read_text()
    assert text.count('name="viewport"') == 1, "a second viewport tag can override the first"
    canvas = text[text.index('id="canvas"') :].split(">")[0]
    assert 'aria-label="Asteroids game"' in canvas
    assert 'aria-describedby="controls"' in canvas
    assert 'id="controls"' in text
    assert "<noscript>" in text


def test_page_has_a_main_landmark_a_heading_and_no_positive_tabindex():
    text = (ROOT / "web" / "index.tmpl").read_text()
    assert text.count("<main>") == 1 and text.count("</main>") == 1
    assert "<h1 " in text, "the heading must stay after the loading title goes away"
    assert 'id="game-title" aria-hidden="true"' in text
    # A positive tabindex jumps the focus order; 0 keeps the page's own order.
    assert not re.search(r"tabindex\s*=\s*[\"']?[1-9]", text, re.IGNORECASE)


def test_the_play_prompt_is_plain_text():
    """A symbol in this string showed up as "â ¶" on the live site, and the font has no such glyph."""
    text = (ROOT / "web" / "index.tmpl").read_text()
    prompts = re.findall(r'^\s*msg\s*=\s*"([^"]*)"', text, re.MULTILINE)
    assert prompts, "the play prompt moved: update this test"
    for prompt in prompts:
        assert prompt.isascii() and "\\u" not in prompt, prompt
