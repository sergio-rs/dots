#!/usr/bin/env python3
"""The shell's manga reader's way to Kavita (services/Reader.qml): it brings a volume's pages and writes how far it's read.

    kavita_reader.py read <Kavita URL> <chapter id, or series:<series id> for the one to go on with>
    kavita_reader.py send <Kavita URL>

read runs while the volume is open, until its stdin closes, and prints one JSON object a line. The first is {"state",
"error"} (homeserver.py's states) and, when "ok", "chapter": {"id", "seriesId", "libraryId", "volumeId", "title",
"subtitle", "pages", "page" (where it was left, from 0; the first page of one read to the end), "rtl", "sizes": [[width,
height]], "pairs": [the first page of the spread each page is in], "next" (the chapter after it, or 0)}, "folder" and
"files" (the pages already in it, each named by its number) and "offline" (Kavita didn't answer: the volume as it was
last opened). Then {"file": page} for a page that came, {"gone": [pages]} for those let go to stay under CAP, {"bad":
page} for one Kavita can't give, {"saved": page} or {"kept": page} (Kavita can't be reached) for a write, and
{"elsewhere": page} when another device has read on in it meanwhile.
It takes {"page": n} (now shown; with "was", the page the shell showed before this answered), {"done": true} (gone past
the last page), and, to an "elsewhere", {"stay": true} or {"follow": true}.
send writes what earlier reads couldn't, and answers {"left": how many still wait}.

How far it's read, which nothing else checks:
- Each page shown is saved, forwards or back, as Kavita's own web reader does. Only {"done"} saves the page count, which
  is what Kavita calls read. Opening a volume writes nothing.
- A page is on the disk (KEPT) before anything is sent, and leaves it once Kavita has it. The work is done in a child of
  the process the shell starts, so a shell that stops or is killed takes neither the page nor the write with it.
- Before each write Kavita is asked where the volume is. Any page but the one it had when last asked is another device's:
  nothing is written over it. If it came later than the page here it's taken; else the reader is asked (elsewhere), and
  until it answers its pages wait on the disk.

The pages are kept on the disk, the nearest ones ahead first, at most CAP of them in all, so a volume opened before reads
with no server. The key stays in this process, as library.py's does.
"""
import fcntl
import hashlib
import http.client
import json
import os
import shutil
import sys
import threading
import time
import urllib.parse
from datetime import datetime, timezone
from pathlib import Path

from homeserver import Failure, fetch, secret
from library import CACHE, Kavita, store

PAGES = CACHE.parent / 'reader'
KEPT = Path(os.environ.get('XDG_STATE_HOME') or Path.home() / '.local/state') / 'quickshell/user/reading'
CAP = 1024 ** 3  # Bytes of pages on the disk
FETCHERS = 3  # Pages fetched at once: all of them the nearest NEAR, one the rest of the volume
NEAR = 10
BEHIND = 4  # A page behind counts as this many ahead
RETRY = 5  # Seconds between tries while Kavita doesn't answer
UNPACKING = 120  # Seconds: Kavita unpacks a volume whole before it says a word about it, some 16 s for one of 1.6 GB
IMAGE = 60
WRITING = 30  # One given up on may still land, over a later one
BUSY = (429, 502, 503, 504)  # Kavita, or what is in front of it, is away for a moment: no word about the page itself
GONE = (400, 404)
TRIES = 3  # For a page Kavita answers with an error
RTL, MANGA = 1, 0  # Kavita's ReadingDirection and LibraryType
IDS = ('libraryId', 'seriesId', 'volumeId')
printing = threading.Lock()


def say(**answer):
    with printing:
        try:
            print(json.dumps(answer), flush=True)
        except OSError:  # The shell is gone; what it left to write still goes
            pass


def when(text):
    """Kavita's date, in UTC with or without saying so, as a time."""
    try:
        date = datetime.fromisoformat((text or '').replace('Z', '+00:00'))
        return (date if date.tzinfo else date.replace(tzinfo=timezone.utc)).timestamp()
    except (ValueError, OverflowError):
        return 0


def spreads(sizes, pages):
    """The first page of the spread each page is in: the cover alone, then two by two; a picture that is a spread already is
    alone, and so is the page left without its other half."""
    wide = [width > height for width, height in sizes] + [False] * (pages - len(sizes))
    first, page = list(range(pages)), 1
    while page < pages:
        if page + 1 < pages and not wide[page] and not wide[page + 1]:
            first[page + 1] = page
            page += 1
        page += 1
    return first


class Server:
    def __init__(self, base):
        self.base, self.login = base.rstrip('/'), None
        self.name = hashlib.sha256(self.base.encode()).hexdigest()[:8]  # A chapter's number means nothing to another Kavita

    def fetch(self, path, body=None, timeout=6):
        """An answer's body and what kind it is. When its token has run out, with a new one."""
        for again in (True, False):
            self.login = login = self.login or Kavita(self.base)
            try:
                return fetch(self.base + path, login.headers, None if body is None else json.dumps(body).encode(), timeout=timeout)
            except http.client.HTTPException:
                raise Failure('unreachable', "Kavita's answer was cut short")
            except Failure as failure:
                if failure.code != 401 or not again:
                    raise
                self.login = None

    def get(self, path, timeout=6):
        try:
            return json.loads(self.fetch(path, timeout=timeout)[0] or b'null')
        except ValueError:
            raise Failure('unreachable', 'Kavita answered something else')


class Elsewhere(Exception):
    """Another device has moved the volume."""
    def __init__(self, page):
        super().__init__(page)
        self.page = page


class Volume:
    def __init__(self, server, chapter):
        self.server, self.chapter = server, int(chapter)
        self.name = f'{server.name}-{self.chapter}'
        self.folder, self.file = PAGES / self.name, KEPT / f'{self.name}.json'
        self.turned = threading.Condition()  # Over all of the below
        self.closing = self.offline = False
        self.at = self.opened = 0
        self.seen = None  # The page Kavita had when last asked
        self.waiting = None  # The newest page not sent, as it is in self.file
        self.elsewhere = None  # The page another device took it to, until the reader says which of the two holds
        self.here, self.taken, self.failed = {}, set(), {}  # The pages on the disk with their bytes, those on their way, tries that failed

    def lock(self, seconds):
        """Alone with this volume until the process ends: the shell opens it again as its last reader still waits for Kavita
        to unpack it, or for its last write."""
        self.locked = open(Path(os.environ['XDG_RUNTIME_DIR']) / f'quickshell-reading-{self.name}.lock', 'w')
        until = time.monotonic() + seconds
        while True:
            try:
                fcntl.flock(self.locked, fcntl.LOCK_EX | fcntl.LOCK_NB)
                return True
            except BlockingIOError:
                if time.monotonic() > until:
                    return False
                time.sleep(0.05)

    # Where it is

    def write(self, path, text):
        try:
            store(path, text.encode())
        except OSError:  # A full disk: Kavita is still told
            pass

    def forget(self):
        self.waiting = None
        try:
            self.file.unlink(missing_ok=True)
        except OSError:
            pass

    def left(self):
        try:
            return json.loads(self.file.read_text())
        except (OSError, ValueError):
            return None

    def saw(self, page):
        self.seen = page
        if self.folder.is_dir():
            self.write(self.folder / 'seen', str(page))

    def there(self):
        found = self.server.get(f'/api/Reader/get-progress?chapterId={self.chapter}') or {}
        return found.get('pageNum') or 0, when(found.get('lastModifiedUtc'))

    def settle(self):
        """Where Kavita has it against the page an earlier read couldn't send: the page to open at."""
        page, moved = self.there()
        left = self.left()
        if left is None:
            self.saw(page)
        elif page in (left['seen'], left['page']):
            self.saw(page)
            self.waiting, page = left, left['page']
        elif moved > left['at']:
            self.saw(page)
            self.forget()
        else:
            self.elsewhere, self.seen, self.waiting, page = page, left['seen'], left, left['page']
        return page

    def send(self, entry):
        page, _ = self.there()
        if page not in (self.seen, entry['page']):
            raise Elsewhere(page)
        if page != entry['page']:
            self.server.fetch('/api/Reader/progress', {**{key: entry[key] for key in IDS}, 'chapterId': self.chapter, 'pageNum': entry['page']}, WRITING)
        self.saw(entry['page'])

    def keep(self, page):
        self.waiting = {**{key: self.info[key] for key in IDS}, 'page': page, 'at': time.time(), 'seen': self.seen}
        self.write(self.file, json.dumps(self.waiting))

    def turn(self, page, was=None):
        with self.turned:
            self.at = min(page, self.info['pages'] - 1)
            if was is not None and was != self.opened and self.elsewhere is None:
                self.elsewhere, self.seen = self.opened, was
                say(elsewhere=self.elsewhere)
            self.keep(page)
            self.turned.notify_all()

    def answer(self, stay):
        with self.turned:
            if self.elsewhere is None:
                return
            self.saw(self.elsewhere)
            if stay:
                self.keep(self.waiting['page'] if self.waiting else self.at)
            else:
                self.at = min(self.elsewhere, self.info['pages'] - 1)
                self.forget()
            self.elsewhere = None
            self.turned.notify_all()

    def save(self):
        """Sends the newest page, over and over, until the volume closes and none can go."""
        while True:
            with self.turned:
                self.turned.wait_for(lambda: self.closing or self.waiting and self.elsewhere is None, RETRY if self.offline else None)
                entry = self.waiting if self.elsewhere is None else None
                if entry is None and self.closing:
                    return
            try:
                if entry:
                    self.send(entry)
                elif self.offline:  # Opened with no server and not turned since: is it back?
                    page, _ = self.there()
                    if page != self.seen:
                        raise Elsewhere(page)
                else:
                    continue
            except Elsewhere as moved:
                with self.turned:
                    self.offline = False
                    self.elsewhere = moved.page
                say(elsewhere=moved.page)
            except Failure:
                say(kept=self.at)
                with self.turned:
                    if self.closing:
                        return
                    self.turned.wait(RETRY)
            else:
                with self.turned:
                    self.offline = False
                    if entry and self.waiting is entry:
                        self.forget()
                say(saved=entry['page'] if entry else self.at)

    # The volume and its pages

    def open(self):
        """The chapter as Kavita gives it, or as it was last opened when Kavita can't be reached."""
        try:
            info = self.ask()
            page = self.settle()
        except Failure as failure:
            if failure.state != 'unreachable' or failure.code in GONE or not (self.folder / 'info.json').exists():
                raise
            info, left = json.loads((self.folder / 'info.json').read_text()), self.left()
            self.offline, self.seen, self.waiting = True, int((self.folder / 'seen').read_text()), left
            page = left['page'] if left else self.seen
        else:
            try:
                had = json.loads((self.folder / 'info.json').read_text())
            except (OSError, ValueError):
                had = {}
            if any(had.get(key) != info[key] for key in ('file', 'pages', 'sizes')):  # New here, or its file has changed since
                shutil.rmtree(self.folder, ignore_errors=True)
            if had != info:
                store(self.folder / 'info.json', json.dumps(info).encode())
            self.saw(self.seen)
        os.utime(self.folder)
        self.info = info
        self.here = {int(path.name): path.stat().st_size for path in self.folder.iterdir() if path.name.isdigit()}
        self.others = sorted((path for path in PAGES.iterdir() if path.is_dir() and path != self.folder), key=lambda path: path.stat().st_mtime)
        self.sizes = {path: sum(file.stat().st_size for file in path.iterdir()) for path in self.others}
        read = page >= info['pages']  # Again, from its start
        self.at = self.opened = 0 if read else page
        with self.turned:
            self.room(0)
        say(state='ok', error='', chapter={**{key: value for key, value in info.items() if key != 'file'}, 'page': self.at},
            folder=str(self.folder), files=sorted(self.here), offline=self.offline)
        if self.elsewhere is not None:
            say(elsewhere=self.elsewhere)

    def ask(self):
        get = self.server.get
        about = get(f'/api/Reader/chapter-info?chapterId={self.chapter}&includeDimensions=true', UNPACKING)
        library, series, volume, pages = about['libraryId'], about['seriesId'], about['volumeId'], about['pages']
        if not pages:
            raise Failure('unreachable', 'Kavita found no pages in it')
        profile = get(f'/api/reading-profile/{library}/{series}') or {}
        # The profile Kavita starts with says left to right for all: a manga library with only that one is read right to left
        rtl = profile.get('readingDirection') == RTL or profile.get('kind') == 0 and get(f'/api/Library/type?libraryId={library}') == MANGA
        after = get(f'/api/Reader/next-chapter?seriesId={series}&volumeId={volume}&currentChapterId={self.chapter}')
        sizes = [[size['width'], size['height']] for size in about.get('pageDimensions') or []]
        return {'id': self.chapter, 'seriesId': series, 'volumeId': volume, 'libraryId': library, 'title': about.get('seriesName') or '',
                'subtitle': about.get('subtitle') or '', 'pages': pages, 'rtl': rtl, 'sizes': sizes, 'pairs': spreads(sizes, pages),
                'next': max(0, after or 0), 'file': about.get('fileName')}

    def rank(self, page):
        """How soon a page is wanted, the lowest first."""
        return page - self.at if page >= self.at else (self.at - page) * BEHIND

    def room(self, size, rank=0):
        """Lets go of the volumes read longest ago, then of this one's pages wanted after this rank, until size more bytes
        fit under CAP. Whether they do."""
        gone = []
        while sum(self.here.values()) + sum(self.sizes.values()) + size > CAP:
            if self.others:
                old = self.others.pop(0)
                self.sizes.pop(old)
                shutil.rmtree(old, ignore_errors=True)
                continue
            last = max(self.here, key=self.rank, default=None)
            if last is None or self.rank(last) <= max(rank, 1):  # What shows stays, whatever its size
                break
            self.here.pop(last)
            (self.folder / str(last)).unlink(missing_ok=True)
            gone.append(last)
        if gone:
            say(gone=gone)
        return sum(self.here.values()) + sum(self.sizes.values()) + size <= CAP or rank <= 1

    def wanted(self, fetcher):
        missing = [page for page in range(self.info['pages'])
                   if page not in self.here and page not in self.taken and self.failed.get(page, 0) < TRIES]
        page = min(missing, key=self.rank, default=None)
        if page is None or fetcher and self.rank(page) >= NEAR:
            return None
        size = max(self.here.values(), default=0)
        return page if self.room(size * (len(self.taken) + 1), self.rank(page)) else None

    def fetch(self, fetcher):
        while True:
            with self.turned:
                while (page := self.wanted(fetcher)) is None:
                    self.turned.wait()
                self.taken.add(page)
            try:
                # The one address Kavita takes the key in alone (as its sign-in, library.py); it never leaves this process
                key = urllib.parse.quote(secret('kavita'))
                data, kind = self.server.fetch(f'/api/Reader/image?chapterId={self.chapter}&page={page}&apiKey={key}', timeout=IMAGE)
                if not data or kind.startswith('text/') or kind == 'application/json':
                    raise Failure('unreachable', 'not a picture', 404)
                store(self.folder / str(page), data)
            except (Failure, OSError) as failure:
                with self.turned:
                    self.taken.discard(page)
                    if getattr(failure, 'code', None) and failure.code not in BUSY:  # Kavita is there, and can't give this one
                        self.failed[page] = self.failed.get(page, 0) + 1
                        if self.failed[page] == TRIES:
                            say(bad=page)
                    self.turned.wait_for(lambda: False, RETRY)  # All of it, whatever is turned meanwhile
                continue
            with self.turned:
                self.taken.discard(page)
                self.here[page] = len(data)
            say(file=page)


def read(base, chapter):
    server = Server(base)
    if chapter.startswith('series:'):
        chapter = server.get(f'/api/Reader/continue-point?seriesId={int(chapter[7:])}')['id']
    volume = Volume(server, chapter)
    if not volume.lock(UNPACKING + WRITING):
        raise Failure('unreachable', 'the reader that had it open is still at work')
    volume.open()
    saver = threading.Thread(target=volume.save)
    saver.start()
    for fetcher in range(FETCHERS):
        threading.Thread(target=volume.fetch, args=(fetcher,), daemon=True).start()
    for line in sys.stdin:  # Until the shell closes it, or is gone
        command = json.loads(line)
        if 'stay' in command or 'follow' in command:
            volume.answer('stay' in command)
        else:
            volume.turn(volume.info['pages'] if command.get('done') else command['page'], command.get('was'))
    with volume.turned:
        volume.closing = True
        volume.turned.notify_all()
    saver.join()


def gone(server, chapter):
    """Whether Kavita, there and signed in to, has the volume no more: what it can't write just now it may later."""
    try:
        server.get(f'/api/Reader/chapter-info?chapterId={chapter}', UNPACKING)
    except Failure as failure:
        return server.login is not None and failure.code in GONE
    return False


def send(base):
    server, left = Server(base), 0
    for file in KEPT.glob(f'{server.name}-*.json'):
        volume = Volume(server, file.stem.split('-')[1])
        if not volume.lock(0):  # Being read, which sends it
            continue
        try:
            volume.settle()
            if volume.elsewhere is None and volume.waiting:
                volume.send(volume.waiting)
                volume.forget()
        except Failure as failure:
            if failure.code in GONE and gone(server, volume.chapter):
                volume.forget()
        except Elsewhere:
            pass
        left += file.exists()
    say(state='ok', error='', left=left)


def main(args):
    if len(args) != {'read': 3, 'send': 2}.get(args[0] if args else ''):
        sys.exit(__doc__)
    child = os.fork()
    if child:
        sys.exit(os.waitstatus_to_exitcode(os.waitpid(child, 0)[1]) != 0)
    os.setsid()
    try:
        {'read': read, 'send': send}[args[0]](*args[1:])
    except Failure as failure:
        say(state=failure.state, error=failure.error)
    except OSError as error:
        say(state='unreachable', error=f"its pages can't be kept on the disk ({error.strerror})")
    except Exception as error:
        say(state='unreachable', error=f'Kavita answered something else ({type(error).__name__})')
    finally:
        os._exit(0)  # Not waiting for a page still on its way


if __name__ == '__main__':
    main(sys.argv[1:])
