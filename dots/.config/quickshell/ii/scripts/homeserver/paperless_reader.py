#!/usr/bin/env python3
"""The shell's document reader's way to Paperless: it brings a document's file and draws the pages that are wanted.

    paperless_reader.py read <Paperless URL> <document id>

It runs while the document is open, until its stdin closes, and prints one JSON object a line. The first is {"state",
"error"} and, when "ok", "pages": [[width, height]], each page's size in points as it is shown ([0, 0] is one not known). The
states are homeserver.py's, "not_installed" (no poppler) and "unsupported" (a file with no pages to show, "error" says
why); it ends after any but "ok".
It takes {"want": [page], "width": px}, the pages to draw, from 0 and the one needed most first, at that many pixels
wide, the KEEP - DRAWERS first of them. Each want takes the place of the one before: what is no longer in it and not begun
is not drawn. Then {"page", "width" (as it was asked), "path"} for each of them once it is there, at once when it was
drawn before, or {"bad": page} for one that can't be drawn.

The file is Paperless's PDF of it, or the original where it made none; a picture is its own one page, of a size not known.
It stays in library.py's cache, for its prune() to let go, named by its checksum: Paperless names no version of what it
sends, and its Last-Modified moves with each edit of a title. The pictures are this run's alone and go as it ends, as
drawing one again takes less than fetching a cover. The token stays in this process, as library.py's do.
"""
import hashlib
import http.client
import json
import mimetypes
import os
import re
import secrets
import shutil
import signal
import subprocess
import sys
import threading
from pathlib import Path

import homeserver
from homeserver import Failure
from library import CACHE, Paperless, filed, private, prune, store, used

FILES, PICTURES = CACHE / 'paperless-files', CACHE / 'paperless-pages'
KEEP = 60  # Pictures on the disk
DRAWERS = 2  # Pages drawn at once
WIDEST, TALLEST = 4096, 8192  # Pixels of a picture: a till receipt can be very long
PATIENCE = 20  # Seconds poppler has for a page, or to open the file: a scan can be made to take it forever
DOWNLOAD = 60  # Seconds Paperless may go without sending more of the file


def say(**answer):
    try:
        print(json.dumps(answer), flush=True)
    except OSError:  # The shell is gone, and closes stdin with it
        pass


def kept(paperless, id):
    """The document's file in the cache and its name there: as an earlier run left it, or None when it has to be downloaded."""
    about = paperless.get(f'/documents/{id}/', fields='versions,archived_file_name')
    versions = about.get('versions') or []  # None before Paperless 3
    if len(versions) == 1 and not about.get('archived_file_name'):
        checksum = versions[0]['checksum']  # The original's, which spares asking for the metadata: up to 0.7 s
    else:
        about = paperless.get(f'/documents/{id}/metadata/')
        checksum = about.get('archive_checksum') or about['original_checksum']
    server = hashlib.sha256(paperless.base.encode()).hexdigest()[:8]  # A document's number means nothing to another Paperless
    name = f'{server}-{id}-{filed(checksum)[:16]}'
    for path in FILES.glob(f'{name}.*'):
        os.utime(path)
        path.chmod(0o600)  # It may be from before they were private
        return path, name
    return None, name


class Document:
    def __init__(self):
        self.changed = threading.Condition()  # Over all of the below
        self.run_name = secrets.token_hex(4)  # No two runs share a picture
        self.file = None  # Held open, so that another run's prune() can't take it from under this one
        self.picture = ''  # The file itself, when it is one
        self.pages = []
        self.want = []  # (page, width), the one needed most first
        self.drawn, self.drawing, self.bad = {}, set(), set()  # drawn: their files, the ones wanted longest ago first
        self.running = set()  # The processes it waits for: poppler's and the keyring's

    def open(self, base, id):
        if not (shutil.which('pdfinfo') and shutil.which('pdftoppm')):
            raise Failure('not_installed', 'poppler is not installed')
        paperless = Paperless(base, self.run)
        private(FILES)
        private(PICTURES)
        path, name = kept(paperless, id)
        if path is None:
            path = self.download(paperless, id, name)
        used.add(path)
        self.file = path.open('rb')
        if path.suffix == '.pdf':
            self.pages = self.sizes()
        else:
            self.pages, self.picture = [[0, 0]], str(path)
        say(state='ok', error='', pages=self.pages)
        for _ in range(DRAWERS):
            threading.Thread(target=self.draw, daemon=True).start()

    def download(self, paperless, id, name):
        try:
            data, kind = homeserver.fetch(f'{paperless.base}/api/documents/{id}/download/', paperless.headers, timeout=DOWNLOAD)
        except http.client.HTTPException:
            raise Failure('unreachable', "Paperless's answer was cut short")
        if kind != 'application/pdf' and not kind.startswith('image/'):
            raise Failure('unsupported', "it isn't a PDF or a picture")
        path = FILES / (name + (mimetypes.guess_extension(kind) or '.picture'))
        self.put(data, path)
        return path

    def put(self, data, path):
        with self.changed:  # Not left half written by end()
            store(FILES / self.run_name, data)  # Another run may be bringing the same file
            (FILES / self.run_name).replace(path)

    def run(self, command, timeout, capture_output=True, **options):
        """subprocess.run, of a process that end() stops; one that takes longer than timeout fails."""
        with self.changed:
            process = subprocess.Popen(command, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.PIPE, **options)
            self.running.add(process)
        try:
            said, errors = process.communicate(timeout=timeout)
        except subprocess.TimeoutExpired:
            process.kill()
            said, errors = process.communicate()
        with self.changed:
            self.running.discard(process)
        return subprocess.CompletedProcess(command, process.returncode, said, errors)

    def poppler(self, *command):
        """How one of its commands ended and what it said."""
        done = self.run(command, PATIENCE, env={**os.environ, 'LC_ALL': 'C'}, pass_fds=[self.file.fileno()])
        return done.returncode, done.stdout.decode(errors='replace'), done.stderr.decode(errors='replace')

    def sizes(self):
        code, said, errors = self.poppler('pdfinfo', '-f', '1', '-l', '1000000', f'/dev/fd/{self.file.fileno()}')
        if 'Incorrect password' in errors:
            raise Failure('unsupported', "it's locked with a password")
        # The last of each: the document's own title comes before them, and can say anything
        count = re.findall(r'^Pages: +(\d+)$', said, re.M)
        sizes = {int(page): [float(width), float(height)]
                 for page, width, height in re.findall(r'^Page +(\d+) size: +([\d.e+-]+) x ([\d.e+-]+) pts', said, re.M)}
        if code or not count or not any(map(any, sizes.values())):
            raise Failure('unsupported', 'the file is damaged')
        turned = {int(page) for page, turn in re.findall(r'^Page +(\d+) rot: +(\d+)$', said, re.M) if turn in ('90', '270')}
        return [sizes.get(page, [0, 0])[::-1 if page in turned else 1] for page in range(1, int(count[-1]) + 1)]

    def ask(self, want, width):
        with self.changed:
            self.want = list(dict.fromkeys((page, width) for page in want))[:KEEP - DRAWERS]
            for key in self.want:
                if key in self.drawn:
                    path = self.drawn.pop(key)
                    try:
                        os.utime(path)
                    except FileNotFoundError:  # Pruned by another run: it is drawn again
                        continue
                    self.drawn[key] = path
                if key in self.drawn or key in self.bad:
                    self.tell(key)
            self.changed.notify_all()

    def tell(self, key):
        page, width = key
        if key in self.bad:
            say(bad=page)
        else:
            say(page=page, width=width, path=self.drawn[key])

    def next(self):
        return next((key for key in self.want if key not in self.drawn and key not in self.drawing and key not in self.bad), None)

    def draw(self):
        while True:
            with self.changed:
                while (key := self.next()) is None:
                    self.changed.wait()
                self.drawing.add(key)
                self.make_room()
            try:
                made = self.picture_of(*key)
            except OSError:  # The disk is full, or poppler was taken off
                made = None
            with self.changed:
                self.drawing.discard(key)
                if made:
                    self.drawn[key] = made
                else:
                    self.bad.add(key)
                if key in self.want:
                    self.tell(key)

    def make_room(self):
        over = len(self.drawn) + len(self.drawing) - KEEP
        for key in [key for key in self.drawn if key not in self.want][:max(0, over)]:
            path = self.drawn.pop(key)
            if path != self.picture:
                Path(path).unlink(missing_ok=True)

    def picture_of(self, page, width):
        """The page as a file, or None when it can't be drawn."""
        if self.picture:
            if page != 0:
                return None
            try:
                os.utime(self.picture)
            except FileNotFoundError:  # Pruned by another run, though this one still holds it open
                self.file.seek(0)
                self.put(self.file.read(), Path(self.picture))
            return self.picture
        across, down = self.pages[page] if 0 <= page < len(self.pages) else (0, 0)
        if not across or not down:
            return None
        scale = min(width, WIDEST, TALLEST * across / down) / across
        path = PICTURES / f'{self.run_name}-{page}-{width}.jpg'
        partial = path.with_suffix('.part.jpg')
        # Without -scale-dimension-before-rotation, poppler takes the two for those of a turned page before it is turned
        code, _, _ = self.poppler('pdftoppm', '-q', '-f', str(page + 1), '-l', str(page + 1), '-singlefile', '-cropbox',
                                  '-scale-dimension-before-rotation', '-scale-to-x', str(max(1, round(across * scale))),
                                  '-scale-to-y', str(max(1, round(down * scale))), '-jpeg', '-jpegopt', 'quality=92',
                                  f'/dev/fd/{self.file.fileno()}', str(partial.with_suffix('')))
        with self.changed:
            if code:
                partial.unlink(missing_ok=True)
                return None
            partial.replace(path)
        return str(path)

    def end(self):
        """Leaves nothing of this run's but the file, and ends it from whichever thread. The lock is never let go again, so
        nothing is begun or put in its place meanwhile."""
        self.changed.acquire()
        try:
            for process in list(self.running):
                process.kill()
                process.wait()
            for path in PICTURES.glob(f'{self.run_name}-*'):
                path.unlink(missing_ok=True)
            if used:
                prune()
        finally:
            os._exit(0)  # Not waiting for a download


def opening(document, base, id):
    try:
        document.open(base, id)
        return
    except Failure as failure:
        say(state=failure.state, error=failure.error)
    except OSError as error:
        say(state='unreachable', error=f"it can't be kept on the disk ({error.strerror})")
    except Exception as error:
        say(state='unreachable', error=f'Paperless answered something else ({type(error).__name__})')
    document.end()


def main(args):
    if len(args) != 3 or args[0] != 'read' or not args[2].isdigit():
        sys.exit(__doc__)
    os.umask(0o077)  # What it writes is the user's alone, poppler's pictures too
    document = Document()
    signal.signal(signal.SIGTERM, lambda *_: document.end())  # How the shell stops a process it doesn't wait for
    threading.Thread(target=opening, args=(document, *args[1:]), daemon=True).start()
    try:
        for line in sys.stdin:  # Read from the start, so that it ends at once in the middle of a download too
            document.ask(**json.loads(line))
    finally:
        document.end()


if __name__ == '__main__':
    main(sys.argv[1:])
