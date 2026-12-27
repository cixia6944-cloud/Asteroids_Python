"""Installable and offline: the manifest, its icons, and what the service worker stores."""

import json
import re

import pygame
import pytest
from conftest import ROOT, read_head

STATIC = ROOT / "src" / "static"
TEMPLATE = ROOT / "web" / "index.tmpl"
# What pygbag itself puts in the build.
MADE_BY_PYGBAG = {"./", "index.html", "src.tar.gz"}
SOURCES = [STATIC, ROOT / "web"]


@pytest.fixture(scope="module")
def manifest():
    return json.loads((STATIC / "manifest.webmanifest").read_text())


def test_the_manifest_is_standalone_and_relative(manifest):
    assert manifest["display"] == "standalone"
    # Relative, so it works under /Asteroids_Python/ on GitHub Pages.
    assert manifest["start_url"] == "./"
    assert manifest["scope"] == "./"
    assert manifest["name"] and manifest["short_name"]
    for icon in manifest["icons"]:
        assert not icon["src"].startswith(("/", "http")), icon["src"]


def test_every_manifest_icon_exists_at_the_size_it_claims(manifest):
    for icon in manifest["icons"]:
        image = pygame.image.load(str(STATIC / icon["src"]))
        width, height = icon["sizes"].split("x")
        assert image.get_size() == (int(width), int(height)), icon["src"]


def test_there_are_icons_of_each_kind_the_installer_wants(manifest):
    kinds = {(icon["sizes"], icon["purpose"]) for icon in manifest["icons"]}
    assert ("192x192", "any") in kinds
    assert ("512x512", "any") in kinds
    assert ("512x512", "maskable") in kinds


def test_the_maskable_icon_fills_its_square_and_keeps_the_picture_in_the_middle(manifest):
    name = next(i["src"] for i in manifest["icons"] if i["purpose"] == "maskable")
    image = pygame.image.load(str(STATIC / name))
    size = image.get_width()
    corners = [(0, 0), (size - 1, 0), (0, size - 1), (size - 1, size - 1)]
    assert all(image.get_at(corner).a == 255 for corner in corners), "a phone cuts the corners off"
    # The art must stay inside the middle 80%, the part every mask keeps.
    margin = int(size * 0.1)
    background = image.get_at((0, 0))
    outer = [
        (x, y)
        for x in range(size)
        for y in range(size)
        if not margin <= x < size - margin or not margin <= y < size - margin
    ]
    assert all(image.get_at(point) == background for point in outer[::97])


def test_the_page_links_the_manifest_and_registers_the_worker():
    head = read_head(TEMPLATE)
    assert [link["href"] for link in head.links if link.get("rel") == "manifest"] == [
        "manifest.webmanifest"
    ]
    text = TEMPLATE.read_text()
    assert 'register("sw.js")' in text
    assert (STATIC / "sw.js").is_file()


def worker_shell():
    text = (STATIC / "sw.js").read_text()
    block = re.search(r"const SHELL = \[(.*?)\];", text, re.DOTALL)
    assert block, "the worker's file list was not found"
    return re.findall(r'"([^"]+)"', block.group(1))


def test_every_file_the_worker_stores_is_made_by_the_build():
    """cache.addAll fails the whole install if one file is missing, and then nothing works offline."""
    names = worker_shell()
    assert len(names) > 5
    missing = [
        name
        for name in names
        if name not in MADE_BY_PYGBAG and not any((folder / name).is_file() for folder in SOURCES)
    ]
    assert not missing, f"sw.js lists files the build does not make: {missing}"


def test_the_worker_keeps_the_manifest_and_icons_for_offline_use(manifest):
    names = set(worker_shell())
    assert "manifest.webmanifest" in names
    assert {icon["src"] for icon in manifest["icons"]} <= names


def test_the_template_has_no_stray_placeholders():
    """It is a template, so braces in the page's own script could be taken for placeholders. Only
    the original {{cookiecutter...}} values and its `if cookiecutter...` blocks may remain."""
    text = TEMPLATE.read_text()
    for match in re.finditer(r"\{\{(.*?)\}\}", text):
        assert match.group(1).strip().startswith("cookiecutter."), match.group(0)
    for match in re.finditer(r"\{%-?\s*(.*?)\s*-?%\}", text):
        assert match.group(1).startswith(("if cookiecutter.", "endif")), match.group(0)


def test_cache_names_in_the_worker_and_the_browser_test_agree():
    version = re.search(r'const CACHE_VERSION = "(\w+)"', (STATIC / "sw.js").read_text())
    assert version
    smoke = (ROOT / "tests" / "web" / "test_web_smoke.py").read_text()
    assert f"asteroids-runtime-{version.group(1)}" in smoke
