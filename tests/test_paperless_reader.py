#!/usr/bin/env python3
"""The document reader's way to Paperless (scripts/homeserver/paperless_reader.py), against a fake Paperless and keyring,
drawing PDFs these tests write with the real poppler: the sizes a document opens with, the pages it draws and in which
order, how seldom it downloads, what it leaves on the disk, and what it says of a document it can't show. Every run is
also held to asking with GET alone and to keeping the token in its header.

Run with: python3 tests/run.py paperless_reader
"""
import json
import os
import resource
import shutil
import signal
import subprocess
import tempfile
import threading
import time
import unittest
import urllib.parse
from pathlib import Path

from bar_fakes import JsonServer, install_secret_tool

SCRIPTS = Path(__file__).resolve().parents[1] / 'dots/.config/quickshell/ii/scripts/homeserver'
TOKEN = 'paperless-reader-token'
# The script itself, with how many pictures it keeps and how long it waits for one cut to a test's size
RUN = '''import sys
sys.path.insert(0, %r)
import paperless_reader
paperless_reader.KEEP, paperless_reader.PATIENCE = %d, %f
paperless_reader.main(sys.argv[1:])
'''
# pdftoppm as it is, but that it writes down what it was asked and waits while there is a file named "wait"
POPPLER = '''#!/bin/sh
echo "$$ $*" >> "HOME/drawn.log"
while [ -e "HOME/wait" ]; do sleep 0.01; done
exec REAL "$@"
'''


def pdf(pages, locked=False, missing=()):
    """A PDF of blank pages, each (width, height, rotation); those missing are named in it and aren't there."""
    kids = [f'{number + 3 if number not in missing else 999} 0 R' for number in range(len(pages))]
    objects = ['<< /Type /Catalog /Pages 2 0 R >>', f'<< /Type /Pages /Kids [{" ".join(kids)}] /Count {len(pages)} >>']
    objects += [f'<< /Type /Page /Parent 2 0 R /MediaBox [0 0 {width} {height}] /Rotate {turn} /Resources << >> >>' for width, height, turn in pages]
    lock = ''
    if locked:
        objects.append(f'<< /Filter /Standard /V 1 /R 2 /P -4 /O <{"01" * 32}> /U <{"02" * 32}> >>')
        lock = f'/Encrypt {len(objects)} 0 R /ID [<{"03" * 16}> <{"03" * 16}>]'
    text, at = '%PDF-1.4\n', []
    for number, value in enumerate(objects, 1):
        at.append(len(text))
        text += f'{number} 0 obj\n{value}\nendobj\n'
    table = ''.join(f'{offset:010d} 00000 n \n' for offset in at)
    return (f'{text}xref\n0 {len(at) + 1}\n0000000000 65535 f \n{table}trailer\n<< /Size {len(at) + 1} /Root 1 0 R {lock} >>\n'
            f'startxref\n{len(text)}\n%%EOF\n').encode()


def picture_size(path):
    """A JPEG's width and height, from its frame header."""
    data, at = Path(path).read_bytes(), 2
    while data[at + 1] not in (0xC0, 0xC1, 0xC2):
        at += 2 + int.from_bytes(data[at + 2:at + 4])
    return int.from_bytes(data[at + 7:at + 9]), int.from_bytes(data[at + 5:at + 7])


A4 = (595, 842, 0)


class Paperless:
    """Document 5, as Paperless 3.6 gives it, or as an older one does, which lists no versions of it."""

    def __init__(self, data, kind='application/pdf', archived=None, versions=True):
        self.data, self.kind, self.checksum, self.archive = data, kind, 'a' * 64, 'b' * 64
        self.item = {'id': 5, 'title': 'Boiler manual', 'modified': '2026-12-01T10:00:00+01:00', 'original_file_name': 'boiler.pdf', 'archived_file_name': archived}
        self.versions, self.answers = versions, threading.Event()
        self.answers.set()
        self.elsewhere = ''  # Where a download is sent on to, or nowhere

    def __call__(self, method, path, headers, body):
        url = urllib.parse.urlsplit(path)
        if headers.get('Authorization') != f'Token {TOKEN}':
            return 401, {'detail': 'Invalid token.'}
        if url.path == '/api/documents/5/':
            versions = {'versions': [{'id': 5, 'checksum': self.checksum, 'is_root': True}]} if self.versions else {}
            fields = dict(urllib.parse.parse_qsl(url.query)).get('fields')
            return 200, {key: value for key, value in {**self.item, **versions}.items() if not fields or key in fields.split(',')}
        if url.path == '/api/documents/5/metadata/':
            return 200, {'original_checksum': self.checksum, 'archive_checksum': self.archive if self.item['archived_file_name'] else None}
        if url.path == '/api/documents/5/download/':
            self.answers.wait(20)
            if self.elsewhere:
                return 302, b'', 'text/plain', {'Location': self.elsewhere}
            return 200, self.data, self.kind
        return 404, {'detail': 'Not found.'}


class Reader:
    """paperless_reader.py read as the shell runs it: lines in, lines out."""

    def __init__(self, test, id='5', keep=60, patience=20, env=None, disk=None):
        self.test, self.lines, self.landed = test, [], threading.Condition()
        self.process = subprocess.Popen(['python3', '-c', RUN % (str(SCRIPTS), keep, patience), 'read', test.server.url + '/', id], env=env or test.env,
                                        stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True,
                                        umask=0o022, preexec_fn=disk and (lambda: resource.setrlimit(resource.RLIMIT_FSIZE, (disk, disk))))
        self.listener = threading.Thread(target=self.listen, daemon=True)
        self.listener.start()
        test.addCleanup(self.close)

    def listen(self):
        for line in self.process.stdout:
            with self.landed:
                self.lines.append(json.loads(line))
                self.landed.notify_all()

    def wait(self, count, what='lines'):
        """The first lines it says, this many of them."""
        with self.landed:
            self.test.assertTrue(self.landed.wait_for(lambda: len(self.lines) >= count, 10), f'{count} {what}, got {self.lines}')
            return self.lines[:count]

    def opened(self):
        return self.wait(1)[0]

    def want(self, *pages, width=300, lines=None):
        """What it answers to this want, a line for each page (or as many as said)."""
        self.opened()
        before = len(self.lines)
        self.process.stdin.write(json.dumps({'want': pages, 'width': width}) + '\n')
        self.process.stdin.flush()
        return self.wait(before + (len(pages) if lines is None else lines))[before:]

    def close(self, by=None):
        if self.process.stderr.closed:
            return
        if by:
            self.process.send_signal(by)
        else:
            self.process.stdin.close()
        self.process.wait(10)
        self.listener.join(10)
        errors = self.process.stderr.read()
        self.process.stdout.close()
        self.process.stderr.close()
        if not self.process.stdin.closed:
            self.process.stdin.close()
        self.test.assertEqual(errors, '')


class PaperlessReaderTest(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory(prefix='paperless-reader-')
        self.addCleanup(temp.cleanup)
        self.home = Path(temp.name)
        self.token = self.home / 'secrets/paperless'
        install_secret_tool(self.home / 'bin', self.home / 'secrets')
        self.token.write_text(TOKEN)
        real = shutil.which('pdftoppm')
        self.assertTrue(real, 'poppler is needed to run these')
        (self.home / 'bin/pdftoppm').write_text(POPPLER.replace('HOME', str(self.home)).replace('REAL', real))
        (self.home / 'bin/pdftoppm').chmod(0o755)
        self.env = {**os.environ, 'PATH': f'{self.home}/bin:{os.environ["PATH"]}', 'XDG_CACHE_HOME': str(self.home / 'cache')}
        self.cache = self.home / 'cache/quickshell/media/library'

    def serve(self, *args, **options):
        self.paperless = Paperless(*args, **options)
        self.server = JsonServer(self.paperless)
        self.addCleanup(self.server.close)

        def private():
            self.assertLessEqual({method for method, *_ in self.server.requests}, {'GET'}, 'it only reads')
            self.assertNotIn(TOKEN, ''.join(path for _, path, *_ in self.server.requests))
            for path in self.home.rglob('*'):
                if path.is_file() and path != self.token:
                    self.assertNotIn(TOKEN.encode(), path.read_bytes(), f'{path}, or what pdftoppm was asked')
        self.addCleanup(private)

    def asked(self, end):
        return sum(urllib.parse.urlsplit(path).path.endswith(f'/{end}/') for _, path, *_ in self.server.requests)

    def files(self, folder):
        return sorted(path.name for path in (self.cache / folder).glob('*'))

    def begun(self):
        """What pdftoppm was asked so far: [its process, the page from 0]."""
        log = self.home / 'drawn.log'
        lines = [line.split() for line in log.read_text().splitlines()] if log.exists() else []
        return [(int(line[0]), int(line[line.index('-f') + 1]) - 1) for line in lines]

    def until(self, true, what):
        end = time.monotonic() + 10
        while not true():
            self.assertLess(time.monotonic(), end, what)
            time.sleep(0.01)

    # Opening and drawing

    def test_it_opens_with_the_size_of_each_page_and_draws_them_at_the_width_asked(self):
        self.serve(pdf([A4, (595, 842, 90), (300.5, 400, 270), (200, 9000, 0), A4, (400, 400, 0)], missing=[4]))
        reader = Reader(self)
        self.assertEqual(reader.opened(), {'state': 'ok', 'error': '', 'pages': [[595, 842], [842, 595], [400, 300.5], [200, 9000], [400, 400], [0, 0]]},
                         'as they are shown, a turned page on its side; poppler counts a page that is missing last')
        drawn = {line['page']: line for line in reader.want(0, 1, 2, 3)}
        self.assertEqual({page: line['width'] for page, line in drawn.items()}, dict.fromkeys(range(4), 300))
        sizes = {page: picture_size(line['path']) for page, line in drawn.items()}
        self.assertEqual([sizes[0], sizes[1], sizes[2]], [(300, 425), (300, 212), (300, 225)])
        self.assertEqual(sizes[3], (182, 8192), 'a till receipt is as tall as a picture may be, in its own shape')
        self.assertEqual(picture_size(reader.want(1, width=842)[0]['path']), (842, 595), 'the same page at another width')
        wide = reader.want(4, width=5000)[0]
        self.assertEqual((wide['width'], picture_size(wide['path'])), (5000, (4096, 4096)), 'said as it was asked')
        self.assertEqual(reader.want(5, 0), [drawn[0], {'bad': 5}], 'one already drawn at once, and a page that is missing')
        self.assertNotIn(TOKEN, Path(f'/proc/{reader.process.pid}/cmdline').read_text() + json.dumps(reader.lines))

    def test_what_is_no_longer_wanted_is_never_drawn(self):
        self.serve(pdf([A4] * 10))
        reader = Reader(self)
        reader.want(4)
        (self.home / 'wait').touch()
        reader.want(7, 2, 9, 0, lines=0)
        self.until(lambda: len(self.begun()) == 3, 'two at a time')
        self.assertEqual({page for _, page in self.begun()[1:]}, {7, 2}, 'the ones needed most first')
        self.assertEqual(reader.want(4, 5, 6, lines=1)[0]['page'], 4, 'it has read the new want')
        (self.home / 'wait').unlink()
        self.assertEqual({line['page'] for line in reader.wait(5)[3:]}, {5, 6}, 'and says nothing of the two it had begun')
        self.assertEqual({page for _, page in self.begun()}, {4, 7, 2, 5, 6}, 'never 9 nor 0')

    def test_a_page_that_takes_too_long_is_bad_and_the_rest_go_on(self):
        self.serve(pdf([A4] * 3))
        reader = Reader(self, patience=1)
        reader.opened()
        (self.home / 'wait').touch()
        self.assertEqual(reader.want(1), [{'bad': 1}])
        (self.home / 'wait').unlink()
        self.assertEqual(reader.want(1, 2)[0], {'bad': 1}, 'and it is not tried over and over')
        self.assertEqual([len(self.files('paperless-pages')), [page for _, page in self.begun()]], [1, [1, 2]])

    def test_only_so_many_pictures_are_kept(self):
        self.serve(pdf([A4] * 12))
        reader = Reader(self, keep=6)
        reader.opened()
        most = 0
        for first in (*range(9), *range(8, -1, -1)):
            wanted = reader.want(first, first + 1, first + 2)
            most = max(most, len(self.files('paperless-pages')))
            self.assertTrue(all(Path(line['path']).exists() for line in wanted), 'never one that is wanted')
        self.assertEqual(most, 6)
        times = [page for _, page in self.begun()]
        self.assertEqual([times.count(page) for page in (6, 7, 8, 9, 10)], [1] * 5, 'the last ones wanted were still there on the way back')

    # The disk

    def test_the_file_is_downloaded_once_until_it_changes(self):
        self.serve(pdf([A4]))
        reader = Reader(self)
        reader.opened()
        reader.close()
        self.paperless.item.update(title='Boiler, the manual', modified='2026-12-20T10:00:00+01:00')
        reader = Reader(self)
        self.assertEqual(reader.opened()['pages'], [[595, 842]])
        self.assertEqual([self.asked('download'), self.asked('metadata')], [1, 0], "its title is none of the file's")
        reader.close()
        self.paperless.data, self.paperless.checksum = pdf([A4, A4]), 'c' * 64
        self.assertEqual(len(Reader(self).opened()['pages']), 2, 'the new file')
        self.assertEqual(self.asked('download'), 2)

    def test_an_archived_copy_and_an_older_paperless_go_by_the_metadata(self):
        for options, moves in (({'archived': 'boiler.pdf'}, 'archive'), ({'versions': False}, 'checksum')):
            with self.subTest(**options):
                self.serve(pdf([A4]), **options)
                for _ in range(2):
                    reader = Reader(self)
                    self.assertEqual(reader.opened()['state'], 'ok')
                    reader.close()
                self.assertEqual([self.asked('download'), self.asked('metadata')], [1, 2])
                setattr(self.paperless, moves, 'd' * 64)
                self.assertEqual(Reader(self).opened()['state'], 'ok')
                self.assertEqual(self.asked('download'), 2)

    def test_its_pictures_go_as_it_ends_and_the_file_stays(self):
        self.serve(pdf([A4] * 3))
        for by in (None, signal.SIGTERM):
            with self.subTest(by=by):
                (self.home / 'drawn.log').unlink(missing_ok=True)
                reader, other = Reader(self), Reader(self)
                reader.want(0)
                theirs = other.want(0)[0]['path']
                (self.home / 'wait').touch()
                reader.want(1, 2, lines=0)
                self.until(lambda: len(self.begun()) == 4, 'two pages on their way')
                asked = time.monotonic()
                reader.close(by)
                self.assertLess(time.monotonic() - asked, 2, 'without waiting for them')
                for process, _ in self.begun():
                    self.assertFalse(Path(f'/proc/{process}').exists(), 'and they are stopped')
                (self.home / 'wait').unlink()
                self.assertEqual(self.files('paperless-pages'), [Path(theirs).name], "another reader's are its own")
                other.close()
                self.assertEqual([len(self.files('paperless-pages')), len(self.files('paperless-files'))], [0, 1])

    def test_it_ends_at_once_while_it_downloads(self):
        self.serve(pdf([A4]))
        self.server.server.handle_error = lambda *_: None  # The fake is hung up on
        self.addCleanup(self.paperless.answers.set)
        self.paperless.answers.clear()
        reader = Reader(self)
        self.until(lambda: self.asked('download'), 'asked for the file')
        asked = time.monotonic()
        reader.close()
        self.assertLess(time.monotonic() - asked, 2)

    def test_what_it_writes_is_the_users_alone(self):
        def modes(folder):
            return {oct(path.stat().st_mode & 0o777) for path in (self.cache / folder, *(self.cache / folder).iterdir())}
        self.serve(pdf([A4]))
        reader = Reader(self)
        reader.want(0)
        self.assertEqual([modes('paperless-files'), modes('paperless-pages')], [{'0o700', '0o600'}] * 2)
        reader.close()
        for folder in ('paperless-files', 'paperless-pages'):  # As left by an earlier version
            (self.cache / folder).chmod(0o755)
        next((self.cache / 'paperless-files').iterdir()).chmod(0o644)
        reader = Reader(self)
        reader.want(0)
        self.assertEqual([modes('paperless-files'), modes('paperless-pages'), self.asked('download')], [{'0o700', '0o600'}, {'0o700', '0o600'}, 1])

    def test_a_write_that_fails_leaves_nothing(self):
        self.serve(pdf([A4]) + b' ' * 200_000)
        answer = Reader(self, disk=100_000).opened()
        self.assertEqual(answer['state'], 'unreachable')
        self.assertIn("can't be kept on the disk", answer['error'])
        self.assertEqual(self.files('paperless-files'), [])

    def test_what_a_killed_run_left_half_written_goes_and_a_write_under_way_stays(self):
        self.serve(pdf([A4]))
        folder = self.cache / 'paperless-files'
        folder.mkdir(parents=True)
        for name, age in (('left.part', 7200), ('now.part', 0)):
            (folder / name).write_bytes(b'half a letter')
            os.utime(folder / name, (time.time() - age,) * 2)
        reader = Reader(self)
        reader.opened()
        reader.close()
        self.assertEqual([name for name in self.files('paperless-files') if name.endswith('.part')], ['now.part'])

    def test_it_ends_the_keyrings_answer_it_waits_for(self):
        self.serve(pdf([A4]))
        asked = self.home / 'asked'
        (self.home / 'bin/secret-tool').write_text(f'#!/bin/sh\necho $$ > "{asked}.part"; mv "{asked}.part" "{asked}"\nexec sleep 30\n')
        reader = Reader(self)
        self.until(asked.exists, 'the keyring is asked')
        reader.close()
        self.assertFalse(Path(f'/proc/{asked.read_text().strip()}').exists())

    def test_the_token_is_for_paperless_alone(self):
        self.serve(pdf([A4]))
        other = JsonServer(lambda *_: (200, self.paperless.data, 'application/pdf'))
        self.addCleanup(other.close)
        self.paperless.elsewhere = f'{other.url}/file.pdf'
        self.assertEqual(Reader(self).opened()['state'], 'ok', 'a file kept elsewhere is still brought')
        (_, _, headers, _), = other.requests
        self.assertNotIn(TOKEN, json.dumps(headers))

    def test_a_page_and_the_file_pruned_by_another_run_are_not_missed(self):
        self.serve(pdf([A4] * 2))
        reader = Reader(self)
        reader.want(0)
        for path in self.cache.glob('*/*'):
            path.unlink()
        self.assertEqual({line['page'] for line in reader.want(0, 1) if Path(line['path']).exists()}, {0, 1})

    # What it can't show

    def test_a_picture_is_its_own_page(self):
        self.serve(b'the photo of a receipt', 'image/jpeg')
        reader = Reader(self)
        self.assertEqual(reader.opened()['pages'], [[0, 0]])
        small, large = reader.want(0, width=300)[0], reader.want(0, width=600)[0]
        self.assertEqual([small['width'], large['width'], small['path']], [300, 600, large['path']])
        for width in (900, 900):  # Another one, and the same again
            Path(small['path']).unlink()  # As another run's prune() may
            self.assertEqual(Path(reader.want(0, width=width)[0]['path']).read_bytes(), b'the photo of a receipt', 'there again when it is asked for')
        reader.close()
        self.assertEqual(Path(small['path']).read_bytes(), b'the photo of a receipt', 'which stays, as a PDF does')
        self.assertEqual(Path(small['path']).suffix, '.jpg')

    def test_a_file_with_no_pages_to_show_says_so(self):
        errors = set()
        for data, kind in ((pdf([A4], locked=True), 'application/pdf'), (pdf([A4])[:200], 'application/pdf'), (b'Dear neighbour,', 'text/plain')):
            self.serve(data, kind)
            answer = Reader(self).opened()
            self.assertEqual(answer['state'], 'unsupported', kind)
            errors.add(answer['error'])
        self.assertEqual(len(errors - {''}), 3, 'each in its own words')

    def test_states(self):
        self.serve(pdf([A4]))
        bare = self.home / 'bare'
        bare.mkdir()
        for tool in ('python3', 'sh', 'cat'):
            (bare / tool).symlink_to(shutil.which(tool))
        (bare / 'secret-tool').symlink_to(self.home / 'bin/secret-tool')
        missing = Reader(self, env={**self.env, 'PATH': str(bare)}).opened()
        self.assertEqual(missing, {'state': 'not_installed', 'error': 'poppler is not installed'})
        self.assertEqual(self.server.requests, [], 'said before anything is downloaded')
        self.assertEqual(Reader(self, id='6').opened()['state'], 'unreachable', 'no such document')
        self.token.write_text('another')
        refused = Reader(self).opened()
        self.assertEqual(refused['state'], 'rejected')
        self.assertNotIn('another', refused['error'])
        self.token.unlink()
        self.assertEqual(Reader(self).opened()['state'], 'not_configured')
        self.token.write_text(TOKEN)
        self.server.close()
        self.assertEqual(Reader(self).opened()['state'], 'unreachable')

    def test_an_id_that_is_not_a_number_is_refused(self):
        for args in (('read', 'http://127.0.0.1:9', '../5'), ('read', 'http://127.0.0.1:9'), ()):
            done = subprocess.run(['python3', str(SCRIPTS / 'paperless_reader.py'), *args], env=self.env, capture_output=True, text=True, timeout=10)
            self.assertEqual([done.returncode, done.stdout], [1, ''], args)
            self.assertIn('paperless_reader.py read', done.stderr)


if __name__ == '__main__':
    unittest.main()
