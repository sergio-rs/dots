#!/usr/bin/env python3
"""Writes the demo profile's covers (assets/demo/covers/<slug>.jpg) and their CREDITS.md, and its contacts' pictures
(assets/demo/avatars, an initial each): the books' public-domain
first editions and Blender's open films' posters (CC BY) from Wikimedia Commons, each file's licence checked before
it is kept, and for the invented albums and any book without a usable scan, art drawn here from the title alone.
The Photos tab's "photos" (<slug>.svg) are landscapes drawn from the title (a sky, a sun, ridges and sometimes
water), with no text and no one's picture.
The same lists give the same files. Needs numpy, Pillow and the network (Commons).
Run with: python3 scripts/demo/covers.py
"""
import colorsys
import hashlib
import io
import json
import re
import subprocess
import time
import urllib.error
import urllib.parse
import urllib.request
from html import unescape
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont

OUT = Path(__file__).resolve().parents[2] / 'assets/demo/covers'
WIDTH = 360  # Sharp at a 2x capture of the widest card
AGENT = {'User-Agent': 'dots-demo-covers/1.0 (demo profile assets)'}

# (title, byline, Commons file or None): a scan when its licence is one of `kinds`'s, else a cover drawn here
BOOKS = [('Frankenstein', 'Mary Shelley', "Christie's auction scan of Frankenstein 1818.jpg"),
         ('The Time Machine', 'H. G. Wells', 'Timemachinebook.jpg'),
         ('Moby-Dick', 'Herman Melville', 'Moby-Dick FE title page.jpg'),
         ('Pride and Prejudice', 'Jane Austen', 'PrideAndPrejudiceTitlePage.jpg'),
         ('Dracula', 'Bram Stoker', 'Dracula-First-Edition-1897.jpg'),
         ('The War of the Worlds', 'H. G. Wells', 'The War of the Worlds first edition.jpg'),
         ("Alice's Adventures in Wonderland", 'Lewis Carroll', "Alice's Adventures in Wonderland cover (1865).jpg"),
         ('Treasure Island', 'Robert Louis Stevenson', 'Treasure Island (title page, 1883).webp'),
         ('Little Women', 'Louisa May Alcott', 'Houghton AC85.Aℓ194L.1869 pt.2aa - Little Women, title.jpg'),
         ('The Call of the Wild', 'Jack London', None),  # Commons has it as public domain in the US only
         ('Twenty Thousand Leagues Under the Seas', 'Jules Verne', 'Houghton FC8 V5946 869ve - Verne, frontispiece.jpg'),
         ('The Odyssey', 'Homer', None)]
FILMS = [('Big Buck Bunny', 'Blender Studio', 'Big buck bunny poster big.jpg'),
         ('Sintel', 'Blender Studio', 'Sintel poster.jpg'),
         ('Tears of Steel', 'Blender Studio', 'Tos-poster.png'),
         ('Elephants Dream', 'Blender Studio', 'ElephantsDreamPoster.jpg'),
         ('Spring', 'Blender Studio', 'Spring2019PillarPosterBlender.jpg'),
         ('Cosmos Laundromat', 'Blender Studio', 'CosmosLaundromatPoster.jpg')]
ALBUMS = [('Low Tide Signals', 'Harbour Lights'), ('Glasshouse', 'Artist'),
          ('Night Shift Machines', 'The Quiet Engines'), ('Slow Orbit', 'Lumen Drift'), ('Fold Here', 'Paper Satellites'),
          ('Weathervane', 'Artist 2')]
# The demo's photo library: invented scenes, drawn as abstract landscapes
PHOTOS = ['Harbour at dusk', 'Pine ridge', 'Desert road', 'Snow field', 'Lake morning', 'Red cliffs', 'Meadow',
          'Fog valley', 'Coast path', 'Autumn hills', 'Night sky', 'Dunes', 'Glacier', 'Olive grove']
PUBLIC = ('Public domain', 'CC0')  # The books: nothing with rights of its own, a scan of a page included
OPEN = PUBLIC + ('CC BY 3.0', 'CC BY 4.0')  # The films: Blender's posters, credited


def slug(title):
    return re.sub(r'[^a-z0-9]+', '-', title.lower()).strip('-')


def font(size, serif=False):
    path = subprocess.run(['fc-match', '-f', '%{file}', 'DejaVu Serif:bold' if serif else 'DejaVu Sans:bold'],
                          capture_output=True, text=True).stdout
    return ImageFont.truetype(path, size)


def get(url):
    """A Commons request, waiting as long as it asks when it is busy (429), and a moment between requests."""
    for attempt in range(6):
        time.sleep(1)
        try:
            return urllib.request.urlopen(urllib.request.Request(url, headers=AGENT)).read()
        except urllib.error.HTTPError as e:
            if e.code != 429 or attempt == 5:
                raise
            wait = e.headers.get('Retry-After', '')
            time.sleep(int(wait) if wait.isdigit() else 10 * (attempt + 1))


def commons(name, kinds):
    """A Commons file, WIDTH wide, and its credit; refused unless its licence is one of `kinds`."""
    url = ('https://commons.wikimedia.org/w/api.php?action=query&format=json&prop=imageinfo&iiprop=url|extmetadata'
           f'&iiurlwidth={WIDTH}&iiextmetadatafilter=LicenseShortName|Artist&titles=' + urllib.parse.quote('File:' + name))
    page = next(iter(json.loads(get(url))['query']['pages'].values()))
    info = page['imageinfo'][0]
    licence = info['extmetadata']['LicenseShortName']['value']
    if licence not in kinds:
        raise SystemExit(f'{name}: {licence}, not one of {", ".join(kinds)}')
    artist = re.sub(r'<[^>]+>', '', unescape(info['extmetadata'].get('Artist', {}).get('value', ''))).strip()
    data = get(info['thumburl'])
    return Image.open(io.BytesIO(data)).convert('RGB'), {'file': info['descriptionurl'], 'licence': licence,
                                                          'artist': ' '.join(artist.split())}


def typographic(title, byline):
    """A book cover in type alone: a cloth colour from the title, a border, the title and author."""
    seed = hashlib.sha256(title.encode()).digest()
    cloth = [(92, 28, 36), (28, 52, 82), (34, 66, 48), (88, 62, 30)][seed[0] % 4]
    image = Image.new('RGB', (WIDTH, WIDTH * 3 // 2), cloth)
    draw = ImageDraw.Draw(image)
    gold = (214, 182, 112)
    for inset, width in ((14, 3), (24, 1)):
        draw.rectangle([inset, inset, WIDTH - inset, WIDTH * 3 // 2 - inset], outline=gold, width=width)
    big, small = font(40, serif=True), font(20, serif=True)
    words, y = title.upper().split(), WIDTH * 3 // 2 // 3
    for word in words:
        w = draw.textlength(word, font=big)
        draw.text(((WIDTH - w) / 2, y), word, font=big, fill=gold)
        y += 52
    draw.line([(WIDTH / 2 - 40, y + 14), (WIDTH / 2 + 40, y + 14)], fill=gold, width=2)
    w = draw.textlength(byline.upper(), font=small)
    draw.text(((WIDTH - w) / 2, y + 34), byline.upper(), font=small, fill=gold)
    return image


def album(title):
    """Album art from the title alone, a motif of its own for each: waves under a moon, panes of coloured glass,
    lit circuits, a ringed planet, folded paper, or clouds over a field."""
    seed = int.from_bytes(hashlib.sha256(title.encode()).digest()[:8], 'big')
    rng = np.random.default_rng(seed)
    size = WIDTH
    hue = rng.uniform(0, 1)
    hls = lambda h, l, s: tuple(int(c * 255) for c in colorsys.hls_to_rgb(h % 1, l, s))  # noqa: E731
    image = Image.new('RGB', (size, size), hls(hue, 0.14, 0.5))
    draw = ImageDraw.Draw(image, 'RGBA')
    motif = ['waves', 'glass', 'circuit', 'orbit', 'fold', 'field'][ALBUMS.index(next(a for a in ALBUMS if a[0] == title))]
    if motif == 'waves':
        for y in range(size):  # Dusk to the horizon
            draw.line([(0, y), (size, y)], fill=hls(hue + 0.05 * y / size, 0.12 + 0.35 * y / size, 0.55))
        draw.ellipse([size * 0.6, size * 0.18, size * 0.78, size * 0.36], fill=(246, 240, 225))
        for i in range(9):
            base = size * (0.52 + i * 0.055)
            points = [(x, base + np.sin(x / size * 9 + i * 1.7) * size * 0.012 * (i + 1)) for x in range(0, size + 8, 8)]
            draw.polygon(points + [(size, size), (0, size)], fill=hls(hue + 0.55, 0.30 - i * 0.025, 0.5))
    elif motif == 'glass':
        cell = size // 6
        for gx in range(6):
            for gy in range(6):
                l = rng.uniform(0.35, 0.7)
                draw.rectangle([gx * cell + 3, gy * cell + 3, gx * cell + cell - 3, gy * cell + cell - 3],
                               fill=hls(hue + rng.uniform(-0.12, 0.12), l, 0.55) + (int(rng.uniform(90, 230)),))
        image = image.filter(ImageFilter.GaussianBlur(1.2))
    elif motif == 'circuit':
        image = Image.new('RGB', (size, size), (10, 12, 20))
        draw = ImageDraw.Draw(image, 'RGBA')
        for _ in range(26):
            x, y = int(rng.integers(0, 12)) * size // 12, int(rng.integers(0, 12)) * size // 12
            colour = hls(hue + rng.choice([0, 0.5]), 0.6, 0.9)
            for _ in range(int(rng.integers(2, 6))):
                nx, ny = (x + int(rng.integers(-3, 4)) * size // 12, y) if rng.random() < 0.5 else (x, y + int(rng.integers(-3, 4)) * size // 12)
                draw.line([(x, y), (nx, ny)], fill=colour, width=3)
                x, y = nx, ny
            draw.ellipse([x - 6, y - 6, x + 6, y + 6], outline=colour, width=3)
        image = Image.blend(image, image.filter(ImageFilter.GaussianBlur(6)), 0.5)
    elif motif == 'orbit':
        image = Image.new('RGB', (size, size), (6, 8, 22))
        draw = ImageDraw.Draw(image, 'RGBA')
        for _ in range(140):
            x, y, b = rng.uniform(0, size), rng.uniform(0, size), int(rng.uniform(80, 255))
            draw.point((x, y), fill=(b, b, b))
        c, r = size / 2, size * 0.2
        draw.ellipse([c - r * 2.1, c - r * 0.5, c + r * 2.1, c + r * 0.5], outline=hls(hue + 0.1, 0.7, 0.5) + (200,), width=5)
        draw.ellipse([c - r, c - r, c + r, c + r], fill=hls(hue, 0.5, 0.6))
        draw.chord([c - r, c - r, c + r, c + r], 200, 380, fill=hls(hue, 0.3, 0.6))
        draw.arc([c - r * 2.1, c - r * 0.5, c + r * 2.1, c + r * 0.5], 0, 180, fill=hls(hue + 0.1, 0.75, 0.5), width=5)
    elif motif == 'fold':
        image = Image.new('RGB', (size, size), (236, 230, 218))
        draw = ImageDraw.Draw(image, 'RGBA')
        for i in range(7):
            a = [(rng.uniform(0, size), rng.uniform(0, size)) for _ in range(3)]
            draw.polygon(a, fill=hls(hue + i * 0.07, rng.uniform(0.4, 0.75), 0.6) + (150,))
        for i in range(3):
            x = rng.uniform(0.2, 0.8) * size
            draw.line([(x, 0), (x + rng.uniform(-80, 80), size)], fill=(255, 255, 255, 120), width=2)
    else:  # field
        for y in range(size):
            draw.line([(0, y), (size, y)], fill=hls(0.58, 0.72 - 0.3 * y / size, 0.55))  # A day sky
        for _ in range(6):
            x, y, w = rng.uniform(-40, size), rng.uniform(0.08, 0.45) * size, rng.uniform(60, 140)
            for k in range(5):
                draw.ellipse([x + k * w * 0.2, y - w * 0.15, x + k * w * 0.2 + w * 0.5, y + w * 0.2], fill=(255, 255, 255, 200))
        draw.rectangle([0, size * 0.68, size, size], fill=hls(0.27, 0.3, 0.45))  # Grass
        draw.line([(size * 0.7, size * 0.68), (size * 0.7, size * 0.38)], fill=(30, 30, 34), width=4)
        draw.polygon([(size * 0.7, size * 0.38), (size * 0.84, size * 0.41), (size * 0.7, size * 0.44)], fill=(30, 30, 34))
    grain = np.random.default_rng(seed).normal(0, 3, (size, size, 1))
    return Image.fromarray(np.clip(np.asarray(image, np.float32) + grain, 0, 255).astype(np.uint8))


def avatar(name):
    """A contact's picture: their initial on a colour from their name, no face."""
    seed = hashlib.sha256(name.encode()).digest()
    image = Image.new('RGB', (256, 256), tuple(int(c * 255) for c in colorsys.hls_to_rgb(seed[0] / 255, 0.42, 0.45)))
    draw = ImageDraw.Draw(image)
    big = font(140)
    w = draw.textlength(name[0], font=big)
    draw.text(((256 - w) / 2, 46), name[0], font=big, fill=(250, 248, 244))
    return image


def hsl(hue, saturation, lightness):
    """A colour as hex: Qt's SVG renderer (SVG Tiny) draws no hsl(), and the shell shows these through it."""
    r, g, b = colorsys.hls_to_rgb(hue / 360, lightness / 100, saturation / 100)
    return '#%02x%02x%02x' % (round(r * 255), round(g * 255), round(b * 255))


def photo(title):
    """A square landscape seeded by the title: a sky from its hue to the horizon, a sun, three ridges, maybe a lake."""
    seed = hashlib.sha256(title.encode()).digest()
    hue = seed[0] * 360 // 256
    night = seed[1] % 5 == 0
    horizon = 150 + seed[2] % 90
    sun = (40 + seed[3] % 220, 40 + seed[4] % (horizon - 60), 18 + seed[5] % 30)
    ridges = []
    for i in range(3):
        base = horizon + i * 40
        points = [(0, 400), (0, base - seed[6 + i] % 60)]
        points += [(x, base - seed[(9 + i * 5 + x // 60) % 32] % (90 - i * 20)) for x in range(60, 360, 60)]
        points += [(400, base - seed[20 + i] % 50), (400, 400)]
        ridges.append(f'<polygon points="{" ".join(f"{x},{y}" for x, y in points)}" '
                      f'fill="{hsl((hue + 150 + i * 12) % 360, 30 + i * 8, (18 if night else 38) - i * 9)}"/>')
    water = (f'<rect y="{330 + seed[25] % 30}" width="400" height="80" fill="{hsl((hue + 190) % 360, 40, 14 if night else 46)}" opacity="0.9"/>'
             if seed[24] % 2 else '')
    sky = (hsl((hue + 220) % 360, 45, 8), hsl((hue + 240) % 360, 40, 22)) if night else (hsl(hue, 55, 62), hsl((hue + 30) % 360, 70, 82))
    return (f'<svg xmlns="http://www.w3.org/2000/svg" width="400" height="400" viewBox="0 0 400 400">'
            f'<defs><linearGradient id="s" x1="0" y1="0" x2="0" y2="1">'
            f'<stop offset="0" stop-color="{sky[0]}"/><stop offset="1" stop-color="{sky[1]}"/></linearGradient></defs>'
            f'<rect width="400" height="400" fill="url(#s)"/>'
            f'<circle cx="{sun[0]}" cy="{sun[1]}" r="{sun[2]}" fill="{"#f4f1e6" if night else hsl((hue + 40) % 360, 90, 88)}"/>'
            f'{"".join(ridges)}{water}</svg>\n')


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    credits = []
    for (title, byline, name), kinds in [(book, PUBLIC) for book in BOOKS] + [(film, OPEN) for film in FILMS]:
        if name:
            image, credit = commons(name, kinds)
            credits.append(f'- `{slug(title)}.jpg`: *{title}* ({byline}), {credit["artist"] or "unknown"}, '
                           f'{credit["licence"]}, {credit["file"]}')
        else:
            image = typographic(title, byline)
            credits.append(f'- `{slug(title)}.jpg`: *{title}*, drawn by scripts/demo/covers.py')
        image.save(OUT / f'{slug(title)}.jpg', quality=84, optimize=True)
    for title, _ in ALBUMS:
        album(title).save(OUT / f'{slug(title)}.jpg', quality=84, optimize=True)
        credits.append(f'- `{slug(title)}.jpg`: the invented album *{title}*, drawn by scripts/demo/covers.py')
    (OUT.parent / 'avatars').mkdir(exist_ok=True)
    for name in ('User',):  # The demo's notifications (cli/demo.py NOTIFICATIONS)
        avatar(name).save(OUT.parent / 'avatars' / f'{name.lower()}.png', optimize=True)
    for title in PHOTOS:
        (OUT / f'{slug(title)}.svg').write_text(photo(title))
        credits.append(f'- `{slug(title)}.svg`: the invented photo *{title}*, drawn by scripts/demo/covers.py')
    for old in set(OUT.glob('*.svg')) - {OUT / f'{slug(title)}.svg' for title in PHOTOS}:  # The placeholders replaced
        old.unlink()
    (OUT / 'CREDITS.md').write_text(
        '# Demo covers\n\nThe demo profile\'s covers (scripts/demo/covers.py writes them and this file). The books are '
        'public domain and the films\' posters are Blender Studio\'s, under the licence given, from Wikimedia Commons; '
        'the albums and any book drawn here are made from their titles alone.\n\n' + '\n'.join(credits) + '\n')


if __name__ == '__main__':
    main()
