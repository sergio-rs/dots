#!/usr/bin/env python3
"""scripts/homeserver/music_requests.py against a stand-in for the music's requests service: what it makes of an answer, a
null block, poor fields, the unchanged answer (304), each act's exact body, and what each refusal is. Nothing here leaves
the computer.

Run with: python3 tests/run.py test_music_requests.py
"""
import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from bar_fakes import JsonServer

SCRIPT = Path(__file__).resolve().parent.parent / 'dots/.config/quickshell/ii/scripts/homeserver/music_requests.py'
LIST = 'https://music.youtube.com/playlist?list=PLexample'
SAID = {'version': 1, 'checked': {'followed': {'at': 1767200000, 'ok': True}, 'better': {'at': 1767200100, 'ok': False}},
        'followed': [{'name': 'Night Drive', 'url': LIST, 'playlist': 'aB3xYz', 'tracks': 216, 'coming': [{'artist': 'Rowan', 'title': 'Night Train', 'since': 1767199000}],
                      'missing': [{'id': 'm1', 'artist': 'Vera Lund', 'title': 'Low Tide', 'at': 1767100000, 'can': ['search']}], 'can': ['unfollow']}],
        'inbox': {'waiting': [{'url': 'https://open.spotify.com/playlist/example', 'at': 1767200050}], 'refused': [{'url': 'https://www.deezer.com/playlist/1', 'at': 1767190000, 'why': 'unreadable'}]},
        'better': {'counts': {'downloading': 1, 'none': 1},
                   'songs': [{'id': '9f2c', 'artist': 'Rowan', 'title': 'Midnight Sun', 'format': 'MP3', 'state': 'downloading', 'percent': 41, 'can': ['forget']},
                             {'id': '77a0', 'artist': 'Vera Lund', 'title': 'Glass', 'format': 'MP3', 'state': 'none', 'searched': 1767180000, 'can': ['forget', 'search'], 'pending': 'search'}],
                   'swapped': [{'artist': 'Rowan', 'title': 'Early Light', 'from': 'MP3', 'to': 'FLAC', 'at': 1767150000}]}}


class MusicRequestsTest(unittest.TestCase):
    def setUp(self):
        self.said, self.status, self.etag, self.refusal = SAID, 200, '"one"', {}
        self.server = JsonServer(self.handle)
        self.addCleanup(self.server.close)
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.home = Path(temp.name)

    def handle(self, method, path, headers, body):
        if path != ('/api/requests' if method == 'GET' else path):
            return 404, {}
        if method == 'GET' and self.status == 200 and headers.get('If-None-Match') == self.etag:
            return 304, b''
        return self.status, (self.said if method == 'GET' else self.refusal), 'application/json', {'ETag': self.etag, 'Location': self.server.url + '/elsewhere'}

    def run_script(self, *args):
        env = {**os.environ, 'HOME': str(self.home), 'XDG_CACHE_HOME': str(self.home / 'cache'), 'XDG_STATE_HOME': str(self.home / 'state')}
        done = subprocess.run([sys.executable, str(SCRIPT), *args], env=env, capture_output=True, text=True, timeout=30)
        self.assertEqual((done.returncode, done.stderr), (0, ''))
        return json.loads(done.stdout)

    def list(self):
        return self.run_script('list', self.server.url + '/')

    # ---- list ----
    def test_what_it_makes_of_an_answer(self):
        said = self.list()
        self.assertEqual((said['state'], said['base'], said['checked']), ('ok', self.server.url, {'followed': {'at': 1767200000000, 'ok': True}, 'better': {'at': 1767200100000, 'ok': False}}))
        [followed] = said['followed']
        self.assertEqual((followed['key'], followed['name'], followed['playlist'], followed['tracks']), (LIST, 'Night Drive', 'aB3xYz', 216))
        self.assertEqual([(song['artist'], song['title'], song['at']) for song in followed['coming'] + followed['missing']], [('Rowan', 'Night Train', 1767199000000), ('Vera Lund', 'Low Tide', 1767100000000)])
        self.assertEqual([followed['can'], followed['pending'], [followed['missing'][0][name] for name in ('key', 'id', 'list', 'can', 'pending')]], [['unfollow'], '', [LIST + '\nm1', 'm1', LIST, ['search'], '']])
        self.assertEqual([(one['url'], one['at'], one['why']) for one in said['waiting'] + said['refused']],
                         [('https://open.spotify.com/playlist/example', 1767200050000, ''), ('https://www.deezer.com/playlist/1', 1767190000000, 'unreadable')])
        self.assertEqual(said['songs'][0], {'key': '9f2c', 'artist': 'Rowan', 'title': 'Midnight Sun', 'format': 'MP3', 'state': 'downloading', 'percent': 41, 'searched': 0, 'can': ['forget'], 'pending': ''})
        self.assertEqual([said['songs'][1][name] for name in ('percent', 'searched', 'can', 'pending')], [None, 1767180000000, ['forget', 'search'], 'search'])
        self.assertEqual([(song['title'], song['from'], song['to'], song['at']) for song in said['swapped']], [('Early Light', 'MP3', 'FLAC', 1767150000000)])

    def test_the_same_answer_is_not_sent_again(self):
        first = self.list()
        self.assertEqual(self.list(), first)
        self.assertEqual([headers.get('If-None-Match') for _, _, headers, _ in self.server.requests], [None, '"one"'])
        self.etag, self.said = '"two"', {**SAID, 'followed': []}
        self.assertEqual(self.list()['followed'], [])
        (self.home / 'cache/quickshell/media/library/music-requests.json').write_text('{"base": ')  # Cut short, as a full disk leaves it
        self.assertEqual(self.list()['state'], 'ok')

    def test_a_block_whose_pass_has_written_nothing_is_none(self):
        self.said = {'version': 1, 'checked': {'followed': None, 'better': None}, 'followed': None, 'inbox': None, 'better': None}
        said = self.list()
        self.assertEqual([said[name] for name in ('followed', 'songs', 'swapped', 'waiting', 'refused', 'counts', 'checked')], [None, None, None, [], None, {}, {'followed': None, 'better': None}])

    def test_a_field_of_the_wrong_type_is_none(self):
        for value in ('text', 3, -1, 2.5, True, {'a': 1}, [1], None, float('nan'), 1e400, 10 ** 30):
            song = {name: value for name in SAID['better']['songs'][1]}
            self.said = {'checked': {'followed': {'at': value, 'ok': value}, 'better': value}, 'followed': [value, {name: value for name in SAID['followed'][0]}, {'name': 'x', 'coming': value, 'missing': [value, {'title': value}]}],
                         'inbox': {'waiting': [value, {'url': value}], 'refused': value}, 'better': {'counts': {'none': value}, 'songs': [value, song, {**song, 'id': 'x'}], 'swapped': [value, {'title': 'x', 'at': value, 'from': value}]}}
            said = self.list()
            self.assertEqual(said['state'], 'ok', value)
            good = next(song for song in said['songs'] if song['key'] == 'x')
            self.assertEqual((good['can'], good['pending']), ([], ''), value)
            self.assertIn(type(good['percent']), (int, type(None)))
            self.assertEqual(said['waiting'], [], value)
            for name in ('checked', 'inbox', 'better', 'followed'):
                self.said = {**SAID, name: value}
                self.assertEqual(self.list()['state'], 'ok', (name, value))

    def test_what_a_playlist_and_a_song_it_lacks_take(self):
        def made(**fields):
            self.said, self.etag = {**SAID, 'followed': [{**SAID['followed'][0], **fields}]}, self.etag + 'x'
            [one] = self.list()['followed']
            return [one['can'], one['pending'], [(song['can'], song['pending']) for song in one['missing']]]
        song = SAID['followed'][0]['missing'][0]
        self.assertEqual(made(pending='unfollow', missing=[{**song, 'pending': 'search'}]), [['unfollow'], 'unfollow', [(['search'], 'search')]])
        self.assertEqual(made(can=['search', 'forget'], pending='search', missing=[{**song, 'can': ['unfollow', 'forget'], 'pending': 'forget'}]), [[], '', [([], '')]], "another's acts are none of theirs")
        self.assertEqual(made(can=None, missing=[{name: value for name, value in song.items() if name not in ('can', 'id')}, {**song, 'id': None}]), [[], '', [([], '')] * 2], 'nor is there one with nothing to name it by')
        self.assertEqual(made(url='file:///x'), [[], '', [([], '')]])

    def test_no_two_rows_have_one_key(self):
        track = {'artist': 'Rowan', 'title': 'Night Train'}
        self.said = {**SAID, 'followed': [{**SAID['followed'][0], 'coming': [track, track]}] * 2, 'better': {'songs': SAID['better']['songs'] * 2, 'swapped': [track] * 3}}
        said = self.list()
        for rows in (said['followed'], said['followed'][0]['coming'], said['songs'], said['swapped']):
            self.assertEqual(len({row['key'] for row in rows}), len(rows))
        self.assertEqual(len(said['songs']), 2)

    def test_only_an_address_of_the_web_is_one(self):
        bad = ('file:///etc/hostname', 'javascript:alert(1)', 'music.youtube.com/x', 'https://', 'https://a b', 'https://' + 'a' * 2001, 5)
        self.said = {**SAID, 'inbox': {'waiting': [{'url': url} for url in bad]}, 'followed': [{'name': str(at), 'url': url, 'playlist': '../x'} for at, url in enumerate(bad)]}
        said = self.list()
        self.assertEqual((said['waiting'], {(one['url'], one['playlist']) for one in said['followed']}), ([], {('', '')}))

    def test_what_is_not_its_answer(self):
        for said in (b'<html>Sign in</html>', b'[]', {'error': 'sign in'}):
            self.said = said
            self.assertEqual(self.list()['state'], 'unreachable', said)

    def test_refused_and_down(self):
        for status, state in ((403, 'rejected'), (302, 'rejected'), (404, 'gone'), (503, 'busy'), (500, 'unreachable')):
            self.status = status
            self.assertEqual(self.list()['state'], state, status)
        self.assertNotIn('/elsewhere', [path for _, path, _, _ in self.server.requests], 'a redirect is not followed')
        self.assertEqual(self.run_script('list', 'http://127.0.0.1:1')['state'], 'unreachable')

    # ---- act ----
    def test_each_act_is_sent_once_as_it_is_from_the_services_own_origin(self):
        self.status = 204
        self.assertEqual(self.run_script('act', self.server.url + '/', 'links', json.dumps({'url': LIST})), {'error': '', 'state': 'ok'})
        self.assertEqual(self.run_script('act', self.server.url, 'better', '{"id": "77a0", "do": "forget"}')['state'], 'ok')
        self.assertEqual(self.run_script('act', self.server.url, 'followed', json.dumps({'url': LIST, 'do': 'search', 'id': 'm1'}))['state'], 'ok')
        self.assertEqual([(method, path, json.loads(body)) for method, path, _, body in self.server.requests],
                         [('POST', '/api/links', {'url': LIST}), ('POST', '/api/better', {'id': '77a0', 'do': 'forget'}), ('POST', '/api/followed', {'url': LIST, 'do': 'search', 'id': 'm1'})])
        for _, _, headers, _ in self.server.requests:
            self.assertEqual((headers['Content-Type'], headers['Origin']), ('application/json', self.server.url))
            self.assertNotIn('Python', headers['User-Agent'])

    def test_what_each_refusal_is(self):
        for status, said, state in ((200, {}, 'unreachable'), (302, {}, 'rejected'), (400, {'error': 'link'}, 'link'), (400, {'error': 'request'}, 'invalid'), (400, b'', 'invalid'), (403, {}, 'rejected'),
                                    (404, {}, 'gone'), (409, {}, 'mismatch'), (500, {}, 'unreachable'), (503, {}, 'busy')):
            self.status, self.refusal = status, said
            self.assertEqual(self.run_script('act', self.server.url, 'links', '{"url": "x"}')['state'], state, (status, said))
        self.assertEqual(len(self.server.requests), 10, 'none sent again, nor followed')
        for said, state in (({'error': 'list'}, 'list'), ({'error': 'song'}, 'gone')):
            self.status, self.refusal = 404, said
            self.assertEqual(self.run_script('act', self.server.url, 'followed', '{"url": "x", "do": "search", "id": "m1"}')['state'], state, said)

    def test_an_answer_cut_short_is_still_an_answer_in_json(self):
        cut = lambda *args: (self.status, b'ff\r\n{"error": "li', 'application/json', {'Transfer-Encoding': 'chunked'})
        self.server.close()
        self.server = JsonServer(cut)
        self.status = 409
        self.assertEqual(self.run_script('act', self.server.url, 'links', '{"url": "x"}')['state'], 'mismatch', 'its status is what counts')
        self.status = 200
        self.assertEqual(self.list()['state'], 'unreachable')


if __name__ == '__main__':
    unittest.main()
