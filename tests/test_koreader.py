#!/usr/bin/env python3
"""scripts/homeserver/koreader.py against a stand-in Kavita (fake_kavita.py), a fake keyring and a stand-in KOReader that
writes down how it was started: the file it's given, the settings folder of its own, whose key is in it and who can read
it, that a book is open once, and what each failure answers. The real KOReader was tried against a real Kavita by hand
(the pull request): its place both ways, and the patch that keeps it from being taken for a Kobo.

Run with: python3 tests/run.py test_koreader
"""
import json
import os
import subprocess
import sys
import tempfile
import time
import unittest
from pathlib import Path

from bar_fakes import install_secret_tool
from fake_kavita import EPUB, HASH, KEY, OWN, FakeKavita
from shell_harness import SOURCE

SCRIPT = SOURCE / 'scripts/homeserver/koreader.py'
KOREADER = '''#!/bin/sh
umask > {home}/umask
echo "$KO_HOME" > {home}/ko-home
echo "$@" >> {home}/opened
echo "its log, with the address and the key in it"
while [ -e {home}/stays ]; do sleep 0.02; done
exit 3
'''


class KoreaderTest(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory(prefix='koreader-')
        self.addCleanup(temp.cleanup)
        self.home = Path(temp.name)
        self.secrets = self.home / 'secrets'
        install_secret_tool(self.home / 'bin', self.secrets)
        (self.secrets / 'kavita').write_text(KEY)
        (self.secrets / 'kavita-koreader').write_text(OWN)
        (self.home / 'run').mkdir()
        self.koreader = self.home / 'bin/koreader'
        self.koreader.write_text(KOREADER.format(home=self.home))
        self.koreader.chmod(0o755)
        self.kavita = FakeKavita()
        self.addCleanup(self.kavita.close)
        self.settings = self.home / 'state/quickshell/user/koreader'
        self.env = {**os.environ, 'HOME': str(self.home), 'PATH': f'{self.home}/bin:/usr/bin:/bin', 'XDG_CACHE_HOME': str(self.home / 'cache'),
                    'XDG_STATE_HOME': str(self.home / 'state'), 'XDG_RUNTIME_DIR': str(self.home / 'run')}

    def open(self, asked='2', look='dark'):
        run = subprocess.run([sys.executable, str(SCRIPT), self.kavita.url, asked, look], env=self.env, capture_output=True, text=True, timeout=30)
        self.assertEqual(run.stderr, '')
        for secret in (KEY, OWN, 'koreader-own'):
            self.assertNotIn(secret, run.stdout)
        [line] = run.stdout.splitlines()  # Nothing KOReader prints
        return json.loads(line), run.returncode

    def opened(self):
        return (self.home / 'opened').read_text().splitlines()

    def test_a_book_opens_from_the_file_kavita_has(self):
        answer, code = self.open()
        self.assertEqual([answer['state'], code], ['ok', 3], 'and it ends as KOReader does')
        self.assertIn('KOReader stopped as it started', answer['stopped'])
        [path] = self.opened()
        self.assertEqual([Path(path).name, Path(path).read_bytes()], ['The Time Machine.epub', EPUB])
        self.open()
        self.assertEqual(self.kavita.downloads, [2], 'once')
        self.kavita.hash = 'A' * 32
        self.open()
        self.assertEqual(self.kavita.downloads, [2, 2], 'a file changed in Kavita comes again')
        self.assertNotEqual(self.opened()[-1], path, "in another place, as KOReader keeps a path's hash")
        self.kavita.hash = None
        self.assertEqual(self.open()[0]['state'], 'not_configured', 'one KOReader could not sync')

    def test_a_series_opens_at_the_book_to_go_on_with(self):
        self.kavita.elsewhere(1, 12)
        self.assertEqual(self.open('series:7')[0]['state'], 'ok')
        self.assertEqual(self.kavita.downloads, [2])

    def test_its_settings_are_in_a_folder_of_its_own_only_the_user_reads(self):
        self.open()
        self.assertEqual((self.home / 'ko-home').read_text().strip(), str(self.settings))
        self.assertFalse((self.home / '.config/koreader').exists())
        self.assertIn('/usr/bin/hwdetect', (self.settings / 'patches/1-not-a-kobo.lua').read_text())
        sync = self.settings / 'settings/kosync.lua'
        self.assertIn(f'["custom_server"] = "{self.kavita.url}/api/koreader/koreader-own%2Fkey"', sync.read_text())
        self.assertNotIn(KEY, sync.read_text(), "the shell's own key stays in the keyring")
        self.assertEqual([oct(path.stat().st_mode & 0o777) for path in (self.settings, sync)], ['0o700', '0o600'])
        self.assertEqual((self.home / 'umask').read_text().strip()[-2:], '77', 'what KOReader writes again is as closed')
        holders = [path for path in self.home.rglob('*') if path.is_file() and self.secrets not in path.parents and b'koreader-own' in path.read_bytes()]
        self.assertEqual(holders, [sync])

    def test_what_is_changed_in_koreader_stays(self):
        self.open(look='light')
        look, sync = self.settings / 'settings.reader.lua', self.settings / 'settings/kosync.lua'
        self.assertIn('["night_mode"] = false', look.read_text())
        look.write_text('return { ["mine"] = true }')
        sync.write_text(sync.read_text().replace('["sync_forward"] = 2', '["sync_forward"] = 1'))
        self.open()
        self.assertEqual(look.read_text(), 'return { ["mine"] = true }')
        self.assertIn('["sync_forward"] = 1', sync.read_text())
        sync.write_text(sync.read_text().replace('koreader-own', 'the-one-before'))
        self.open()
        self.assertIn(OWN.split('/')[0], sync.read_text(), 'a key changed in the keyring is changed there')
        self.assertNotIn('the-one-before', sync.read_text())

    def test_a_place_koreader_could_not_send_goes_only_if_it_is_the_latest(self):
        """The queue as KOReader 2026.07 writes it."""
        self.open()
        queue = self.settings / 'settings/kosync_queue.lua'

        def waits(*places, more=''):
            queue.write_text('return {\n' + ''.join(
                '    [%d] = {\n        ["document"] = "%s",\n%s        ["progress"] = %s,\n        ["percentage"] = 0.2574,\n        ["device"] = "luajit",\n'
                '        ["queued_at"] = %d,\n        ["device_id"] = "C30C",\n    },\n' % (number, HASH.lower()[:-1] + '2', more, json.dumps(place), time.time() - ago)
                for number, (place, ago) in enumerate(places, 1)) + '}\n')

        def sent():
            self.kavita.synced.clear()
            answer, _ = self.open('1')
            self.assertEqual(answer['state'], 'ok')
            return [item['progress'] for item in self.kavita.synced]
        self.kavita.elsewhere(2, 9, ago=100)
        waits(('/body/DocFragment[7]/body/div/p[6]/text().318', 500))
        self.assertEqual([sent(), queue.exists()], [[], False], 'another device has read on since')
        waits(('/body/DocFragment[7].0', 50), ('/body/DocFragment[9]/body/div/p[6]/text().318', 20))  # KOReader keeps one a day
        self.assertEqual([sent(), queue.exists()], [['/body/DocFragment[9]/body/div/p[6]/text().318'], False])
        self.assertEqual(self.kavita.synced[0]['percentage'], 0.2574)
        waits((12, 20))
        self.assertEqual(sent(), ['12'], "a PDF's place, as KOReader sends it")
        waits(('/body/DocFragment[8].0', 20), more='        ["metadata"] = {\n            ["title"] = "A \\"{braced}\\" \\\ntitle",\n        },\n')
        self.assertEqual([sent(), queue.exists()], [['/body/DocFragment[8].0'], False], 'with the titles KOReader can be asked to send')
        queue.write_text('return { [1] = { ["written"] = "another way" } }')
        self.assertEqual([sent(), queue.exists()], [[], True], "one not understood is left for KOReader, and the book opens")

    def test_a_book_is_open_once(self):
        stays = self.home / 'stays'
        stays.touch()
        first = subprocess.Popen([sys.executable, str(SCRIPT), self.kavita.url, '2', 'dark'], env=self.env, stdout=subprocess.PIPE, text=True)
        self.addCleanup(first.stdout.close)
        self.addCleanup(first.wait)
        self.addCleanup(lambda: stays.unlink(missing_ok=True))
        self.assertEqual(json.loads(first.stdout.readline())['state'], 'ok')
        end = time.monotonic() + 10
        while not (self.home / 'opened').exists():
            self.assertLess(time.monotonic(), end)
            time.sleep(0.01)
        self.assertEqual(self.open()[0]['state'], 'open')
        stays.unlink()
        first.wait(10)
        self.assertEqual(self.open()[0]['state'], 'ok')

    def test_only_the_last_books_opened_stay_on_the_disk(self):
        books = self.home / 'cache/quickshell/media/books'
        for number in range(25):
            (books / f'old-{number}').mkdir(parents=True)
            os.utime(books / f'old-{number}', (number, number))
        self.open()
        names = {path.name for path in books.iterdir()}
        self.assertEqual([len(names), 'old-24' in names, 'old-0' in names], [20, True, False])
        self.assertTrue(Path(self.opened()[0]).exists())

    def test_what_stands_in_the_way_is_said(self):
        self.assertEqual(self.open('9')[0]['state'], 'unreachable', 'a book Kavita has not got')
        self.kavita.down = True
        self.assertEqual(self.open()[0]['state'], 'unreachable', "with no Kavita to say where it is, KOReader would write over another device's place")
        self.kavita.down = False
        (self.secrets / 'kavita').write_text('another')
        self.assertEqual(self.open()[0]['state'], 'rejected')
        (self.secrets / 'kavita').write_text(KEY)
        (self.secrets / 'kavita-koreader').write_text('taken-back')
        self.assertEqual(self.open()[0], {'state': 'rejected', 'error': "Kavita refuses KOReader's key (401)"}, 'it would read on and save nothing')
        (self.secrets / 'kavita-koreader').unlink()
        self.assertEqual(self.open()[0]['state'], 'not_configured')
        self.koreader.unlink()
        self.env['PATH'] = f'{self.home}/bin'  # Not one installed here
        self.assertEqual(self.open()[0]['state'], 'not_installed')
        self.assertFalse((self.home / 'opened').exists())


if __name__ == '__main__':
    unittest.main()
