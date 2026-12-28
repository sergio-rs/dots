#!/usr/bin/env python3
"""Draws the shell's wallpapers, the default and the others the welcome window offers: a few large, soft shapes in tones
of one hue, dark, from the numbers below and nothing else, so the pictures are the fork's own (licenses/README.md).

Needs numpy and Pillow. The same version of both gives the same files.
    python3 scripts/wallpaper.py
"""
import sys
from pathlib import Path

import numpy as np
from PIL import Image

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from cli import demo  # noqa: E402

IMAGES = ROOT / "dots/.config/quickshell/ii/assets/images"
WIDTH, HEIGHT = 3840, 2160
# The canvas is 1 high and 16/9 wide, from its top left corner
Y, X = np.mgrid[0:HEIGHT, 0:WIDTH].astype(np.float32) / HEIGHT


def tone(lightness, chroma, hue):
    """An OKLCH colour in sRGB, 0 to 255: equal steps of lightness look equal, whatever the hue."""
    a, b = chroma * np.cos(np.radians(hue)), chroma * np.sin(np.radians(hue))
    lms = np.array([lightness + 0.3963377774 * a + 0.2158037573 * b, lightness - 0.1055613458 * a - 0.0638541728 * b,
                    lightness - 0.0894841775 * a - 1.2914855480 * b]) ** 3
    rgb = np.array([[4.0767416621, -3.3077115913, 0.2309699292], [-1.2684380046, 2.6097574011, -0.3413193965],
                    [-0.0041960863, -0.7034186147, 1.7076147010]]) @ lms
    rgb = np.clip(rgb, 0, 1)
    return 255 * np.where(rgb <= 0.0031308, 12.92 * rgb, 1.055 * rgb ** (1 / 2.4) - 0.055)


# Shapes: each a field that is negative inside
def turned(x, y, degrees):
    c, s = np.cos(np.radians(degrees)), np.sin(np.radians(degrees))
    return (X - x) * c + (Y - y) * s, (Y - y) * c - (X - x) * s


def circle(x, y, radius):
    return np.hypot(X - x, Y - y) - radius


def box(x, y, width, height, corner, degrees=0, other=None):
    """A rounded rectangle; with corner at half its height, a pill. `other` rounds two opposite corners differently."""
    u, v = turned(x, y, degrees)
    corner = corner if other is None else np.where(u * v > 0, corner, other)
    u, v = np.abs(u) - width / 2 + corner, np.abs(v) - height / 2 + corner
    return np.hypot(np.maximum(u, 0), np.maximum(v, 0)) + np.minimum(np.maximum(u, v), 0) - corner


def flower(x, y, radius, lobes, depth, degrees=0):
    """A circle whose edge swells and sinks `lobes` times, by `depth` of its radius; soft while depth * lobes² < 3."""
    u, v = turned(x, y, degrees)
    return np.hypot(u, v) - radius * (1 + depth * np.cos(lobes * np.arctan2(v, u)))


def hill(base, *waves):
    """Everything under a line of slow waves, each (height, length, shift)."""
    return base - sum(h * np.sin(2 * np.pi * (X / length + shift)) for h, length, shift in waves) - Y


def inside(field):
    """How much of each pixel the shape covers, its edge a pixel wide."""
    dy, dx = np.gradient(field)
    return np.clip(0.5 - field / np.maximum(np.hypot(dx, dy), 1e-9), 0, 1)


class Canvas:
    def __init__(self, top, bottom=None):
        self.image = np.zeros((HEIGHT, WIDTH, 3), np.float32)
        self.paint(1, top, bottom)

    def paint(self, cover, top, bottom=None):
        """The covered part in one tone, or from one at the canvas's top to another at its bottom."""
        colour = top + (Y[..., None] * ((top if bottom is None else bottom) - top)).astype(np.float32)
        self.image += (colour - self.image) * np.atleast_3d(np.float32(cover))


def drift():
    """Three shapes laid over one another like coloured film: where two meet, a lighter tone."""
    c = Canvas(tone(.180, .022, 275), tone(.150, .018, 275))
    # The ribbon's round end and the disc share a centre, clear of the right sidebar even as the parallax moves them
    angle, length, x, y = -33, 2.4, 1.15, .32
    bloom, moon = inside(flower(1.25, .30, .54, 7, .055, 8)), inside(circle(.27, 1.00, .54))
    turn = np.radians(angle)
    ribbon = inside(box(x - length / 2 * np.cos(turn), y - length / 2 * np.sin(turn), length + .42, .42, .21, angle))
    c.paint(moon, tone(.27, .050, 275), tone(.22, .042, 275))
    c.paint(bloom, tone(.27, .050, 288), tone(.23, .045, 288))
    c.paint(ribbon, tone(.31, .060, 280), tone(.24, .050, 280))
    c.paint(ribbon * moon, tone(.42, .085, 272), tone(.33, .070, 272))
    c.paint(ribbon * bloom, tone(.46, .095, 286), tone(.36, .080, 286))
    c.paint(inside(circle(x, y, .125)), tone(.80, .085, 300), tone(.70, .085, 300))
    return c


def terrace():
    """Slow hills one behind another, and a low sun."""
    c = Canvas(tone(.17, .020, 175), tone(.25, .035, 175))
    c.paint(inside(circle(1.22, .40, .20)), tone(.86, .080, 110), tone(.74, .085, 120))
    for base, light, hue, waves in ((.46, .33, 170, ((.07, 1.5, .10), (.02, .7, .3))), (.58, .28, 172, ((.09, 1.9, .55),)),
                                    (.72, .235, 175, ((.08, 1.4, .95), (.02, .8, .1))), (.86, .19, 178, ((.07, 1.7, .40),))):
        c.paint(inside(hill(base, *waves)), tone(light + .05, .045, hue), tone(light - .03, .035, hue))
    return c


def mosaic():
    """One shape to a tile, cut by the edges, one of them lit."""
    side = 1 / 2
    c = Canvas(tone(.165, .016, 20))
    dim, mid, high, lit = tone(.215, .026, 15), tone(.265, .040, 10), tone(.34, .058, 10), tone(.72, .095, 40)
    tiles = [(0, 0, "circle", mid), (1, 0, "flower", dim), (2, 0, "leaf", mid), (3, 0, "circle", lit),
             (0, 1, "leaf", dim), (1, 1, "pill", high), (2, 1, "circle", dim), (3, 1, "flower", mid)]
    for column, row, shape, colour in tiles:
        x, y = (column + .5) * side - (2 - 16 / 9) / 2, (row + .5) * side
        r = side * .47
        field = {"circle": lambda: circle(x, y, r), "flower": lambda: flower(x, y, r * .95, 8, .04),
                 "pill": lambda: box(x, y, 2.5 * r, 1.1 * r, .55 * r, -45),
                 "leaf": lambda: box(x, y, 2 * r, 2 * r, r, other=.3 * r)}
        c.paint(inside(field[shape]()), colour)
    return c


WALLPAPERS = {"default_wallpaper.png": drift, "wallpapers/terrace.png": terrace, "wallpapers/mosaic.png": mosaic}

if __name__ == "__main__":
    try:
        turn = demo.turn()  # Held to the end: it takes about 1 GB
    except demo.Refusal as why:
        sys.exit(str(why))
    for name, draw in WALLPAPERS.items():
        out = IMAGES / name
        out.parent.mkdir(exist_ok=True)
        Image.fromarray(np.rint(draw().image).astype(np.uint8)).save(out, optimize=True)
        print(f"{out}: {WIDTH}x{HEIGHT}, {out.stat().st_size // 1024} KB")
