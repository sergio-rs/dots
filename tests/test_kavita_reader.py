#!/usr/bin/env python3
"""The manga reader's way to Kavita (scripts/homeserver/kavita_reader.py) against a stand-in Kavita (fake_kavita.py): how a
volume opens, what each turn writes and what it never writes over, the pages turned with no server and sent later, a shell
killed in the middle of a page, and the pages it keeps on the disk.

Run with: python3 tests/run.py kavita_reader
"""
import json
import os
import signal
import subprocess
import tempfile
import threading
import time
import unittest
from pathlib import Path

from bar_fakes import install_secret_tool
from fake_kavita import KEY, FakeKavita

SCRIPTS = Path(__file__).resolve().parents[1] / 'dots/.config/quickshell/ii/scripts/homeserver'
# The script itself, its waits and its room cut to a test's size
RUN = '''import sys
sys.path.insert(0, %r)
import kavita_reader
kavita_reader.RETRY, kavita_reader.CAP = 0.1, %d
kavita_reader.main(sys.argv[1:])
'''


class Reader:
    """kavita_reader.py read as the shell runs it: lines in, lines out."""

    def __init__(self, test, chapter, wait=True):
        self.lines, self.landed = [], threading.Condition()
        self.process = subprocess.Popen(['python3', '-c', RUN % (str(SCRIPTS), test.cap), 'read', test.kavita.url, str(chapter)],
                                        env=test.env, stdin=subprocess.PIPE, stdout=subprocess.PIPE, text=True)
        test.addCleanup(self.close)
        self.listener = threading.Thread(target=self.listen, daemon=True)
        self.listener.start()
        self.answer = self.wait('state') if wait else {}
        self.chapter = self.answer.get('chapter') or {}

    def listen(self):
        for line in self.process.stdout:
            with self.landed:
                self.lines.append(json.loads(line))
                self.landed.notify_all()

    def said(self, key):
        return [line[key] for line in self.lines if key in line]

    def wait(self, key, value=None):
        """The first line that says this, or nothing after 10 s."""
        def found():
            return next((line for line in self.lines if key in line and (value is None or line[key] == value)), None)
        with self.landed:
            self.landed.wait_for(found, 10)
            return found() or {}

    def say(self, **command):
        self.process.stdin.write(json.dumps(command) + '\n')
        self.process.stdin.flush()

    def close(self):
        if not self.process.stdin.closed:
            self.process.stdin.close()
        self.process.wait(20)
        self.listener.join(20)  # Its work goes on in a child of its own, until its last write
        self.process.stdout.close()


class KavitaCase(unittest.TestCase):
    cap = 10 ** 9

    def setUp(self):
        temp = tempfile.TemporaryDirectory(prefix='kavita-reader-')
        self.addCleanup(temp.cleanup)
        self.home = Path(temp.name)
        install_secret_tool(self.home / 'bin', self.home / 'secrets')
        (self.home / 'secrets/kavita').write_text(KEY)
        (self.home / 'run').mkdir()
        self.env = {**os.environ, 'PATH': f'{self.home}/bin:{os.environ["PATH"]}', 'XDG_CACHE_HOME': str(self.home / 'cache'),
                    'XDG_STATE_HOME': str(self.home / 'state'), 'XDG_RUNTIME_DIR': str(self.home / 'run')}

    def serve(self, **settings):
        self.kavita = FakeKavita(**settings)
        self.addCleanup(self.kavita.close)

    def until(self, true, what):
        end = time.monotonic() + 10
        while not true():
            self.assertLess(time.monotonic(), end, what)
            time.sleep(0.01)

    def kept(self):
        pages = []
        for path in (self.home / 'state/quickshell/user/reading').glob('*.json'):
            try:
                pages.append(json.loads(path.read_text())['page'])
            except FileNotFoundError:  # Sent meanwhile
                pass
        return pages

    def send(self):
        done = subprocess.run(['python3', str(SCRIPTS / 'kavita_reader.py'), 'send', self.kavita.url], env=self.env, capture_output=True, text=True)
        return json.loads(done.stdout)


class KavitaReaderTest(KavitaCase):
    # Opening

    def test_a_volume_opens_where_it_was_left(self):
        self.serve(pages=12, wide=(5,))
        self.kavita.elsewhere(1, 4)
        reader = Reader(self, 1)
        chapter = reader.chapter
        self.assertEqual([chapter['page'], chapter['pages'], chapter['title'], chapter['subtitle'], chapter['next']], [4, 12, 'Night Train', 'Volume 1', 2])
        self.assertTrue(chapter['rtl'], "a manga library with Kavita's starting profile, which says left to right for all, reads right to left")
        self.assertEqual(chapter['pairs'], [0, 1, 1, 3, 3, 5, 6, 6, 8, 8, 10, 10],
                         'the cover alone, then in twos, a spread in one picture alone')
        reader.wait('file', 4)
        self.until(lambda: len(reader.said('file')) == 12, 'the whole volume comes')
        self.assertLessEqual({page for _, page in self.kavita.images[:3]}, set(range(4, 10)), 'the page being read and those after it first')
        reader.close()
        self.assertEqual(self.kavita.writes, [], 'opening a volume and closing it writes nothing')

    def test_the_page_before_a_spread_in_one_picture_is_never_paired(self):
        self.serve(pages=8, wide=(2, 3, 7), direction=1, kind=1)
        self.assertEqual(Reader(self, 1).chapter['pairs'], [0, 1, 2, 3, 4, 4, 6, 7])

    def test_a_profile_of_your_own_says_the_way_it_reads(self):
        self.serve(kind=1, direction=0)
        self.assertFalse(Reader(self, 1).chapter['rtl'])

    def test_a_series_opens_at_the_volume_to_go_on_with(self):
        self.serve()
        self.kavita.elsewhere(1, 12)
        self.kavita.elsewhere(2, 3)
        reader = Reader(self, 'series:7')
        self.assertEqual([reader.chapter['id'], reader.chapter['page']], [2, 3])

    def test_a_volume_read_to_the_end_opens_again_at_its_start(self):
        self.serve()
        self.kavita.elsewhere(1, 12)
        reader = Reader(self, 1)
        self.assertEqual(reader.chapter['page'], 0)
        reader.close()
        self.assertEqual(self.kavita.at(1), 12, 'and is still read until a page is turned')

    def test_a_volume_kavita_takes_long_to_unpack_still_opens(self):
        self.serve()
        self.kavita.slow = 5  # Past the 4 s the shell gives any other answer
        self.assertEqual(Reader(self, 1).answer['state'], 'ok')

    def test_what_stands_in_the_way_is_said(self):
        self.serve()
        self.assertEqual(Reader(self, 9).answer['state'], 'unreachable', 'a volume Kavita has not got')
        (self.home / 'secrets/kavita').write_text('another')
        refused = Reader(self, 1).answer
        self.assertEqual(refused['state'], 'rejected')
        self.assertNotIn('another', json.dumps(refused))
        (self.home / 'secrets/kavita').unlink()
        self.assertEqual(Reader(self, 1).answer['state'], 'not_configured')
        self.kavita.down = True
        (self.home / 'secrets/kavita').write_text(KEY)
        self.assertEqual(Reader(self, 1).answer['state'], 'unreachable', 'never opened here before, with no server')

    # Turning

    def test_each_page_shown_is_saved_forwards_and_back(self):
        self.serve()
        reader = Reader(self, 1)
        reader.say(page=3)
        reader.wait('saved', 3)
        self.assertEqual(self.kavita.at(1), 3)
        reader.say(page=2)
        reader.wait('saved', 2)
        self.assertEqual(self.kavita.at(1), 2)
        self.assertEqual(self.kept(), [], 'nothing waits here once Kavita has it')

    def test_quick_turns_land_on_the_last_in_few_writes(self):
        self.serve(pages=60)
        reader = Reader(self, 1)
        for page in range(1, 51):
            reader.say(page=page)
        reader.wait('saved', 50)
        self.assertEqual(self.kavita.at(1), 50)
        self.assertLess(len(self.kavita.writes), 40)

    def test_only_past_the_last_page_is_it_read(self):
        self.serve()
        reader = Reader(self, 1)
        reader.say(page=11)
        reader.close()
        self.assertEqual(self.kavita.at(1), 11, 'its last page is not the volume read')
        reader = Reader(self, 1)
        self.assertEqual(reader.chapter['page'], 11)
        reader.say(done=True)
        reader.close()
        self.assertEqual(self.kavita.at(1), 12)
        self.assertEqual(Reader(self, 'series:7').chapter['id'], 2, 'Continue reading is the next volume')

    # Another device

    def test_a_page_another_device_read_to_is_never_written_over(self):
        self.serve()
        reader = Reader(self, 1)
        reader.say(page=2)
        reader.wait('saved', 2)
        self.kavita.elsewhere(1, 9)
        reader.say(page=3)
        self.assertEqual(reader.wait('elsewhere').get('elsewhere'), 9, 'it asks')
        reader.say(page=4)
        reader.close()
        self.assertEqual(self.kavita.at(1), 9, 'and writes nothing without an answer')
        self.assertEqual(self.kept(), [4], 'nor loses the page')
        self.assertEqual(self.send()['left'], 1, 'what is sent later asks too')
        again = Reader(self, 1)
        self.assertEqual([again.chapter['page'], again.wait('elsewhere').get('elsewhere')], [4, 9], 'the volume asks as it opens')
        again.say(stay=True)
        again.wait('saved', 4)
        self.assertEqual(self.kavita.at(1), 4, 'staying here is what writes over it')
        again.say(page=5)
        again.wait('saved', 5)
        self.assertEqual(self.kavita.writes, [(1, 2), (1, 4), (1, 5)])

    def test_following_the_other_device_takes_its_page(self):
        self.serve()
        reader = Reader(self, 1)
        self.kavita.elsewhere(1, 9)
        reader.say(page=1)
        reader.wait('elsewhere')
        reader.say(follow=True)
        reader.say(page=10)
        reader.wait('saved', 10)
        self.assertEqual(self.kavita.writes, [(1, 10)])

    def test_a_turn_made_before_the_answer_asks_too(self):
        self.serve()  # The shell shows page 2 as it opens again; Kavita has been moved to 9 since
        self.kavita.elsewhere(1, 9)
        reader = Reader(self, 1)
        reader.say(page=3, was=2)
        self.assertEqual(reader.wait('elsewhere').get('elsewhere'), 9)
        reader.close()
        self.assertEqual([self.kavita.at(1), self.kept()], [9, [3]])

    # No server

    def test_pages_turned_with_no_server_are_sent_once_it_is_back(self):
        self.serve()
        reader = Reader(self, 1)
        self.until(lambda: len(reader.said('file')) == 12, 'the whole volume is here')
        self.kavita.down = True
        reader.say(page=5)
        self.assertEqual(reader.wait('kept').get('kept'), 5)
        self.kavita.down = False
        reader.wait('saved', 5)
        self.assertEqual(self.kavita.at(1), 5, 'by the same reader')
        self.kavita.down = True
        reader.say(page=6)
        reader.close()
        self.assertEqual(self.kept(), [6])
        again = Reader(self, 1)
        self.assertEqual([again.chapter['page'], again.answer['offline'], len(again.answer['files'])], [6, True, 12], 'the volume opens from the disk, there')
        again.say(page=7)
        again.wait('kept')
        again.close()
        self.kavita.down = False
        self.assertEqual(self.send(), {'state': 'ok', 'error': '', 'left': 0})
        self.assertEqual([self.kavita.at(1), self.kept()], [7, []], 'with the volume closed')

    def test_a_page_kept_here_gives_way_to_a_later_one_from_another_device(self):
        self.serve()
        reader = Reader(self, 1)
        self.kavita.down = True
        reader.say(page=3)
        reader.close()
        self.kavita.down = False
        self.kavita.elsewhere(1, 10, ago=-5)
        self.assertEqual(self.send()['left'], 0)
        self.assertEqual([self.kavita.at(1), self.kept(), self.kavita.writes], [10, [], []])

    def test_a_reader_opened_with_no_server_learns_of_another_device(self):
        self.serve()
        Reader(self, 1).close()
        self.kavita.down = True
        reader = Reader(self, 1)
        self.kavita.elsewhere(1, 8)
        self.kavita.down = False
        self.assertEqual(reader.wait('elsewhere').get('elsewhere'), 8)

    # Nothing lost

    def test_a_shell_killed_as_a_page_is_turned_loses_nothing(self):
        self.serve()
        reader = Reader(self, 1)
        reader.say(page=6)
        reader.process.send_signal(signal.SIGKILL)  # As Quickshell does to what it started as it goes
        reader.process.stdin.close()
        self.until(lambda: self.kavita.at(1) == 6, 'the page reaches Kavita all the same')
        self.until(lambda: self.kept() == [], 'and no longer waits here')

    def test_the_same_volume_opened_as_the_last_reader_still_writes(self):
        self.serve()
        first = Reader(self, 1)
        first.say(page=6)
        first.process.kill()
        first.process.stdin.close()
        again = Reader(self, 1)
        self.assertEqual([again.chapter['page'], again.said('elsewhere')], [6, []], "its own last page, not another device's")

    def test_a_volume_opened_again_while_kavita_still_unpacks_it_waits_for_its_last_reader(self):
        self.serve()
        self.kavita.slow = 7
        first = Reader(self, 1, wait=False)
        first.say(page=8)
        first.process.stdin.close()
        self.until(lambda: self.kavita.asked, 'it has asked')
        self.kavita.slow = 0
        again = Reader(self, 1)
        again.say(page=9)
        again.wait('saved', 9)
        self.assertEqual([again.chapter['page'], self.kavita.writes, again.said('elsewhere')], [8, [(1, 8), (1, 9)], []])

    def test_a_disk_that_takes_nothing_stops_no_page_from_reaching_kavita(self):
        self.serve()
        (self.home / 'state/quickshell/user').mkdir(parents=True)
        (self.home / 'state/quickshell/user/reading').write_text('in the way')
        reader = Reader(self, 1)
        reader.say(page=5)
        reader.wait('saved', 5)
        reader.say(page=6)
        reader.close()  # And it ends
        self.assertEqual(self.kavita.at(1), 6)

    def test_a_page_kavita_refuses_for_now_waits_for_it(self):
        self.serve()
        self.kavita.full = True
        reader = Reader(self, 1)
        reader.say(page=6)
        reader.wait('kept')
        reader.close()
        self.assertEqual([self.send()['left'], self.kept()], [1, [6]])
        self.kavita.full = False
        self.assertEqual([self.send()['left'], self.kavita.at(1)], [0, 6])

    def test_a_page_kept_for_a_volume_kavita_has_no_more_goes(self):
        self.serve()
        self.kavita.full = True
        reader = Reader(self, 3)
        reader.say(page=6)
        reader.close()
        self.kavita.volumes = 2
        self.assertEqual([self.send()['left'], self.kept()], [0, []])
        self.assertEqual(Reader(self, 3).answer['state'], 'unreachable', 'nor does it open from the disk as if there were no server')

    # The pages on the disk

    def test_a_proxy_that_answers_for_kavita_a_moment_spoils_no_page(self):
        self.serve()
        self.kavita.away = True
        reader = Reader(self, 1)
        for page in range(1, 8):
            reader.say(page=page)
            time.sleep(0.1)
        self.kavita.away = False
        self.until(lambda: len(reader.said('file')) == 12, 'every page')
        self.assertEqual(reader.said('bad'), [])

    def test_an_answer_that_is_no_picture_is_no_page(self):
        self.serve()
        self.kavita.odd = {1: (b'<html>Sign in</html>', 'text/html')}
        reader = Reader(self, 1)
        self.assertEqual(reader.wait('bad').get('bad'), 1)
        self.until(lambda: len(reader.said('file')) == 11, 'every other page')
        self.assertNotIn(1, reader.said('file'))

    def test_a_volume_with_no_pages_says_so(self):
        self.serve(pages=0)
        self.assertEqual(Reader(self, 1).answer['error'], 'Kavita found no pages in it')

    def test_a_new_volume_after_it_costs_it_no_page(self):
        self.serve(volumes=1)
        reader = Reader(self, 1)
        self.until(lambda: len(reader.said('file')) == 12, 'the whole volume is here')
        reader.close()
        self.kavita.volumes = 2
        again = Reader(self, 1)
        self.assertEqual([again.chapter['next'], len(again.answer['files'])], [2, 12])

    def test_a_page_kavita_cannot_give_is_said_and_the_rest_come(self):
        self.serve()
        self.kavita.broken = {1}
        reader = Reader(self, 1)
        self.assertEqual(reader.wait('bad').get('bad'), 1)
        self.until(lambda: len(reader.said('file')) == 11, 'every other page')

    def test_a_volume_whose_file_changed_is_fetched_again(self):
        self.serve()
        reader = Reader(self, 1)
        self.until(lambda: len(reader.said('file')) == 12, 'the whole volume is here')
        reader.close()
        again = Reader(self, 1)
        self.assertEqual(len(again.answer['files']), 12)
        again.close()
        self.kavita.sizes = [(16, 20)] * 12
        self.assertEqual(Reader(self, 1).answer['files'], [])


class KavitaReaderRoomTest(KavitaCase):
    """A volume larger than the room it may take: the pages near the one being read are here, whichever that is."""
    cap = 10 * 100_000

    def pages(self):
        folder = self.home / 'cache/quickshell/media/reader'
        pages = {}
        for path in folder.glob('*/*'):
            try:
                if path.name.isdigit():
                    pages[int(path.name)] = path.stat().st_size
            except FileNotFoundError:  # Let go meanwhile
                pass
        return pages

    def test_the_room_holds_the_pages_nearest_the_one_read(self):
        self.serve(pages=100, weight=100_000 - 1000)
        reader = Reader(self, 1)
        reader.wait('file', 8)
        self.until(lambda: len(self.pages()) >= 8, 'filled')
        time.sleep(0.3)  # It would go on
        self.assertLessEqual(sum(self.pages().values()), self.cap)
        self.assertLess(max(self.pages()), 12)
        reader.say(page=60)
        self.until(lambda: {60, 61, 62, 63, 64, 65} <= set(self.pages()), 'the pages ahead of where it jumped')
        time.sleep(0.3)
        self.assertLessEqual(sum(self.pages().values()), self.cap)
        gone = {page for pages in reader.said('gone') for page in pages}
        self.assertTrue({0, 1, 2} <= gone, 'the shell hears which are gone')

    def test_the_volumes_read_longest_ago_go_first(self):
        self.serve(pages=6, weight=100_000)
        for chapter in (1, 2):
            reader = Reader(self, chapter)
            self.until(lambda: len(reader.said('file')) + len(reader.answer['files']) == 6, 'all of it')
            reader.close()
        folders = {path.name.split('-')[1] for path in (self.home / 'cache/quickshell/media/reader').iterdir()}
        self.assertEqual(folders, {'2'})


if __name__ == '__main__':
    unittest.main()
