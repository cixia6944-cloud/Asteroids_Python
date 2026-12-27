"""
Draw the ship sprites: two 90x90 frames side by side (idle, thrusting), facing right.

    uv run python tools/generate_ships.py

Also writes the browser tab icon, the other site icons and the link preview image
(src/static), and a preview of every ship, docs/ships.png.
These designs are original to this project. classic.png is not generated here.
"""

import io
import math
import random
import struct
from pathlib import Path

import pygame

SIZE = 90
# Drawn large and scaled down, for smooth edges.
SCALE = 8
ROOT = Path(__file__).resolve().parent.parent
SHIPS = ROOT / "src" / "assets" / "images" / "ships"
FAVICON = ROOT / "web" / "favicon.png"
# Copied next to the web page by pygbag.
STATIC = ROOT / "src" / "static"
PREVIEW = ROOT / "docs" / "ships.png"
FONT = ROOT / "src" / "assets" / "fonts" / "Audiowide-Regular.ttf"

OUTLINE = (12, 16, 28)
HULL_DARK = (58, 68, 92)
HULL = (104, 118, 148)
HULL_LIGHT = (188, 202, 228)
CANOPY = (24, 120, 190)
CANOPY_SHINE = (196, 244, 255)

CYAN = (0, 224, 255)
LIME = (130, 240, 90)
RED = (255, 76, 96)
AMBER = (255, 176, 40)
VIOLET = (190, 120, 255)


def points(coordinates):
    return [(x * SCALE, y * SCALE) for x, y in coordinates]


def mirrored(top):
    """Complete an outline from its top half, which runs from nose to tail."""
    return top + [(x, SIZE - y) for x, y in reversed(top)]


def both_sides():
    """For parts drawn on each side: returns functions that place a top-half point."""
    return (lambda x, y: (x, y)), (lambda x, y: (x, SIZE - y))


def polygon(surface, color, coordinates, outline=OUTLINE):
    pygame.draw.polygon(surface, color, points(coordinates))
    if outline:
        pygame.draw.polygon(surface, outline, points(coordinates), width=int(1.3 * SCALE))


def line(surface, color, start, end, width):
    pygame.draw.line(surface, color, *points([start, end]), width=int(width * SCALE))


def ellipse(surface, color, x, y, width, height):
    pygame.draw.ellipse(surface, color, (x * SCALE, y * SCALE, width * SCALE, height * SCALE))


def canopy(surface, x, width, height=10, color=CANOPY):
    ellipse(surface, OUTLINE, x, 45 - height / 2, width, height)
    ellipse(surface, color, x + 1, 46 - height / 2, width - 2, height - 2)
    ellipse(surface, CANOPY_SHINE, x + width * 0.4, 47 - height / 2, width * 0.4, height * 0.25)


def nozzle(surface, x, y, accent):
    polygon(surface, OUTLINE, [(x, y - 4), (x + 10, y - 3.5), (x + 10, y + 3.5), (x, y + 4)])
    line(surface, accent, (x + 1.5, y - 2.5), (x + 1.5, y + 2.5), 1.8)


def flames(surface, nozzles, color):
    """Draw a plume behind each (x, y): a wide faint glow down to a white core."""
    layers = (((*color, 100), 20, 7), ((*color, 220), 16, 5), ((245, 255, 255), 9, 2.6))
    for x, y in nozzles:
        for layer_color, length, half_width in layers:
            flame = pygame.Surface(surface.get_size(), pygame.SRCALPHA)
            shape = [(x, y - half_width), (max(x - length, 1), y), (x, y + half_width)]
            polygon(flame, layer_color, shape, outline=None)
            surface.blit(flame, (0, 0))


def draw_scout(surface):
    """Small and simple: the starting ship."""
    for at in both_sides():
        polygon(surface, HULL_DARK, [at(48, 40), at(30, 26), at(24, 27), at(29, 41)])
        line(surface, LIME, at(43, 37), at(30, 28), 1.6)
    polygon(surface, HULL, mirrored([(72, 45), (54, 37), (34, 37), (27, 41)]))
    polygon(surface, HULL_LIGHT, mirrored([(66, 45), (50, 41.5), (33, 42)]), outline=None)
    nozzle(surface, 22, 45, LIME)
    canopy(surface, 44, 17, color=(40, 150, 90))


def draw_arrow(surface):
    """Swept delta wings."""
    for at in both_sides():
        wing = [at(56, 40), at(30, 16), at(19, 15), at(24, 33), at(28, 40)]
        polygon(surface, HULL_DARK, wing)
        line(surface, CYAN, at(50, 35.5), at(30, 18), 1.6)
        line(surface, HULL_LIGHT, at(20, 16), at(38, 16), 2.2)
    for y in (37.5, 52.5):
        nozzle(surface, 20, y, CYAN)
    polygon(surface, HULL, mirrored([(84, 45), (64, 39), (46, 34), (27, 36), (23, 41)]))
    polygon(surface, HULL_LIGHT, mirrored([(78, 45), (60, 42.5), (40, 41), (30, 43)]), outline=None)
    for y in (38, 52):
        line(surface, CYAN, (33, y), (46, y), 1.2)
    canopy(surface, 47, 22)


def draw_interceptor(surface):
    """Twin gun pods either side of a slim body."""
    for at in both_sides():
        polygon(surface, HULL_DARK, [at(52, 40), at(42, 24), at(32, 24), at(34, 42)])
        line(surface, HULL_LIGHT, at(52, 24), at(78, 24), 2.4)
        line(surface, RED, at(74, 24), at(79, 24), 2.4)
        pod = [at(58, 23), at(50, 18), at(26, 18), at(22, 23), at(26, 29), at(52, 29)]
        polygon(surface, HULL, pod)
        line(surface, RED, at(30, 21), at(48, 21), 1.8)
    for y in (23.5, 66.5):
        nozzle(surface, 17, y, RED)
    polygon(surface, HULL, mirrored([(78, 45), (58, 40), (30, 39), (22, 43)]))
    polygon(surface, HULL_LIGHT, mirrored([(70, 45), (52, 42.5), (32, 43)]), outline=None)
    canopy(surface, 45, 20, 9, color=(170, 40, 70))


def draw_vanguard(surface):
    """A heavy, broad gunship."""
    for at in both_sides():
        wing = [at(58, 33), at(50, 13), at(30, 11), at(18, 20), at(24, 34)]
        polygon(surface, HULL_DARK, wing)
        polygon(surface, AMBER, [at(46, 16), at(34, 15), at(28, 21), at(44, 23)], outline=None)
        line(surface, HULL_LIGHT, at(48, 14), at(68, 14), 2.6)
        line(surface, HULL_LIGHT, at(54, 24), at(66, 24), 2.6)
    for y in (33, 45, 57):
        nozzle(surface, 17, y, AMBER)
    hull = mirrored([(80, 41), (66, 31), (36, 28), (24, 34), (24, 42)])
    polygon(surface, HULL, hull)
    polygon(surface, HULL_LIGHT, mirrored([(72, 43), (60, 37), (36, 36), (30, 42)]), outline=None)
    for at in both_sides():
        line(surface, AMBER, at(40, 32), at(62, 34), 2)
    canopy(surface, 48, 24, 13)


def draw_crescent(surface):
    """Curved, forward-reaching wings."""
    for at in both_sides():
        wing = [at(66, 16), at(44, 14), at(27, 24), at(22, 38), at(34, 42), at(36, 30), at(48, 22)]
        polygon(surface, HULL, wing)
        line(surface, VIOLET, at(60, 17), at(42, 18), 1.8)
        line(surface, VIOLET, at(40, 19), at(29, 30), 1.8)
    nozzle(surface, 20, 45, VIOLET)
    polygon(surface, HULL_DARK, mirrored([(74, 45), (60, 37), (40, 36), (29, 41)]))
    polygon(surface, HULL_LIGHT, mirrored([(68, 45), (52, 41), (36, 42)]), outline=None)
    canopy(surface, 44, 22, 12, color=(110, 60, 190))


# name: (drawing function, where the flames start, flame color)
DESIGNS = {
    "scout": (draw_scout, [(22, 45)], LIME),
    "arrow": (draw_arrow, [(20, 37.5), (20, 52.5)], CYAN),
    "interceptor": (draw_interceptor, [(17, 23.5), (17, 66.5)], RED),
    "vanguard": (draw_vanguard, [(17, 33), (17, 45), (17, 57)], AMBER),
    "crescent": (draw_crescent, [(20, 45)], VIOLET),
}


def frame(name, thrusting, size=SIZE):
    draw, nozzles, flame_color = DESIGNS[name]
    surface = pygame.Surface((SIZE * SCALE, SIZE * SCALE), pygame.SRCALPHA)
    if thrusting:
        flames(surface, nozzles, flame_color)
    draw(surface)
    return pygame.transform.smoothscale(surface, (size, size))


def sheet(name):
    result = pygame.Surface((SIZE * 2, SIZE), pygame.SRCALPHA)
    result.blit(frame(name, thrusting=False), (0, 0))
    result.blit(frame(name, thrusting=True), (SIZE, 0))
    return result


def preview():
    """Every ship, idle and thrusting, enlarged, with its name."""
    pygame.font.init()
    font = pygame.font.Font(FONT, 22)
    names = ["classic", *DESIGNS]
    result = pygame.Surface((360 * len(names) // 2, 2 * 220))
    result.fill((10, 12, 30))
    for index, name in enumerate(names):
        x, y = (index % 3) * 360, (index // 3) * 220
        image = pygame.image.load(SHIPS / f"{name}.png")
        result.blit(pygame.transform.smoothscale(image, (360, 180)), (x, y))
        label = font.render(name, True, (232, 247, 255))
        result.blit(label, label.get_rect(center=(x + 180, y + 198)))
    return result


PAGE_BACKGROUND = (10, 12, 30)
TITLE = "ASTEROIDS"
TAGLINE = "Blast the rocks. Play in your browser."


def ship_icon(size):
    """The idle ship, pointing up, filling a square of the given size."""
    ship = pygame.transform.rotate(frame("arrow", thrusting=False, size=720), 90)
    ship = ship.subsurface(ship.get_bounding_rect()).copy()
    scale = size / max(ship.get_size())
    width, height = (round(side * scale) for side in ship.get_size())
    result = pygame.Surface((size, size), pygame.SRCALPHA)
    ship = pygame.transform.smoothscale(ship, (width, height))
    result.blit(ship, ((size - width) // 2, (size - height) // 2))
    return result


def touch_icon(size=180):
    """Opaque, because iOS fills transparent areas with black."""
    result = pygame.Surface((size, size))
    result.fill(PAGE_BACKGROUND)
    inner = ship_icon(size * 3 // 4)
    result.blit(inner, inner.get_rect(center=(size // 2, size // 2)))
    return result


def app_icon(size, maskable):
    """The installed app's icon. A maskable one is the picture on a full square, because the phone
    cuts it to a circle or rounded square, and keeps the ship well inside the middle."""
    result = pygame.Surface((size, size), pygame.SRCALPHA)
    if maskable:
        result.fill(PAGE_BACKGROUND)
        ship_size = size * 55 // 100
    else:
        pygame.draw.rect(result, PAGE_BACKGROUND, result.get_rect(), border_radius=size * 18 // 100)
        ship_size = size * 68 // 100
    ship = ship_icon(ship_size)
    result.blit(ship, ship.get_rect(center=(size // 2, size // 2)))
    return result


def png_bytes(surface):
    data = io.BytesIO()
    pygame.image.save(surface, data, "icon.png")
    return data.getvalue()


def ico_bytes(sizes):
    """A .ico file holding one PNG for each size, which every current browser reads."""
    images = [png_bytes(ship_icon(size)) for size in sizes]
    offset = 6 + 16 * len(images)
    head = struct.pack("<HHH", 0, 1, len(images))
    entries = b""
    for size, image in zip(sizes, images, strict=True):
        entries += struct.pack("<BBBBHHII", size, size, 0, 0, 1, 32, len(image), offset)
        offset += len(image)
    return head + entries + b"".join(images)


def rock(center, radius, seed):
    """A jagged outline, like the vector asteroids of the original arcade game."""
    rng = random.Random(seed)
    count = 11
    return [
        (
            center[0] + math.cos(math.tau * i / count) * radius * rng.uniform(0.72, 1.0),
            center[1] + math.sin(math.tau * i / count) * radius * rng.uniform(0.72, 1.0),
        )
        for i in range(count)
    ]


def link_preview(width=1200, height=630):
    """The image shown when a link to the game is shared."""
    pygame.font.init()
    result = pygame.Surface((width, height))
    result.fill(PAGE_BACKGROUND)
    rng = random.Random(7)
    for _ in range(90):
        shade = rng.randint(110, 255)
        position = (rng.randrange(width), rng.randrange(height))
        pygame.draw.circle(result, (shade, shade, 255), position, rng.choice([1, 1, 2]))
    rocks = [((1060, 110), 64, 1), ((830, 540), 44, 2), ((1130, 520), 34, 3), ((560, 80), 26, 4)]
    for center, radius, seed in rocks:
        pygame.draw.polygon(result, (150, 164, 196), rock(center, radius, seed), 3)
    ship = pygame.transform.rotate(frame("arrow", thrusting=True, size=400), 20)
    result.blit(ship, ship.get_rect(center=(985, 320)))
    title = pygame.font.Font(FONT, 104).render(TITLE, True, (232, 247, 255))
    result.blit(title, (70, 205))
    tagline = pygame.font.Font(FONT, 30).render(TAGLINE, True, CYAN)
    result.blit(tagline, (76, 345))
    return result


def main():
    for name in DESIGNS:
        pygame.image.save(sheet(name), SHIPS / f"{name}.png")
    # The browser tab icon.
    pygame.image.save(ship_icon(64), FAVICON)
    (STATIC / "favicon.ico").write_bytes(ico_bytes([16, 32, 48]))
    pygame.image.save(touch_icon(), STATIC / "apple-touch-icon.png")
    pygame.image.save(app_icon(192, maskable=False), STATIC / "icon-192.png")
    pygame.image.save(app_icon(512, maskable=False), STATIC / "icon-512.png")
    pygame.image.save(app_icon(512, maskable=True), STATIC / "icon-maskable-512.png")
    pygame.image.save(link_preview(), STATIC / "link-preview.png")
    pygame.image.save(preview(), PREVIEW)


if __name__ == "__main__":
    main()
