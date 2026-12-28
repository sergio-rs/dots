#!/usr/bin/env python3
"""Save pictures for the To Do dialog into a folder, before they are uploaded to Vikunja.

    save-image.py <folder> <name> --clipboard
    save-image.py <folder> <name> <path or file:// url>...

Prints the saved files' names (relative to <folder>, so the widget can store them in a task), one
per line.  The files are called <name>.<ext>, or <name>-<n>.<ext> when there are several.

With --clipboard, it takes what the Wayland clipboard holds, in this order: image files copied in a
file manager, then plain text, then image data (a screenshot, "Copy image" in a browser).  Exits 2
when that is text, or nothing it can use, so the widget pastes it as text instead.  Given paths, it
copies the ones that are images, and exits 2 if none were.
"""
import os
from pathlib import Path
import shutil
import subprocess
import sys
from urllib.parse import unquote, urlparse

IMAGE_EXTENSIONS = {'png', 'jpg', 'jpeg', 'gif', 'webp', 'bmp', 'svg'}
TEXT_TYPES = ('text/plain', 'UTF8_STRING', 'STRING', 'TEXT')
NOTHING = 2


def wl_paste(*args):
    return subprocess.run(['wl-paste', '--no-newline', *args], capture_output=True, timeout=10)


def local_path(entry):
    if entry.startswith('file://'):
        return Path(unquote(urlparse(entry).path))
    if '://' in entry:
        return None
    return Path(entry)


def image_files(entries):
    paths = [local_path(entry) for entry in entries]
    return [p for p in paths if p and p.is_file() and p.suffix[1:].lower() in IMAGE_EXTENSIONS]


class Saver:
    def __init__(self, folder, name, count):
        self.folder = Path(folder)
        self.name = name
        self.count = count
        self.index = 0

    def target(self, extension):
        self.index += 1
        base = self.name if self.count == 1 else f'{self.name}-{self.index}'
        self.folder.mkdir(parents=True, exist_ok=True)
        return self.folder / f'{base}.{extension}'

    def copy(self, path):
        extension = path.suffix[1:].lower()
        target = self.target('jpg' if extension == 'jpeg' else extension)
        shutil.copyfile(path, target)
        print(target.name)

    def write(self, data, extension):
        target = self.target(extension)
        target.write_bytes(data)
        print(target.name)


def from_clipboard(folder, name):
    listed = wl_paste('--list-types')
    if listed.returncode != 0:
        return NOTHING
    types = listed.stdout.decode(errors='replace').split()

    if 'text/uri-list' in types:
        uris = wl_paste('--type', 'text/uri-list').stdout.decode(errors='replace')
        entries = [line.strip() for line in uris.splitlines() if line.strip() and not line.startswith('#')]
        files = image_files(entries)
        # Only when every copied file is an image: otherwise the paths are pasted as text.
        if files and len(files) == len(entries):
            saver = Saver(folder, name, len(files))
            for path in files:
                saver.copy(path)
            return 0

    if any(t == wanted or t.startswith(wanted + ';') for t in types for wanted in TEXT_TYPES):
        return NOTHING

    images = [t for t in types if t.startswith('image/')]
    if not images:
        return NOTHING
    mime = 'image/png' if 'image/png' in images else images[0]
    data = wl_paste('--type', mime).stdout
    if not data:
        return NOTHING
    extension = mime.split('/', 1)[1].split('+', 1)[0].lower()
    Saver(folder, name, 1).write(data, 'jpg' if extension == 'jpeg' else extension)
    return 0


def from_paths(folder, name, entries):
    files = image_files(entries)
    if not files:
        return NOTHING
    saver = Saver(folder, name, len(files))
    for path in files:
        saver.copy(path)
    return 0


def main(argv):
    if len(argv) < 3 or os.sep in argv[1]:
        print(__doc__, file=sys.stderr)
        return 1
    folder, name, rest = argv[0], argv[1], argv[2:]
    try:
        if rest == ['--clipboard']:
            return from_clipboard(folder, name)
        return from_paths(folder, name, rest)
    except (OSError, subprocess.SubprocessError) as error:
        print(error, file=sys.stderr)
        return 1


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
