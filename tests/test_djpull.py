#!/usr/bin/env python3
"""A playlist downloaded to a folder, scripts/music/djpull.py, against a fake Navidrome and keyring and a made-up
folder: it downloads what is missing under names exFAT accepts, does nothing the second time, removes only its own
files whose songs left the playlist, leaves every other file alone, says so when the folder isn't there, goes on
past a file the folder refuses, leaves no partial file when stopped, keeps no file the server cut short, follows a
playlist's new name by moving its own files, leaves a file of its own alone once it has been replaced, leaves the
folder before as it was when another is picked, and downloads again a playlist whose folder was moved away.
Nothing reaches the real server, keyring, Downloads or drive.

Run with: python3 tests/run.py djpull
"""
import hashlib
import json
import os
import signal
import subprocess
import tempfile
import threading
import unittest
import urllib.parse
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

from bar_fakes import install_secret_tool
from shell_harness import SOURCE

SCRIPT = SOURCE / 'scripts/music/djpull.py'
PASSWORD = 'navidrome-test-login'
SONGS = {
    's1': {'id': 's1', 'artist': 'Orla', 'title': 'Paper Boats (Original Mix)', 'suffix': 'aiff'},
    's2': {'id': 's2', 'artist': 'AC/DC', 'title': 'What? "Now": <1>|2*', 'suffix': 'mp3'},
    's3': {'id': 's3', 'artist': 'Tessel', 'title': 'Slow Signal', 'suffix': 'flac'},
    's4': {'id': 's4', 'title': 'No artist...', 'suffix': 'mp3'},
    'gone': {'id': 'gone', 'artist': 'Lost', 'title': 'File', 'suffix': 'mp3'},
    'gone2': {'id': 'gone2', 'artist': 'Lost', 'title': 'File 2', 'suffix': 'mp3'},
    'gone3': {'id': 'gone3', 'artist': 'Lost', 'title': 'File 3', 'suffix': 'mp3'},
    'slow': {'id': 'slow', 'artist': 'Slow', 'title': 'Song', 'suffix': 'wav'},
    'short': {'id': 'short', 'artist': 'Cut', 'title': 'Short', 'suffix': 'wav'},
}
NAMES = {'s1': 'Orla - Paper Boats (Original Mix).aiff', 's2': 'AC_DC - What_ _Now__ _1__2_.mp3', 's3': 'Tessel - Slow Signal.flac',
         's4': 'Unknown - No artist.mp3', 'slow': 'Slow - Song.wav'}


def audio(song_id):
    return f'the original file of {song_id} '.encode() * 4096


class FakeNavidrome:
    def __init__(self):
        self.playlists = {'p1': {'id': 'p1', 'name': 'Hard Groove', 'songs': ['s1', 's2', 's3']},
                          'p2': {'id': 'p2', 'name': 'Warm: up?', 'songs': ['s4']}}
        self.asked = []  # (method, id)
        self.sending = threading.Event()  # Set once the slow song's first bytes have gone
        self.release = threading.Event()
        fake = self

        class Handler(BaseHTTPRequestHandler):
            def log_message(self, *args):
                pass

            def do_GET(self):
                url = urllib.parse.urlsplit(self.path)
                query = urllib.parse.parse_qs(url.query)
                name = url.path.removeprefix('/rest/')
                id = query.get('id', [''])[0]
                fake.asked.append((name, id))
                login = query.get('u') == ['user'] and query.get('t') == [hashlib.md5((PASSWORD + query['s'][0]).encode()).hexdigest()]
                ok = {'status': 'ok', 'version': '1.16.1'}
                if login and name == 'download' and not id.startswith('gone'):
                    body = audio(id)
                    self.send_response(200)
                    self.send_header('Content-Type', 'audio/mpeg')
                    self.send_header('Content-Length', str(len(body)))
                    self.end_headers()
                    if id == 'short':  # The connection goes before the whole file has
                        self.wfile.write(body[:1000])
                        self.close_connection = True
                        return
                    if id == 'slow':
                        self.wfile.write(body[:1000])
                        self.wfile.flush()
                        fake.sending.set()
                        fake.release.wait(20)
                        return
                    self.wfile.write(body)
                    return
                if not login:
                    value = {'status': 'failed', 'error': {'code': 40, 'message': 'Wrong username or password'}}
                elif name == 'getPlaylists':
                    value = dict(ok, playlists={'playlist': [{'id': item['id'], 'name': item['name']} for item in fake.playlists.values()]})
                elif name == 'getPlaylist':
                    value = dict(ok, playlist=dict(fake.playlists[id], entry=[SONGS[song] for song in fake.playlists[id]['songs']]))
                else:
                    value = {'status': 'failed', 'error': {'code': 70, 'message': 'not found'}}
                data = json.dumps({'subsonic-response': value}).encode()
                self.send_response(200)
                self.send_header('Content-Type', 'application/json')
                self.send_header('Content-Length', str(len(data)))
                self.end_headers()
                self.wfile.write(data)

        self.server = ThreadingHTTPServer(('127.0.0.1', 0), Handler)
        self.server.daemon_threads = True
        self.url = f'http://127.0.0.1:{self.server.server_port}'
        threading.Thread(target=self.server.serve_forever, daemon=True).start()

    def downloads(self):
        return [id for name, id in self.asked if name == 'download']

    def close(self):
        self.release.set()
        self.server.shutdown()
        self.server.server_close()


class DjPullTest(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory(prefix='djpull-')
        self.addCleanup(temp.cleanup)
        self.home = Path(temp.name)
        install_secret_tool(self.home / 'bin', self.home / 'secrets')
        (self.home / 'secrets/navidrome').write_text(f'user:{PASSWORD}')
        self.drive = self.home / 'Dj Music'
        self.drive.mkdir()
        self.navidrome = FakeNavidrome()
        self.addCleanup(self.navidrome.close)
        self.env = dict(os.environ, PATH=f'{self.home / "bin"}:{os.environ["PATH"]}')

    def command(self, *args, folder=None):
        return ['python3', str(SCRIPT), args[0], self.navidrome.url, str(folder or self.drive), *args[1:]]

    def run_script(self, *args, folder=None):
        ran = subprocess.run(self.command(*args, folder=folder), capture_output=True, text=True, env=self.env, timeout=60)
        self.assertNotIn(PASSWORD, ran.stdout + ran.stderr)
        self.assertEqual(ran.stderr, '')
        return [json.loads(line) for line in ran.stdout.splitlines()]

    def pull(self, playlist, folder=None):
        events = self.run_script('pull', playlist, folder=folder)
        self.assertEqual(events[-1]['event'], 'done', events)
        return events[-1], events[:-1]

    def files(self):
        return sorted(str(path.relative_to(self.drive)) for path in self.drive.rglob('*') if path.is_file())

    def state(self):
        return json.loads((self.drive / '.djpull.json').read_text())

    def own(self, *ids, folder='Hard Groove', playlist='p1'):  # The state with those songs' files as the playlist's own
        return {playlist: {'folder': folder, 'files': {NAMES[id]: {'song': id, 'size': len(audio(id))} for id in ids}}}

    def test_a_playlist_comes_as_its_original_files_under_safe_names_and_a_second_run_does_nothing(self):
        done, events = self.pull('p1')
        self.assertEqual((done['state'], done['added'], done['removed'], done['failed'], done['stopped']), ('ok', 3, 0, [], False), done)
        self.assertEqual(done['folder'], str(self.drive / 'Hard Groove'))
        self.assertEqual(self.files(), sorted(['.djpull.json'] + [f'Hard Groove/{NAMES[id]}' for id in ('s1', 's2', 's3')]))
        self.assertEqual((self.drive / 'Hard Groove' / NAMES['s2']).read_bytes(), audio('s2'))
        self.assertEqual(self.state(), self.own('s1', 's2', 's3'))
        self.assertEqual([event['event'] for event in events], ['start', 'file', 'file', 'file'])
        self.assertEqual((events[0]['total'], events[2]['index'], events[2]['name']), (3, 2, NAMES['s2']))

        again, events = self.pull('p1')
        self.assertEqual((again['state'], again['added'], again['removed']), ('ok', 0, 0), again)
        self.assertEqual(events, [{'event': 'start', 'playlist': 'Hard Groove', 'folder': done['folder'], 'total': 0, 'remove': 0}])
        self.assertEqual(self.navidrome.downloads(), ['s1', 's2', 's3'], 'nothing is downloaded twice')

        self.navidrome.playlists['p3'] = {'id': 'p3', 'name': 'Empty', 'songs': []}
        empty, _ = self.pull('p3')
        self.assertEqual((empty['state'], empty['folder']), ('ok', str(self.drive)), 'no folder is made for nothing, so the one to open is its parent')
        self.assertFalse((self.drive / 'Empty').exists())

        other, _ = self.pull('p2')  # A name with what exFAT refuses, and a song with no artist
        self.assertEqual(other['added'], 1, other)
        self.assertTrue((self.drive / 'Warm_ up_' / NAMES['s4']).is_file(), self.files())

    def test_only_its_own_files_go_when_their_songs_leave_the_playlist(self):
        folder = self.drive / 'Hard Groove'
        folder.mkdir()
        (folder / 'my own edit.wav').write_bytes(b'mine')
        (folder / NAMES['s3']).write_bytes(b'mine too, with a song\'s name')
        self.pull('p1')
        self.assertEqual((folder / NAMES['s3']).read_bytes(), b'mine too, with a song\'s name', 'a file already there is not written over')
        self.assertEqual(self.navidrome.downloads(), ['s1', 's2'])

        self.navidrome.playlists['p1']['songs'] = ['s2']  # s1 (its own) and s3 (theirs) have left the playlist
        done, events = self.pull('p1')
        self.assertEqual((done['state'], done['added'], done['removed'], events[0]['remove']), ('ok', 0, 1, 1), done)
        self.assertEqual(self.files(), ['.djpull.json', f'Hard Groove/{NAMES["s2"]}', f'Hard Groove/{NAMES["s3"]}', 'Hard Groove/my own edit.wav'])
        self.assertEqual(self.state(), self.own('s2'))

    def test_a_file_of_its_own_that_has_been_replaced_is_no_longer_its_own(self):
        self.pull('p1')
        (self.drive / 'Hard Groove' / NAMES['s1']).write_bytes(b'their own rip, under the same name')
        self.navidrome.playlists['p1']['songs'] = ['s2', 's3']
        done, _ = self.pull('p1')
        self.assertEqual((done['state'], done['removed']), ('ok', 0), done)
        self.assertEqual((self.drive / 'Hard Groove' / NAMES['s1']).read_bytes(), b'their own rip, under the same name')
        self.assertEqual(self.state(), self.own('s2', 's3'), 'and it is forgotten, so no later run removes it')

    def test_a_playlist_renamed_on_the_server_has_its_own_files_moved_and_not_downloaded_again(self):
        self.pull('p1')
        (self.drive / 'Hard Groove/my own edit.wav').write_bytes(b'mine')
        self.navidrome.playlists['p1']['name'] = 'Harder Groove'
        self.assertEqual(self.run_script('status')[0]['playlists'],
                         {'p1': {'folder': 'Hard Groove', 'missing': 0, 'stale': 0, 'renamed': True}})
        done, _ = self.pull('p1')
        self.assertEqual((done['state'], done['added'], done['removed'], done['folder']), ('ok', 0, 0, str(self.drive / 'Harder Groove')), done)
        self.assertEqual(self.navidrome.downloads(), ['s1', 's2', 's3'], 'nothing is downloaded again')
        self.assertEqual(self.files(), sorted(['.djpull.json', 'Hard Groove/my own edit.wav'] + [f'Harder Groove/{NAMES[id]}' for id in ('s1', 's2', 's3')]),
                         'their own file stays where it was, in the old folder')
        self.assertEqual(self.state(), self.own('s1', 's2', 's3', folder='Harder Groove'))

    def test_two_playlists_in_one_folder_leave_each_others_files(self):
        self.navidrome.playlists['p2'] = {'id': 'p2', 'name': 'Hard Groove.', 'songs': ['s4']}  # The same folder once made safe
        self.pull('p1')
        self.pull('p2')
        self.pull('p1')
        self.assertEqual(self.files(), sorted(['.djpull.json'] + [f'Hard Groove/{NAMES[id]}' for id in ('s1', 's2', 's3', 's4')]))
        self.assertEqual(self.navidrome.downloads(), ['s1', 's2', 's3', 's4'])

    def test_another_folder_gets_the_playlist_whole_and_the_one_before_keeps_its_files_and_its_list(self):
        self.pull('p1')
        before = {path: (self.drive / path).read_bytes() for path in self.files()}
        other = self.home / 'Downloads'
        other.mkdir()
        done, _ = self.pull('p1', folder=other)
        self.assertEqual((done['state'], done['added'], done['removed'], done['folder']), ('ok', 3, 0, str(other / 'Hard Groove')), done)
        self.assertEqual(json.loads((other / '.djpull.json').read_text()), self.own('s1', 's2', 's3'))
        self.assertEqual({path: (self.drive / path).read_bytes() for path in self.files()}, before, 'nothing in the folder before changed')

        self.navidrome.playlists['p1']['songs'] = ['s1']  # Two songs leave: only the folder asked for loses them
        done, _ = self.pull('p1', folder=other)
        self.assertEqual(done['removed'], 2, done)
        self.assertEqual({path: (self.drive / path).read_bytes() for path in self.files()}, before)
        done, _ = self.pull('p1')  # Back to the first folder: it goes on from its own list
        self.assertEqual((done['added'], done['removed']), (0, 2), done)
        self.assertEqual(self.navidrome.downloads(), ['s1', 's2', 's3'] * 2)

    def test_a_playlists_folder_moved_away_says_nothing_and_is_downloaded_again_when_asked(self):
        self.pull('p1')
        (self.drive / 'Hard Groove').rename(self.home / 'moved by hand')
        self.assertEqual(self.run_script('status')[0]['playlists'], {}, 'no longer downloaded here')
        done, _ = self.pull('p1')
        self.assertEqual((done['state'], done['added'], done['removed']), ('ok', 3, 0), done)
        self.assertEqual(self.state(), self.own('s1', 's2', 's3'))
        self.assertEqual(len(list((self.home / 'moved by hand').iterdir())), 3, 'and what they moved is theirs')

    def test_a_drive_that_is_not_there_is_said_and_nothing_is_done(self):
        self.drive.rmdir()
        done, events = self.pull('p1')
        self.assertEqual((done['state'], done['added'], events), ('no_folder', 0, []), done)
        self.assertIn('is not there', done['error'])
        self.assertFalse(self.drive.exists(), 'the folder is not made in the drive\'s place')
        self.assertEqual(self.navidrome.asked, [])
        self.assertEqual(self.run_script('status'), [{'state': 'ok', 'error': '', 'there': False, 'playlists': {}}])

    def test_a_file_the_drive_refuses_is_reported_and_the_rest_arrive(self):
        (self.drive / 'Hard Groove').mkdir()
        (self.drive / 'Hard Groove' / (NAMES['s2'] + '.part')).mkdir()  # Where s2 would be written: opening it fails
        done, events = self.pull('p1')
        self.assertEqual((done['state'], done['added']), ('ok', 2), done)
        self.assertEqual(done['failed'], [{'name': NAMES['s2'], 'error': 'Is a directory'}])
        self.assertIn({'event': 'failed', 'name': NAMES['s2'], 'error': 'Is a directory'}, events)
        self.assertEqual(self.files(), ['.djpull.json', f'Hard Groove/{NAMES["s1"]}', f'Hard Groove/{NAMES["s3"]}'])
        self.assertEqual(self.state(), self.own('s1', 's3'))

    def test_a_song_the_server_has_no_file_for_is_reported_and_three_in_a_row_end_the_run(self):
        self.navidrome.playlists['p1']['songs'] = ['gone', 's1', 'gone2', 'gone3', 's3']
        done, _ = self.pull('p1')
        self.assertEqual((done['state'], done['added'], [problem['name'] for problem in done['failed']]),
                         ('ok', 2, ['Lost - File.mp3', 'Lost - File 2.mp3', 'Lost - File 3.mp3']), done)
        self.assertEqual([path for path in self.files() if path.endswith('.part')], [])

        self.navidrome.playlists['p1']['songs'] = ['short', 's1']
        done, _ = self.pull('p1')
        self.assertEqual([problem['name'] for problem in done['failed']], ['Cut - Short.wav'], 'a file the server cut short is not kept')
        self.assertNotIn('Hard Groove/Cut - Short.wav', self.files())

        self.navidrome.playlists['p2']['songs'] = ['gone', 'gone2', 'gone3', 's4']
        done, _ = self.pull('p2')
        self.assertEqual((done['state'], done['added'], len(done['failed'])), ('unreachable', 0, 3), done)
        self.assertNotIn('s4', self.navidrome.downloads())

    def test_stopped_mid_download_it_leaves_no_partial_file_and_keeps_what_had_arrived(self):
        self.navidrome.playlists['p1']['songs'] = ['s1', 'slow', 's3']
        running = subprocess.Popen(self.command('pull', 'p1'), stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True, env=self.env)
        self.addCleanup(running.kill)
        self.assertTrue(self.navidrome.sending.wait(20), 'the slow song never started')
        part = self.drive / 'Hard Groove' / (NAMES['slow'] + '.part')
        for _ in range(200):  # Its first bytes are on their way to the part
            if part.exists():
                break
            threading.Event().wait(0.05)
        self.assertTrue(part.exists(), 'the download is written beside its place')
        running.send_signal(signal.SIGTERM)
        out, err = running.communicate(timeout=20)
        done = json.loads(out.splitlines()[-1])
        self.assertEqual((err, done['event'], done['state'], done['stopped'], done['added']), ('', 'done', 'ok', True, 1), out)
        self.assertEqual(self.files(), ['.djpull.json', f'Hard Groove/{NAMES["s1"]}'])
        self.assertEqual(self.state(), self.own('s1'))

    def test_status_says_for_each_playlist_downloaded_to_the_folder_what_a_pull_would_do(self):
        (self.drive / 'Warm_ up_').mkdir()  # A folder of a playlist's name that was never downloaded: theirs, and no download
        self.assertEqual(self.run_script('status')[0]['playlists'], {}, 'none was downloaded yet')
        self.pull('p1')
        self.navidrome.playlists['p1']['songs'] = ['s1', 's3', 's4']  # s2 left, s4 came
        answer = self.run_script('status')
        self.assertEqual(answer, [{'state': 'ok', 'error': '', 'there': True,
                                   'playlists': {'p1': {'folder': 'Hard Groove', 'missing': 1, 'stale': 1, 'renamed': False}}}])
        self.pull('p1')
        self.assertEqual(self.run_script('status')[0]['playlists'], {'p1': {'folder': 'Hard Groove', 'missing': 0, 'stale': 0, 'renamed': False}})


if __name__ == '__main__':
    unittest.main()
