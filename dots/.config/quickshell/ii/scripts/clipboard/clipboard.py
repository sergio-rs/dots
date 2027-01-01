#!/usr/bin/env python3
"""The clipboard's history (cliphist's) and the entries pinned in it, for services/Cliphist.qml.

    clipboard.py PINS list                     what there is, as JSON: {entries, pins, held, files}
    clipboard.py PINS show ID LINK             what an entry holds, as JSON, for the launcher's preview
    clipboard.py PINS card ID                  what a link's site says it leads to, as JSON (links.py), null for nothing; exits 1 if it can't be known now
    clipboard.py PINS pin|unpin|delete|copy|open ID
    clipboard.py PINS wipe                     the history, not the pins
    clipboard.py PINS paste WINDOW TERMINALS ID...

An entry is named by its ID alone, so what was copied is never an argument, which any user of the computer can read:
cliphist's number, or a pin's, the SHA-256 of its content. `entries` and `pins` are lines as cliphist lists them, the
ID, a tab and a preview; `held` says which entries hold what a pin does ({number: SHA-256}), to show each once; `files`
says which are files copied and what they are called ({ID: {count, names}}), as a preview can be cut short of a name.

`show` answers {text, characters, words, lines, cut, link, color, language}, the text cut to what is shown at first and
`cut` how many characters that is (0 if it is whole); `link` is its address in parts (links.py), `color` the ways a colour
is written and `language` what code is in (texts.py), none for any other text. Or {files, count, folder, gone, picture} for
files copied, or {binary}, its bytes, for what is no text, or {unread} for an entry that can't be read. `picture` is LINK,
made to lead to a file that is a picture: Qt says in the log the address of a picture it can't draw, and a file's name is
part of what was copied. The caller removes it.

PINS is a folder only its user can read: a file per pin, its content under its ID, and `index`, the pins' lines in the
order they were pinned. What a password manager marks as sensitive never gets to cliphist, so it can't be pinned.

`paste` copies each entry and presses the paste key in WINDOW (a Hyprland address, "" for none), once the launcher is
gone and that window has the focus again. Hyprland sends the key to that window, so it can't land in another; a tool that
types through a virtual keyboard (wtype) names its keys wrong, and Ctrl+Shift+V from it ran Ctrl+Shift+Escape's shortcut.
With no window, or with the screen locked, it only copies. TERMINALS are the commands and window classes of the
terminals installed, separated by commas. Exits 0, 3 if it copied but couldn't paste, or 1 if it couldn't copy.
"""
import fcntl
import hashlib
import json
import os
import re
import signal
import subprocess
import sys
import time
from pathlib import Path
from urllib.parse import unquote

import links
import texts

LAUNCHER = 'quickshell:overview'
WAIT = 1  # Seconds for the window to have the focus back; it took 0.06 (28 Dec 2026)
READ = 0.1  # Seconds for a window to read an entry before the next one is copied
NOT_PASTED = 3
WRAPPERS = {'env', 'sh', 'bash', 'python', 'python3', 'electron', 'flatpak'}  # What a terminal can be started with, as any app can

TEXT = 20_000  # Characters of a text shown: some eight screens of the preview, laid out in a frame
NAMES = 50  # Names of the files copied together
CARD = 10  # Seconds a link's site has to answer, its picture too


class Failed(Exception):
    pass


def run(*command, given=None):
    said = subprocess.run(command, input=given, capture_output=True)
    if said.returncode:
        raise Failed(said.stderr.decode(errors='replace').strip() or f'{command[0]} failed')
    return said.stdout


def name_of(content):
    return hashlib.sha256(content).hexdigest()


class Pins:
    def __init__(self, folder):
        self.folder = folder
        self.index = folder / 'index'
        folder.mkdir(mode=0o700, parents=True, exist_ok=True)
        folder.chmod(0o700)

    def previews(self):
        """Each pin's preview, by its ID, in the order pinned."""
        lines = self.index.read_text().split('\n')[:-1] if self.index.exists() else []
        return dict(line.split('\t', 1) for line in lines)

    def content(self, pin):
        return (self.folder / pin).read_bytes()

    def write(self, name, content):
        unfinished = self.folder / f'.{name}'
        unfinished.write_bytes(content)
        unfinished.replace(self.folder / name)

    def write_index(self, previews):
        self.write('index', ''.join(f'{pin}\t{preview}\n' for pin, preview in previews.items()).encode())
        for file in self.folder.iterdir():  # What was unpinned, or left half done
            if file.name not in {'index', '.lock', *previews}:
                file.unlink()

    def add(self, content, preview):
        pin = name_of(content)
        self.write(pin, content)
        self.write_index({**self.previews(), pin: preview})  # One already pinned keeps its place

    def remove(self, pin):
        self.write_index({other: preview for other, preview in self.previews().items() if other != pin})


def history():
    try:
        return run('cliphist', 'list').decode(errors='replace').split('\n')[:-1]
    except Failed as why:
        if 'store something first' in str(why):  # Nothing copied yet
            return []
        raise


def decode(number):
    return run('cliphist', 'decode', given=number.encode())


def held(entries, previews):
    """The entries that hold what a pin does. Only one with a pin's preview is read, as a preview is cut short."""
    found = {}
    for number, preview in (entry.split('\t', 1) for entry in entries):
        if preview not in previews.values():
            continue
        try:
            pin = name_of(decode(number))
        except Failed:  # cliphist dropped it since
            continue
        if pin in previews:
            found[number] = pin
    return found


def paths_of(content):
    """The files a list of them names, as a file manager copies one: an address a line. None at all if it is anything else."""
    lines = [line for line in content.decode(errors='replace').splitlines() if line]
    if not all(re.fullmatch(r'file://\S+', line) for line in lines):
        return []
    return ['/' + unquote(line.removeprefix('file://').partition('/')[2]) for line in lines]


def name_of_file(path):
    return ' '.join((Path(path).name or path).split())  # On one line, as its row is


def files(pins, entries, previews):
    """What each entry that is files copied calls them. Only one whose preview was cut short is read."""
    def named(entry, preview):
        try:
            content = (pins.content if entry in previews else decode)(entry) if preview.endswith('…') else preview.replace(' ', '\n').encode()
        except Failed:  # cliphist dropped it since
            return entry, []
        return entry, paths_of(content)
    lines = [*previews.items(), *(entry.split('\t', 1) for entry in entries)]
    from concurrent.futures import ThreadPoolExecutor  # Slow to load, and `show` runs each time the selection moves
    with ThreadPoolExecutor() as pool:
        found = pool.map(lambda line: named(*line), [line for line in lines if line[1].startswith('file://')])
        return {entry: {'count': len(paths), 'names': [name_of_file(path) for path in paths[:NAMES]]} for entry, paths in found if paths}


def content_of(pins, entry):
    return pins.content(entry) if entry in pins.previews() else decode(entry)


def forget(number):
    run('cliphist', 'delete', given=number.encode())


def pin(pins, number):
    preview = next((line.split('\t', 1)[1] for line in history() if line.startswith(f'{number}\t')), None)
    if preview is None:
        raise Failed('that entry is gone')
    pins.add(decode(number), preview)


def unpin(pins, entry):
    """Back to the history, if that no longer has it: only `delete` loses anything."""
    if entry not in held(history(), pins.previews()).values():
        run('cliphist', 'store', given=pins.content(entry))
    pins.remove(entry)


def delete(pins, entry):
    if entry not in pins.previews():
        return forget(entry)
    copies = [number for number, held_pin in held(history(), pins.previews()).items() if held_pin == entry]
    pins.remove(entry)
    for number in copies:
        forget(number)


def copy(pins, entry):
    content = content_of(pins, entry)
    try:
        content.decode()
        kind = ['--type', 'text/plain']  # Said, as wl-copy guesses it from the text: a page's source would be HTML alone
    except UnicodeDecodeError:
        kind = []
    # wl-copy stays behind to hand the content out, and would hold these pipes open
    said = subprocess.run(['wl-copy', *kind], input=content, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    if said.returncode:
        raise Failed('wl-copy failed')


def is_picture(path):
    """A picture Qt draws, by how it starts: a name can say anything, and a pipe would never answer."""
    try:
        with open(path, 'rb') as file:
            return links.picture_type(file.read(12)) != ''
    except OSError:
        return False


def show(pins, entry, link):
    try:
        content = content_of(pins, entry)
    except (Failed, OSError):
        return {'unread': True}
    paths = paths_of(content)
    if not paths:
        try:
            text = content.decode()
        except UnicodeDecodeError:
            text = '\0'
        if '\0' in text:
            return {'binary': len(content)}
        shown = text[:TEXT]
        link, color = links.split(shown), texts.color(shown)
        return {'text': shown, 'characters': len(text), 'words': len(text.split()), 'lines': len(re.sub('\r\n?', '\n', text).removesuffix('\n').split('\n')),
                'cut': TEXT if len(text) > TEXT else 0, 'link': links.parts(link) if link else None, 'color': color,
                'language': '' if link or color else texts.language(shown)}
    folders = {str(Path(path).parent) for path in paths}
    home = str(Path.home())
    where = folders.pop() if len(folders) == 1 else ''
    picture = ''
    if link and len(paths) == 1 and os.path.isfile(paths[0]) and is_picture(paths[0]):
        try:
            Path(link).parent.mkdir(mode=0o700, parents=True, exist_ok=True)
            Path(link).parent.chmod(0o700)  # One left by an older version was open to all
            os.symlink(paths[0], link)
            picture = link
        except OSError:  # Shown by its name alone
            pass
    return {'files': [name_of_file(path) for path in paths[:NAMES]], 'count': len(paths),
            'folder': '~' + where[len(home):] if f'{where}/'.startswith(f'{home}/') else where,
            'gone': len(paths) == 1 and not os.path.lexists(paths[0]), 'picture': picture}


def card(pins, entry):
    signal.alarm(CARD)  # The whole of it, however slowly it comes
    try:
        print(json.dumps(links.card(content_of(pins, entry).decode(errors='replace'))))
    except (Failed, OSError, ValueError):  # Not said why, as that can hold the address
        return 1


def open_link(pins, entry):
    """In the browser, which gets it as an argument: there is no other way to give it one."""
    text = content_of(pins, entry).decode(errors='replace')
    if not links.split(text):
        raise Failed('not a link')
    subprocess.Popen(['xdg-open', text.strip()], stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, start_new_session=True)


def desktop():
    """The window with the focus (empty for none), whether the launcher is up, and whether the screen is locked."""
    said, answers = run('hyprctl', '-j', '--batch', 'activewindow ; layers ; locked').decode(errors='replace').strip(), []
    while said:
        answer, end = json.JSONDecoder().raw_decode(said)
        answers.append(answer)
        said = said[end:].strip()
    window, screens, lock = answers
    layers = {layer['namespace'] for screen in screens.values() for level in screen['levels'].values() for layer in level}
    return window, LAUNCHER in layers, lock['locked']


def focused(address):
    """That window, once it has the focus and the launcher is gone; None if there is nowhere to paste."""
    end = time.monotonic() + WAIT
    while True:
        window, launcher, locked = desktop()
        if locked or not window:
            return None
        if not launcher and window['address'] == address:
            return window
        if time.monotonic() > end:
            raise Failed('the window never had the focus back')
        time.sleep(0.01)


def press_paste(window, terminals):
    names = {window['class'].lower()}
    try:  # A terminal's window can have any class (kitty --class notes)
        names.add(Path(f"/proc/{window['pid']}/comm").read_text().strip().lower())
    except OSError:
        pass
    modifiers = 'CTRL SHIFT' if names & terminals else 'CTRL'
    for key in ('V', 'code:55'):  # By its letter, or by its place where the layout has no V (Russian)
        said = subprocess.run(['hyprctl', 'dispatch', f'hl.dsp.send_shortcut({{ mods = "{modifiers}", key = "{key}", '
                               f'window = "address:{window["address"]}" }})'], capture_output=True, text=True).stdout
        if said.strip() == 'ok':  # A refusal can exit 0 too
            return
    raise Failed(said.strip())


def paste(pins, address, terminals, *entries):
    known = set(terminals.lower().split(',')) - {'', *WRAPPERS}
    for at, entry in enumerate(entries):
        if at:
            time.sleep(READ)
        copy(pins, entry)
        if not address:
            continue
        try:
            window = focused(address)
            if window:
                press_paste(window, known)
        except (Failed, OSError, ValueError, KeyError) as why:
            print(f'copied, not pasted: {why}', file=sys.stderr)
            return NOT_PASTED
    return 0


def main(folder, action, *rest):
    os.umask(0o077)
    pins = Pins(Path(folder))
    if action == 'paste':
        return paste(pins, *rest)
    if action == 'copy':
        return copy(pins, *rest)
    if action == 'show':
        return print(json.dumps(show(pins, *rest)))
    if action == 'card':
        return card(pins, *rest)
    if action == 'open':
        return open_link(pins, *rest)
    with open(pins.folder / '.lock', 'w') as lock:  # One at a time, as each writes the index whole
        fcntl.flock(lock, fcntl.LOCK_EX)
        if action == 'list':
            entries, previews = history(), pins.previews()
            print(json.dumps({'entries': entries, 'pins': [f'{pin}\t{preview}' for pin, preview in previews.items()],
                              'held': held(entries, previews), 'files': files(pins, entries, previews)}))
        elif action == 'wipe':
            run('cliphist', 'wipe')
        else:
            {'pin': pin, 'unpin': unpin, 'delete': delete}[action](pins, *rest)


if __name__ == '__main__':
    try:
        sys.exit(main(*sys.argv[1:]))
    except (Failed, OSError) as why:
        sys.exit(f'clipboard: {why}')
