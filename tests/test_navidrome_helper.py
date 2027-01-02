#!/usr/bin/env python3
"""The Music tab's Navidrome helper, scripts/music/navidrome.py, against a fake Navidrome and keyring: the
library in pages with each song's genre, year, format, track and disc and each album's year and genre, search, liked songs
and albums, playlist create/add/rename/reorder/remove/delete on their own playlists only, the plays the player reports, and the
proxy that streams and fetches covers with the login, ranges passed through, so no token leaves the helper.
Nothing reaches the real server, keyring or desktop.

Run with: python3 tests/run.py navidrome
"""
import hashlib
import json
import os
import select
import subprocess
import tempfile
import threading
import unittest
import urllib.parse
import urllib.request
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

from bar_fakes import JsonServer, install_secret_tool
from shell_harness import SOURCE

SCRIPT = SOURCE / 'scripts/music/navidrome.py'
PASSWORD = 'navidrome-test-login'
AUDIO = bytes(range(256)) * 64
CUT = 'Techno (Raw'  # How Navidrome gives "Techno (Raw / Deep / Hypnotic)", split at each slash


def entry(number):  # Track 2 is untagged: no genre, year, suffix, track or disc
    tags = {} if number == 2 else {'genre': CUT if number == 3 else 'Techno', 'year': 2024, 'suffix': 'FLAC', 'track': number, 'discNumber': 1 + number % 2}
    return {'id': f's{number}', 'title': f'Track {number}', 'artist': 'Orla' if number % 2 else 'Tessel',
            'artistId': 'ar1' if number % 2 else 'ar2', 'album': '[Unknown Album]', 'albumId': 'al1', 'duration': 300 + number,
            'bpm': 140 if number < 3 else 0, 'coverArt': f'mf-s{number}', 'created': f'2026-12-01T10:00:{number % 60:02d}Z', **tags}


ALBUM = {'id': 'al1', 'name': '[Unknown Album]', 'artist': 'Various', 'coverArt': 'al-al1', 'created': '2026-12-01T09:00:00Z', 'year': 2024,
         'genre': 'Techno'}


class FakeNavidrome:
    def __init__(self, songs=501):
        self.songs = [entry(number) for number in range(1, songs + 1)]
        self.searched = []
        self.starred = []
        self.starredAlbums = []
        self.playlists = {'p1': {'id': 'p1', 'name': 'Hard Groove', 'owner': 'user', 'readonly': False, 'songs': ['s1', 's2', 's3']},
                          'smart': {'id': 'smart', 'name': 'Smart', 'owner': 'user', 'readonly': True, 'validUntil': '2026-12-31T10:00:00Z', 'comment': 'New songs', 'songs': ['s1']},
                          'theirs': {'id': 'theirs', 'name': 'Ana', 'owner': 'ana', 'readonly': False, 'songs': ['s2']}}
        self.writes = []
        self.failing = set()  # Calls the server fails, as a Navidrome with a full disk would
        self.queries = []
        self.ranges = []
        fake = self

        class Handler(BaseHTTPRequestHandler):
            def log_message(self, *args):
                pass

            def do_GET(self):
                url = urllib.parse.urlsplit(self.path)
                query = urllib.parse.parse_qs(url.query)
                fake.queries.append(query)
                login = query.get('u') == ['user'] and query.get('t') == [hashlib.md5((PASSWORD + query['s'][0]).encode()).hexdigest()]
                name = url.path.removeprefix('/rest/')
                if login and name in ('stream', 'getCoverArt'):
                    body = AUDIO if name == 'stream' else b'cover ' + query['id'][0].encode()
                    start = 0
                    if self.headers.get('Range'):
                        fake.ranges.append(self.headers['Range'])
                        start = int(self.headers['Range'].removeprefix('bytes=').split('-')[0])
                    self.send_response(206 if start else 200)
                    self.send_header('Content-Type', 'audio/mpeg' if name == 'stream' else 'image/jpeg')
                    self.send_header('Content-Length', str(len(body) - start))
                    if name == 'getCoverArt' and query['id'][0] == 'missing':  # Navidrome's placeholder, when it can't read a cover
                        self.send_header('Cache-Control', 'no-store')
                    if start:
                        self.send_header('Content-Range', f'bytes {start}-{len(body) - 1}/{len(body)}')
                    self.end_headers()
                    self.wfile.write(body[start:])
                    return
                value = fake.answer(name, query) if login else {'status': 'failed', 'error': {'code': 40, 'message': 'Wrong username or password'}}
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

    def close(self):
        self.server.shutdown()
        self.server.server_close()

    def listed(self, playlist):
        return dict(playlist, songCount=len(playlist['songs']), entry=[next(s for s in self.songs if s['id'] == id) for id in playlist['songs']])

    def answer(self, name, query):
        ok = {'status': 'ok', 'version': '1.16.1'}
        one = lambda key: query.get(key, [''])[0]
        if name == 'ping':
            return ok
        if name == 'search3':
            words, offset, count = one('query').lower(), int(one('songOffset') or 0), int(one('songCount'))
            songs = [song for song in self.songs if words in song['title'].lower()][offset:offset + count]
            self.searched.append({key: one(key) for key in ('songOffset', 'songCount', 'albumOffset', 'albumCount', 'artistOffset', 'artistCount')})
            albums = [{'id': 'al1', 'name': '[Unknown Album]', 'songCount': len(self.songs)}][int(one('albumOffset') or 0):]
            return dict(ok, searchResult3={'song': songs, 'album': albums[:int(one('albumCount') or 0)], 'artist': []})
        if name == 'getAlbumList2':
            return dict(ok, albumList2={'album': [dict(ALBUM, songCount=len(self.songs))] if not int(one('offset') or 0) else []})
        if name == 'getArtists':
            return dict(ok, artists={'index': [{'name': 'P', 'artist': [{'id': 'ar1', 'name': 'Orla'}]},
                                               {'name': 'S', 'artist': [{'id': 'ar2', 'name': 'Tessel'}, {'id': 'ar9', 'name': 'Nobody'}]}]})
        if name == 'getPlaylists':
            return dict(ok, playlists={'playlist': [self.listed(playlist) for playlist in self.playlists.values()]})
        if name == 'getPlaylist':
            return dict(ok, playlist=self.listed(self.playlists[one('id')]))
        if name == 'getStarred2':
            return dict(ok, starred2={'song': [dict(next(s for s in self.songs if s['id'] == id), starred='2026-12-11T10:00:00Z')
                                               for id in self.starred],
                                      **({'album': [dict({key: value for key, value in ALBUM.items() if key != 'name'}, title=ALBUM['name'],  # As a Child
                                                           songCount=len(self.songs), starred='2026-12-11T10:00:00Z')]}
                                         if self.starredAlbums else {})})
        self.writes.append((name, {key: value for key, value in query.items() if key not in ('u', 't', 's', 'v', 'c', 'f')}))
        if name in self.failing:
            return {'status': 'failed', 'error': {'code': 0, 'message': 'database is locked'}}
        if name == 'scrobble':
            return ok
        if name == 'createPlaylist' and one('playlistId'):
            self.playlists[one('playlistId')]['songs'] = query.get('songId', [])
            return ok
        if name == 'createPlaylist':
            self.playlists['new'] = {'id': 'new', 'name': one('name'), 'owner': 'user', 'readonly': False, 'songs': query.get('songId', [])}
            return dict(ok, playlist=self.listed(self.playlists['new']))
        if name == 'updatePlaylist':
            playlist = self.playlists[one('playlistId')]
            playlist['name'] = one('name') or playlist['name']
            playlist['songs'] += query.get('songIdToAdd', [])
            return ok
        if name == 'star':
            self.starred += [id for id in query.get('id', []) if id not in self.starred]
            self.starredAlbums += [id for id in query.get('albumId', []) if id not in self.starredAlbums]
            return ok
        if name == 'unstar':
            self.starred = [id for id in self.starred if id not in query.get('id', [])]
            self.starredAlbums = [id for id in self.starredAlbums if id not in query.get('albumId', [])]
            return ok
        if name == 'deletePlaylist':
            del self.playlists[one('id')]
            return ok
        return {'status': 'failed', 'error': {'code': 70, 'message': 'not found'}}


class NavidromeHelperTest(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory(prefix='navidrome-helper-')
        self.addCleanup(temp.cleanup)
        self.home = Path(temp.name)
        self.secrets = self.home / 'secrets'
        install_secret_tool(self.home / 'bin', self.secrets)
        (self.secrets / 'navidrome').write_text(f'user:{PASSWORD}')
        self.navidrome = FakeNavidrome()
        self.addCleanup(self.navidrome.close)
        self.output = ''

    def start(self, url=None):
        env = dict(os.environ, PATH=f'{self.home / "bin"}:{os.environ["PATH"]}')
        helper = subprocess.Popen(['python3', str(SCRIPT), self.navidrome.url if url is None else url], stdin=subprocess.PIPE,
                                  stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True, env=env)
        self.addCleanup(helper.kill)
        self.helper = helper
        return self.line()

    def line(self):
        ready, _, _ = select.select([self.helper.stdout], [], [], 20)
        self.assertTrue(ready, 'the helper answered nothing within 20 s')
        line = self.helper.stdout.readline()
        self.output += line
        self.assertNotIn(PASSWORD, line)
        return json.loads(line)

    def ask(self, command, **args):
        id = len(self.output.splitlines()) + 1
        self.helper.stdin.write(json.dumps({'id': id, 'command': command, **args}) + '\n')
        self.helper.stdin.flush()
        while True:
            answer = self.line()
            if answer['id'] == id:
                return answer

    def test_the_library_comes_in_pages_with_songs_albums_and_the_artists_that_have_songs(self):
        login = self.start()
        self.assertEqual((login['state'], login['id']), ('ok', 0), login)
        library = self.ask('library')
        self.assertEqual(library['state'], 'ok', library)
        self.assertEqual(len(library['songs']), 501, 'the second page of songs is asked for too')
        self.assertEqual(library['songs'][0], {'id': 's1', 'title': 'Track 1', 'artist': 'Orla', 'artistId': 'ar1', 'album': '[Unknown Album]',
                                               'albumId': 'al1', 'duration': 301, 'bpm': 140, 'cover': 'mf-s1',
                                               'created': '2026-12-01T10:00:01Z', 'genre': 'Techno', 'year': 2024, 'format': 'flac', 'track': 1, 'disc': 2})
        untagged = library['songs'][1]
        self.assertEqual((untagged['id'], untagged['genre'], untagged['year'], untagged['format'], untagged['track'], untagged['disc']), ('s2', '', 0, '', 0, 0))
        self.assertEqual(library['songs'][2]['genre'], 'Techno (Raw)', 'a genre cut short in its brackets has them closed')
        self.assertEqual(library['albums'], [{'id': 'al1', 'name': '[Unknown Album]', 'artist': 'Various', 'songCount': 501, 'cover': 'al-al1',
                                              'created': '2026-12-01T09:00:00Z', 'year': 2024, 'genre': 'Techno'}])
        self.assertEqual(library['artists'], [{'id': 'ar1', 'name': 'Orla', 'songCount': 251}, {'id': 'ar2', 'name': 'Tessel', 'songCount': 250}])
        found = self.ask('search', words='Track 50')
        self.assertEqual([song['id'] for song in found['songs']], ['s50', 's500', 's501'])
        self.assertEqual(self.navidrome.writes, [])

    def test_a_search_comes_a_page_of_each_kind_at_a_time_from_where_each_left_off(self):
        self.start()
        first = self.ask('search', words='Track 1')  # Track 1, 10-19 and 100-199: 111 songs, and the one album
        self.assertEqual((len(first['songs']), len(first['albums']), first['more']), (20, 1, {'songs': True, 'albums': False, 'artists': False}))
        second = self.ask('search', words='Track 1', **{'from': {'song': 20}})
        self.assertEqual(self.navidrome.searched[-1], {'songOffset': '20', 'songCount': '20', 'albumOffset': '', 'albumCount': '0',
                                                       'artistOffset': '', 'artistCount': '0'}, 'only the kinds asked for, from their offsets')
        self.assertEqual(([song['id'] for song in second['songs']][:2], second['albums'], second['more']['songs']), (['s109', 's110'], [], True))
        last = self.ask('search', words='Track 1', **{'from': {'song': 100}})
        self.assertEqual((len(last['songs']), last['more']), (11, {'songs': False, 'albums': False, 'artists': False}), 'a short page is the end')

    def test_his_playlists_can_be_made_filled_renamed_reordered_and_deleted_and_no_one_elses(self):
        self.start()
        listed = self.ask('playlists')['playlists']
        self.assertEqual([(item['id'], item['songCount'], item['readonly']) for item in listed],
                         [('p1', 3, False), ('smart', 1, True), ('theirs', 1, True)])
        self.assertEqual([(item['smart'], item['comment']) for item in listed], [(False, ''), (True, 'New songs'), (False, '')], "somebody else's fills itself no more than yours")
        made = self.ask('create', name='zz probe (delete me)', songs=['s4'])['playlist']
        self.assertEqual((made['id'], made['name'], [song['id'] for song in made['songs']]), ('new', 'zz probe (delete me)', ['s4']))
        added = self.ask('add', playlistId='new', songs=['s5', 's6'])['playlist']
        self.assertEqual([song['id'] for song in added['songs']], ['s4', 's5', 's6'])
        saved = self.ask('save', playlistId='new', name='zz renamed (delete me)', songs=['s6', 's4'])['playlist']
        self.assertEqual((saved['name'], [song['id'] for song in saved['songs']]), ('zz renamed (delete me)', ['s6', 's4']))
        self.assertEqual(self.navidrome.writes[-2:], [('updatePlaylist', {'playlistId': ['new'], 'name': ['zz renamed (delete me)']}),
                                                      ('createPlaylist', {'playlistId': ['new'], 'songId': ['s6', 's4']})])
        writes = len(self.navidrome.writes)
        self.ask('save', playlistId='new', name='zz renamed (delete me)', songs=['s6', 's4'])
        self.assertEqual(len(self.navidrome.writes), writes, 'saving what is already there writes nothing')
        deleted = self.ask('delete', playlistId='new')
        self.assertEqual((deleted['state'], deleted['deleted']), ('ok', 'new'))
        self.assertNotIn('new', self.navidrome.playlists)
        writes = len(self.navidrome.writes)
        for playlist in ('smart', 'theirs'):
            self.assertEqual(self.ask('delete', playlistId=playlist)['state'], 'rejected')
            self.assertEqual(self.ask('add', playlistId=playlist, songs=['s1'])['state'], 'rejected')
        self.assertEqual(len(self.navidrome.writes), writes)

    def test_favourites_are_starred_and_unstarred_on_the_server_several_at_once(self):
        self.start()
        self.assertEqual(self.ask('starred')['songs'], [])
        starred = self.ask('star', songs=['s2', 's3'], on=True)
        self.assertEqual(self.navidrome.writes[-1], ('star', {'id': ['s2', 's3']}), 'one call for both')
        self.assertEqual([song['id'] for song in starred['songs']], ['s2', 's3'], 'the answer is the list as it now is')
        self.assertEqual(starred['songs'][0]['title'], 'Track 2')
        left = self.ask('star', songs=['s2'], on=False)
        self.assertEqual(self.navidrome.writes[-1], ('unstar', {'id': ['s2']}))
        self.assertEqual([song['id'] for song in left['songs']], ['s3'])
        self.assertEqual([song['id'] for song in self.ask('starred')['songs']], ['s3'])

    def test_liked_albums_are_starred_and_unstarred_alone_or_with_songs_in_one_call(self):
        self.start()
        self.assertEqual(self.ask('starred')['albums'], [])
        liked = self.ask('star', albums=['al1'], on=True)
        self.assertEqual(self.navidrome.writes[-1], ('star', {'albumId': ['al1']}), 'no song ids when none are asked')
        self.assertEqual(liked['albums'], [{'id': 'al1', 'name': '[Unknown Album]', 'artist': 'Various', 'songCount': 501, 'cover': 'al-al1',
                                            'created': '2026-12-01T09:00:00Z', 'year': 2024, 'genre': 'Techno'}])
        self.assertEqual(liked['songs'], [])
        self.assertEqual([album['id'] for album in self.ask('starred')['albums']], ['al1'])
        both = self.ask('star', songs=['s3'], albums=['al1'], on=False)
        self.assertEqual(self.navidrome.writes[-1], ('unstar', {'id': ['s3'], 'albumId': ['al1']}), 'one call for both kinds')
        self.assertEqual((both['songs'], both['albums']), ([], []))
        writes = len(self.navidrome.writes)
        self.ask('star', on=True)
        self.assertEqual(len(self.navidrome.writes), writes, 'nothing to star writes nothing')

    def test_a_song_is_reported_playing_now_and_then_played_from_when_it_started(self):
        self.start()
        now = self.ask('scrobble', songId='s3', submission=False, time=1797000000000)
        self.assertEqual((now['state'], now['error']), ('ok', ''), now)
        self.assertEqual(self.navidrome.writes[-1], ('scrobble', {'id': ['s3'], 'submission': ['false']}), 'playing now has no time')
        played = self.ask('scrobble', songId='s3', submission=True, time=1797000000000)
        self.assertEqual(played['state'], 'ok', played)
        self.assertEqual(self.navidrome.writes[-1], ('scrobble', {'id': ['s3'], 'submission': ['true'], 'time': ['1797000000000']}))
        self.assertEqual(len(self.navidrome.writes), 2)

    def test_a_report_the_server_fails_says_so_and_the_helper_answers_the_next_ask(self):
        self.start()
        self.navidrome.failing.add('scrobble')
        failed = self.ask('scrobble', songId='s3', submission=True, time=1797000000000)
        self.assertNotEqual(failed['state'], 'ok', failed)
        self.assertEqual(len([write for write in self.navidrome.writes if write[0] == 'scrobble']), 1, 'asked once, not again')
        self.assertEqual(self.ask('playlists')['state'], 'ok')

    def test_the_proxy_streams_and_fetches_covers_with_the_login_and_passes_ranges(self):
        proxy = self.start()['proxy']
        self.assertTrue(proxy.startswith('http://127.0.0.1:'), proxy)
        with urllib.request.urlopen(f'{proxy}/stream/s1') as answer:
            self.assertEqual((answer.status, answer.headers['Content-Type'], answer.read()), (200, 'audio/mpeg', AUDIO))
        with urllib.request.urlopen(urllib.request.Request(f'{proxy}/stream/s1', headers={'Range': 'bytes=1000-'})) as answer:
            self.assertEqual((answer.status, answer.headers['Content-Range'], answer.read()), (206, f'bytes 1000-{len(AUDIO) - 1}/{len(AUDIO)}', AUDIO[1000:]))
        self.assertEqual(self.navidrome.ranges, ['bytes=1000-'])
        with urllib.request.urlopen(f'{proxy}/cover/mf-s1?size=96') as answer:
            self.assertEqual(answer.read(), b'cover mf-s1')
        self.assertEqual(self.navidrome.queries[-1]['size'], ['96'])
        with urllib.request.urlopen(f'{proxy}/cover/dc-al1:1?size=96') as answer:  # A disc's cover: the album, then the disc
            self.assertEqual(answer.read(), b'cover dc-al1:1')
        with urllib.request.urlopen(f'{proxy}/cover/missing') as answer:  # Not to be kept: the shell asks again later
            self.assertEqual(answer.headers['Cache-Control'], 'no-store')
        for path in ('/stream/../rest/getPlaylists', '/stream/s1;rm', '/rest/ping', '/cover/'):
            with self.assertRaises(urllib.error.HTTPError, msg=path) as refused:
                urllib.request.urlopen(proxy + path)
            self.assertEqual(refused.exception.code, 404, path)

    def test_a_song_sent_on_to_another_server_still_starts_where_it_was_asked(self):
        front = JsonServer(lambda _, path, *__: (302, b'', 'text/plain', {'Location': self.navidrome.url + path}))
        self.addCleanup(front.close)
        proxy = self.start(front.url)['proxy']
        with urllib.request.urlopen(urllib.request.Request(f'{proxy}/stream/s1', headers={'Range': 'bytes=1000-'})) as answer:
            self.assertEqual((answer.status, answer.read()), (206, AUDIO[1000:]))

    def test_without_a_login_or_with_a_wrong_one_every_answer_says_so(self):
        (self.secrets / 'navidrome').write_text('user:wrong')
        self.assertEqual(self.start()['state'], 'rejected')
        self.assertEqual(self.ask('playlists')['state'], 'rejected')
        (self.secrets / 'navidrome').unlink()
        login = self.start()
        self.assertEqual((login['state'], login['proxy']), ('not_configured', ''))
        self.assertEqual(self.ask('library')['state'], 'not_configured')
        self.assertEqual(self.start(url='')['state'], 'not_configured')


if __name__ == '__main__':
    unittest.main()
