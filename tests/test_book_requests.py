#!/usr/bin/env python3
"""The books and manga asked for, scripts/homeserver/book_requests.py, against a stand-in for the library's requests service
and for the two catalogues: what list makes of its answer and of a poor one, that the same answer isn't sent twice, each
act's exact body and what each refusal is called, and what the catalogues find. Nothing reaches a real server.

Run with: python3 tests/run.py book_requests
"""
import http.server
import io
import json
import os
import subprocess
import sys
import tempfile
import threading
import unittest
import urllib.request
from pathlib import Path
from unittest import mock

from shell_harness import SOURCE

SCRIPTS = SOURCE / 'scripts/homeserver'
# The catalogues are the stand-in's too
RUN = '''import sys
sys.path.insert(0, sys.argv[1])
import book_requests
book_requests.BOOKS, book_requests.MANGA = sys.argv[2] + '/books', sys.argv[2] + '/manga'
book_requests.main(sys.argv[3:])
'''
COPY = {'md5': 'a' * 32, 'file': 'b' * 32, 'title': 'The Paper City', 'publisher': 'Lantern House', 'format': 'epub', 'size': '447 kB', 'words': 84210,
        'translator': 'R. Field', 'year': '2019', 'text': 'It was <b>raining</b>.', 'look': 3, 'reasons': [['noTranslator'], ['lostLinks', 3]]}
DESK = {'checked': '2026-12-30T10:00:00Z', 'counts': {'asked': 1, 'held': 1, 'new': 24},
        'need': [{'id': 'kite-days-1', 'kind': 'manga', 'series': 'Kite Days', 'volume': 1, 'state': 'asked', 'by': ['user@example.com', 'another']},
                 {'id': 'paper-city', 'kind': 'book', 'title': 'The Paper City', 'author': 'Ada Moor', 'state': 'held', 'from': 'lists', 'choices': [COPY, {'md5': '../etc', 'refused': True}]}],
        'way': [{'id': 'tide-1', 'kind': 'manga', 'series': 'Tide', 'volume': 1, 'state': 'downloading', 'ahead': 0, 'copy': 1, 'copies': 3}],
        'lost': [{'id': 'quiet-hour', 'kind': 'book', 'title': 'The Quiet Hour', 'author': 'Ben Marsh', 'state': 'notfound', 'copies': 2, 'why': ['language'], 'tried': '2026-12-29T10:00:00Z'}],
        'arrived': [{'id': 7, 'kind': 'book', 'name': 'Dracula', 'author': 'Bram Stoker', 'added': '2026-12-29T21:04:11'}],
        'followed': [{'series': 'Low Water', 'last': None}], 'lists': [{'id': 'r1', 'name': 'Prize winners', 'titles': 1210}], 'reading': [],
        'waiting': [{'act': 'approve', 'id': 'kite-days-1'}, {'act': 'follow', 'id': 'soon-1', 'series': 'Tide', 'by': 'user@example.com'}]}


class Server(http.server.BaseHTTPRequestHandler):
    def log_message(self, *args):
        pass

    def say(self, status, body=b'', **headers):
        self.send_response(status)
        for name, value in headers.items():
            self.send_header(name, value)
        self.send_header('Content-Length', str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        self.server.asked.append(('GET', self.path, dict(self.headers), None))
        if self.path.startswith('/books'):
            return self.say(200, json.dumps({'docs': self.server.books}).encode()) if self.server.books is not None else self.say(500)
        if self.path == '/elsewhere':
            return self.say(200, b'{"need": []}')
        if self.server.refuses:
            return self.say(self.server.refuses, Location='/elsewhere')
        if self.headers.get('If-None-Match') == self.server.etag:
            return self.say(304)
        self.say(200, self.server.desk if isinstance(self.server.desk, bytes) else json.dumps(self.server.desk).encode(), ETag=self.server.etag)

    def do_POST(self):
        body = self.rfile.read(int(self.headers['Content-Length']))
        self.server.asked.append(('POST', self.path, dict(self.headers), json.loads(body)))
        if self.path == '/manga':
            return self.say(200, json.dumps({'data': {'Page': {'media': self.server.manga}}}).encode())
        self.say(self.server.refuses or 204, Location='/elsewhere')


class BookRequestsTest(unittest.TestCase):
    def setUp(self):
        self.server = http.server.ThreadingHTTPServer(('127.0.0.1', 0), Server)
        self.server.asked, self.server.refuses, self.server.desk, self.server.etag, self.server.books, self.server.manga = [], None, DESK, '"one"', [], []
        threading.Thread(target=self.server.serve_forever, daemon=True).start()
        self.addCleanup(self.server.server_close)
        self.addCleanup(self.server.shutdown)
        self.url = f'http://127.0.0.1:{self.server.server_port}'
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.home = Path(temp.name)

    def run_script(self, *args):
        env = {**os.environ, 'HOME': str(self.home), 'XDG_CACHE_HOME': str(self.home / 'cache'), 'XDG_STATE_HOME': str(self.home / 'state')}
        done = subprocess.run([sys.executable, '-c', RUN, str(SCRIPTS), self.url, *args], env=env, capture_output=True, text=True, timeout=30)
        self.assertEqual((done.returncode, done.stderr), (0, ''))
        return json.loads(done.stdout.splitlines()[0])

    def list(self):
        return self.run_script('list', self.url + '/')

    def act(self, **body):
        return self.run_script('act', self.url, json.dumps(body))

    # ---- list ----
    def test_what_it_makes_of_an_answer(self):
        said = self.list()
        self.assertEqual((said['state'], said['base'], said['checked'], said['counts']['new']), ('ok', self.url, DESK['checked'], 24))
        manga, held = said['need']
        self.assertEqual((manga['key'], manga['kind'], manga['title'], manga['volume'], manga['by']), ('kite-days-1', 'manga', 'Kite Days', 1, ['user', 'another']))
        self.assertEqual((held['title'], held['author'], held['from'], held['by']), ('The Paper City', 'Ada Moor', 'lists', []))
        copy = held['choices'][0]
        self.assertEqual({name: copy[name] for name in COPY if name != 'reasons'}, {name: COPY[name] for name in COPY if name != 'reasons'})
        self.assertEqual((copy['reasons'], copy['refused']), ([['noTranslator'], ['lostLinks', '3']], False))
        self.assertEqual((held['choices'][1]['md5'], held['choices'][1]['refused']), ('', True), "what isn't a mark names no copy")
        self.assertEqual([said['way'][0][name] for name in ('ahead', 'copy', 'copies')], [0, 1, 3])
        self.assertEqual([said['lost'][0][name] for name in ('copies', 'why', 'tried')], [2, ['language'], '2026-12-29T10:00:00Z'])
        self.assertEqual(said['arrived'], [{'key': '7', 'seriesId': 7, 'kind': 'book', 'title': 'Dracula', 'author': 'Bram Stoker', 'newest': None, 'added': '2026-12-29T21:04:11'}])
        self.assertEqual((said['followed'][0]['title'], said['lists'][0]['titles']), ('Low Water', 1210))
        self.assertEqual([(one['act'], one['id'], one['title'], one['by']) for one in said['waiting']], [('approve', 'kite-days-1', '', ''), ('follow', 'soon-1', 'Tide', 'user')])

    def test_the_same_answer_is_not_sent_again(self):
        first = self.list()
        self.assertEqual(self.list(), first)
        self.assertEqual([headers.get('If-None-Match') for _, _, headers, _ in self.server.asked], [None, '"one"'])
        self.server.etag, self.server.desk = '"two"', {**DESK, 'need': [], 'waiting': []}
        self.assertEqual(self.list()['need'], [])

    def test_a_list_that_is_none_is_empty(self):
        for value in ('none', 3, True, {'a': 1}, None):
            self.server.desk = {'need': [{'id': 'x', 'why': value, 'choices': [{'md5': 'a' * 32, 'reasons': value}]}]}
            said = self.list()
            self.assertEqual((said['state'], said['need'][0]['why'], said['need'][0]['choices'][0]['reasons']), ('ok', [], []), value)

    def test_only_the_catalogues_covers_are_fetched(self):
        good = 'https://covers.openlibrary.org/b/id/6-M.jpg', 'https://s4.anilist.co/file/cover/large/bx1-a.jpg'
        bad = ('https://', 'https://covers.openlibrary.org', 'https://covers.openlibrary.org/', 'https://covers.openlibrary.org/a?b=c', 'https://covers.openlibrary.org.example.com/a.jpg',
               'https://user@covers.openlibrary.org/a.jpg', 'https://192.168.1.1/a.jpg', 'http://covers.openlibrary.org/a.jpg', 'file:///etc/hostname', 'https://s4.anilist.co/' + 'a' * 201, 5)
        self.server.desk = {'need': [{'id': str(at), 'cover': url} for at, url in enumerate(bad)]}
        self.assertEqual([one['coverUrl'] for one in self.list()['need']], [''] * len(bad))
        sys.path.insert(0, str(SCRIPTS))
        import book_requests
        self.assertEqual([book_requests.picture(url) for url in good], list(good))

    def test_a_cover_is_followed_only_where_its_catalogue_keeps_it_and_has_a_size(self):
        sys.path.insert(0, str(SCRIPTS))
        import book_requests
        ask = urllib.request.Request('https://covers.openlibrary.org/b/id/6-M.jpg')
        follow = lambda url: book_requests.Covers().redirect_request(ask, None, 302, '', {}, url)
        for url in ('https://archive.org/download/a.jpg', 'https://ia600505.us.archive.org/view_archive.php?file=a.jpg'):
            self.assertEqual(follow(url).full_url, url)
        for url in ('http://archive.org/a.jpg', 'https://notarchive.org/a.jpg', 'https://archive.org.example.com/a.jpg', 'https://192.168.1.1/a.jpg', 'file:///etc/hostname'):
            self.assertIsNone(follow(url), url)
        for size, fetched in ((book_requests.MOST, True), (book_requests.MOST + 1, False)):
            with mock.patch.object(book_requests.covers, 'open', lambda *args, **options: io.BytesIO(b'x' * size)):
                self.assertEqual(book_requests.fetch_cover('https://covers.openlibrary.org/b/id/6-M.jpg', {}) is not None, fetched)

    def test_what_a_catalogue_says_is_checked(self):
        volumes = (True, '12', 0, 1000, 2.5, 12)
        self.server.manga = [{'id': at, 'title': {'romaji': f'Tide {at}'}, 'status': 'FINISHED', 'volumes': many, 'coverImage': {'large': 'file:///etc/hostname'}} for at, many in enumerate(volumes)]
        self.server.books = [{'key': f'/works/{at}', 'title': f'Kite {at}', 'author_name': ['Ada Moor'], 'cover_i': cover} for at, cover in enumerate(('5/../../x', True, -1, 5))]
        items = self.run_script('find', 'tide')['items']
        self.assertEqual([one['last'] for one in items[:6]], [None] * 5 + [12])
        self.assertEqual([one['cover'] for one in items], [''] * 9 + ['https://covers.openlibrary.org/b/id/5-M.jpg'])

    def test_what_waits_on_a_row(self):
        self.server.desk = {'need': [{'id': one, 'answered': one} for one in ('approve', 'drop', 'retry', 'newer')] + [{'id': 'none'}]}
        self.assertEqual([one['answered'] for one in self.list()['need']], ['approve', 'drop', 'retry', '', ''])

    def test_a_poor_answer_still_has_every_field(self):
        self.server.desk = {'need': [None, {'id': ''}, {'id': 'x', 'choices': 'none', 'by': None, 'volume': '3'}], 'way': None, 'counts': [], 'arrived': [{}], 'waiting': [1]}
        said = self.list()
        self.assertEqual([(one['key'], one['choices'], one['by'], one['volume'], one['title']) for one in said['need']], [('x', [], [], None, '')])
        self.assertEqual([said[name] for name in ('way', 'lost', 'arrived', 'followed', 'lists', 'waiting', 'counts', 'checked')], [[], [], [], [], [], [], {}, ''])

    def test_what_is_not_its_answer(self):
        for body in (b'<html>Sign in</html>', b'[]', b'{"error": "sign in"}'):
            self.server.desk = body
            self.assertEqual(self.list()['state'], 'unreachable', body)

    def test_refused_and_down(self):
        for status, state in ((403, 'rejected'), (302, 'rejected'), (503, 'busy'), (500, 'unreachable')):
            self.server.refuses = status
            self.assertEqual(self.list()['state'], state, status)
        self.assertNotIn('/elsewhere', [path for _, path, _, _ in self.server.asked], 'a redirect is not followed')
        self.assertEqual(self.run_script('list', 'http://127.0.0.1:1')['state'], 'unreachable')

    # ---- act ----
    def test_an_act_is_sent_once_as_it_is_for_the_owner_from_its_own_origin(self):
        self.assertEqual(self.act(act='approve', id='paper-city', copy='a' * 32, file='b' * 32), {'error': '', 'state': 'ok'})
        [(method, path, headers, body)] = self.server.asked
        self.assertEqual((method, path, headers['Content-Type'], headers['Origin']), ('POST', '/api/act', 'application/json', self.url))
        self.assertEqual(body, {'act': 'approve', 'id': 'paper-city', 'copy': 'a' * 32, 'file': 'b' * 32, 'for': ''})
        self.assertNotIn('Python', headers['User-Agent'])

    def test_what_each_refusal_is(self):
        for status, state in ((200, 'unreachable'), (302, 'rejected'), (400, 'invalid'), (403, 'rejected'), (409, 'mismatch'), (429, 'busy'), (500, 'unreachable'), (503, 'busy')):
            self.server.refuses = status
            self.assertEqual(self.act(act='drop', id='x')['state'], state, status)
        self.assertEqual(len(self.server.asked), 8, 'none sent again, nor followed')
        self.assertEqual(self.run_script('act', 'http://127.0.0.1:1', '{"act": "drop"}')['state'], 'unreachable')

    # ---- find ----
    def test_what_the_catalogues_find(self):
        self.server.manga = [{'id': 1, 'title': {'english': 'Kite Days', 'romaji': 'Tako no Hi'}, 'synonyms': ['凧の日', 'Kites'], 'volumes': 12, 'status': 'FINISHED',
                              'coverImage': {'large': 'https://s4.anilist.co/file/1.jpg'}, 'staff': {'nodes': [{'name': {'full': 'Mika Hollow'}}]}},
                             {'id': 2, 'title': {'english': None, 'romaji': 'Kaze'}, 'synonyms': [], 'volumes': None, 'status': 'RELEASING', 'coverImage': None, 'staff': {'nodes': []}}]
        self.server.books = [{'key': '/works/1', 'title': 'The Kite [Paperback]', 'author_name': ['Ada Moor'], 'cover_i': 5, 'editions': {'docs': [{'title': 'La cometa', 'language': ['spa'], 'cover_i': 6}]}},
                             {'key': '/works/2', 'title': 'Kites', 'author_name': ['Tom Vale']},
                             {'key': '/works/3', 'title': 'Kite Days, Vol. 1', 'author_name': ['Mika Hollow'], 'editions': {'docs': [{'title': 'Kite Days 1', 'language': ['spa']}]}},
                             {'key': '/works/4', 'title': 'No author'}]
        said = self.run_script('find', 'tako no hi')
        self.assertEqual([(one['key'], one['name'], one['last']) for one in said['items']], [('m1', 'Tako no Hi', 12), ('m2', 'Kaze', None), ('/works/1', 'La cometa', None)],
                         "by the name it was looked for; with a Spanish edition, the books that have one; and not a manga's volumes")
        self.assertEqual((said['items'][0]['names'], said['items'][2]['names']), (['Kite Days', 'Tako no Hi', 'Kites'], ['La cometa', 'The Kite']))
        self.assertEqual(said['items'][2]['cover'], 'https://covers.openlibrary.org/b/id/6-M.jpg')
        self.server.books = self.server.books[1:2]
        self.assertEqual([one['foreign'] for one in self.run_script('find', 'kites')['items']], [False, False, True])
        manga = next(ask for ask in self.server.asked if ask[1] == '/manga')
        self.assertEqual((manga[3]['variables'], set(manga[3])), ({'q': 'tako no hi'}, {'query', 'variables'}), 'the words and nothing else')

    def test_one_catalogue_down_leaves_the_other(self):
        self.server.books = None
        self.server.manga = [{'id': 1, 'title': {'romaji': 'Tide'}, 'status': 'RELEASING'}]
        said = self.run_script('find', 'tide')
        self.assertEqual([one['name'] for one in said['items']], ['Tide'])
        self.assertEqual({name: one['state'] for name, one in said['sources'].items()}, {'books': 'unreachable', 'manga': 'ok'})


if __name__ == '__main__':
    unittest.main()
