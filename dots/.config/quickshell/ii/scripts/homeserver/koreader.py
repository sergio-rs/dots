#!/usr/bin/env python3
"""Opens a book of Kavita's in KOReader, at the page it was left on any device.

    koreader.py <Kavita URL> <chapter id, or series:<series id> for the one to go on with> <dark|light>

Prints one JSON object, {"state", "error"}: homeserver.py's states, "not_installed" (no KOReader on this machine), "open"
(it's open already) or "ok", and then becomes KOReader, so it ends as KOReader does. The last two carry the "chapter", and
"ok" what to say if KOReader ends before it shows a window, "stopped".

KOReader is a Kavita client of its own (its progress sync, which Kavita answers): it alone asks for the place and sends
it, ten seconds after a page is turned and as it closes. What it couldn't send it queues, and would send whatever
happened since, over a later place too: so each start takes the queue from it first, and sends what is still the latest
(settle_queue). For the same reason a book opens only while Kavita answers, and takes KOReader's key. Kavita knows a book
by its file's hash, so the file is the one Kavita has, byte for byte, in a folder of that hash's: KOReader keeps the hash
with the path.

Its settings folder (KO_HOME) is the shell's own, ~/.local/state/quickshell/user/koreader: a KOReader opened by hand
keeps its own. Its look is written the first time and is the reader's from then on. The sync's settings hold a key to
Kavita in plain text, as KOReader has no keyring: one made for it alone (the keyring's kavita-koreader), so it can be
taken back alone, in a folder only this user can read. Without one nothing opens here ("not_configured").
"""
import fcntl
import json
import os
import re
import shutil
import sys
import urllib.parse
from pathlib import Path

import kavita_reader
from homeserver import Failure, fetch, secret
from library import CACHE, store

BOOKS = CACHE.parent / 'books'
KEPT = 20  # Books on the disk, the last ones opened
DOWNLOAD = 60
PLACE = ('document', 'progress', 'percentage', 'device', 'device_id')  # What KOReader sends of one
HOME = Path(os.environ.get('XDG_STATE_HOME') or Path.home() / '.local/state') / 'quickshell/user/koreader'

# KOReader takes a machine with this file for a Kobo, whose firmware has one of the same name, and stops: Arch's package
# hwdetect has it too. A patch of the user's (KOReader's own way to be changed, in its settings folder, where an update
# leaves it alone), run before it looks because of the 1 in its name, hides the file from it.
HWDETECT = Path('/usr/bin/hwdetect')
NOT_A_KOBO = '''-- See koreader.py, in the shell's scripts/homeserver, which writes this
local lfs = require("libs/libkoreader-lfs")
local attributes = lfs.attributes
lfs.attributes = function(path, ...)
    if path ~= "/usr/bin/hwdetect" then return attributes(path, ...) end
end
'''


def lua(value):
    if isinstance(value, dict):
        return '{ ' + ', '.join(f'[{json.dumps(key)}] = {lua(item)}' for key, item in value.items()) + ' }'
    if isinstance(value, list):
        return '{ ' + ', '.join(map(lua, value)) + ' }'
    return json.dumps(value, ensure_ascii=False)


def koreader(address, path, body=None):
    """What KOReader itself would ask Kavita, at the address with its key in it."""
    data = None if body is None else json.dumps(body).encode()
    return fetch(address + path, {'Content-Type': 'application/json'}, data, method='PUT' if data else 'GET')


def queued(text):
    """The latest place of each book in KOReader's queue; None for a queue written in some other way."""
    string = r'"(?:[^"\\]|\\[\s\S])*"'
    flat = re.sub(rf'\["metadata"\] = \{{(?:{string}|[^"{{}}])*\}}', '', text)  # Titles and names, when it's asked to send them
    entries = [dict(re.findall(rf'\["(\w+)"\] = ({string}|[-+.\de]+)', entry)) for entry in re.findall(rf'\{{((?:{string}|[^"{{}}])*)\}}', flat)]
    try:
        places = [{name: json.loads(entry[name]) for name in ('queued_at', *PLACE)} for entry in entries]
    except (KeyError, ValueError):
        return None
    return {place['document']: place for place in sorted(places, key=lambda place: place['queued_at'])}.values()


def settle_queue(server, address):
    queue = HOME / 'settings/kosync_queue.lua'
    if not queue.exists():
        return
    fcntl.flock(os.open(HOME, os.O_RDONLY), fcntl.LOCK_EX)  # From another book that starts, until this one is KOReader
    while queue.exists():
        text = queue.read_text()
        places = queued(text)
        if not places:  # KOReader's to send, as it would
            return
        for place in places:
            folder = max(BOOKS.glob(f'{server.name}-*-{place["document"].upper()}'), key=lambda found: found.stat().st_mtime, default=None)
            if folder is None:  # One of long ago
                continue
            try:
                there = server.get(f'/api/Reader/get-progress?chapterId={folder.name.split("-")[1]}') or {}
                if place['queued_at'] > kavita_reader.when(there.get('lastModifiedUtc')):
                    # A PDF's place is a number, which Kavita refuses and KOReader sends as text
                    koreader(address, '/syncs/progress', {**{name: place[name] for name in PLACE}, 'progress': str(place['progress'])})
            except Failure as failure:
                if failure.code not in kavita_reader.GONE:  # Else the book is no more in Kavita
                    raise
        if queue.read_text() == text:  # Else a book open in KOReader has queued one more
            queue.unlink()


def settle(address, dark):
    HOME.mkdir(parents=True, exist_ok=True)
    HOME.chmod(0o700)
    look = HOME / 'settings.reader.lua'
    if not look.exists():  # Two pages side by side, as a book open on the desk
        store(look, ('return ' + lua({
            'quickstart_shown_version': 999999999999, 'color_rendering': True, 'night_mode': dark, 'document_metadata_folder': 'dir',
            'home_dir': str(BOOKS), 'cre_font': 'Noto Serif', 'copt_font_size': 14, 'copt_visible_pages': 2,
            'copt_h_page_margins': [70, 70], 'copt_line_spacing': 120, 'copt_status_line': 1, 'reader_footer_mode': 0})).encode())
    sync = HOME / 'settings/kosync.lua'
    if not sync.exists() or json.dumps(address) not in sync.read_text():
        store(sync, ('return ' + lua({'settings': {
            'custom_server': address, 'username': 'kavita', 'userkey': 'in-the-address', 'auto_sync': True, 'pages_before_update': 1,
            'sync_forward': 2, 'sync_backward': 2, 'checksum_method': 0}})).encode())  # 2: to another device's place without asking
    sync.chmod(0o600)
    store(HOME / 'patches/1-not-a-kobo.lua', NOT_A_KOBO.encode())


def file(server, chapter):
    """The chapter's file, from the disk when it's the size of Kavita's."""
    about = server.get(f'/api/Chapter?chapterId={chapter}')['files'][0]
    if not about.get('koreaderHash'):
        raise Failure('not_configured', "Kavita has no KOReader hash of it, which a scan of its library makes")
    folder = BOOKS / f'{server.name}-{chapter}-{about["koreaderHash"].upper()}'
    path = folder / Path(about['filePath']).name
    if not path.exists():
        store(path, server.fetch(f'/api/Download/chapter?chapterId={chapter}', timeout=DOWNLOAD)[0])
    os.utime(folder)
    for old in sorted(BOOKS.iterdir(), key=lambda found: found.stat().st_mtime)[:-KEPT]:
        shutil.rmtree(old)
    return path


def main(base, asked, look):
    os.umask(0o077)  # KOReader's too: it writes its settings again as it closes
    if not shutil.which('koreader'):
        raise Failure('not_installed', "KOReader isn't installed")
    address = f'{base.rstrip("/")}/api/koreader/{urllib.parse.quote(secret("kavita-koreader"), safe="")}'
    server = kavita_reader.Server(base)
    chapter = int(asked) if not asked.startswith('series:') else server.get(f'/api/Reader/continue-point?seriesId={int(asked[7:])}')['id']
    # Held by KOReader for as long as it runs
    lock = os.open(Path(os.environ['XDG_RUNTIME_DIR']) / f'quickshell-koreader-{server.name}-{chapter}.lock', os.O_CREAT | os.O_RDWR)
    try:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
    except BlockingIOError:
        return kavita_reader.say(state='open', error='', chapter=chapter)
    try:
        koreader(address, '/users/auth')
    except Failure as failure:
        if failure.code:
            raise Failure('rejected', f"Kavita refuses KOReader's key ({failure.code})")
        raise
    path = file(server, chapter)
    settle_queue(server, address)
    settle(address, look == 'dark')
    os.set_inheritable(lock, True)
    kavita_reader.say(state='ok', error='', chapter=chapter, stopped='KOReader stopped as it started' + (
        ". It may take this PC for a Kobo, because of the hwdetect package: the shell's fix for that may not suit this version of KOReader"
        if HWDETECT.exists() else ''))
    # What it prints can have the address it syncs with, and so the key
    nowhere = os.open(os.devnull, os.O_RDWR)
    for stream in range(3):
        os.dup2(nowhere, stream)
    os.execvpe('koreader', ['koreader', str(path)], {**os.environ, 'KO_HOME': str(HOME)})


if __name__ == '__main__':
    if len(sys.argv) != 4:
        sys.exit(__doc__)
    try:
        main(*sys.argv[1:])
    except Failure as failure:
        kavita_reader.say(state=failure.state, error=failure.error)
    except OSError as error:
        kavita_reader.say(state='failed', error=f"its file or KOReader's settings can't be written ({error.strerror})")
    except (KeyError, IndexError, TypeError, ValueError) as error:
        kavita_reader.say(state='unreachable', error=f'Kavita answered something else ({type(error).__name__})')
