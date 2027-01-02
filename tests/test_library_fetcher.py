#!/usr/bin/env python3
"""The media fetcher, scripts/homeserver/library.py, against a fake Kavita, Jellyfin, Sonarr,
Radarr, Seerr and keyring: what it prints, where it caches covers, that it never writes to Jellyfin,
that read and shelves answer before their covers are fetched and send those after, and that no key leaves it. Nothing reaches the real servers, keyring or desktop.

Run with: python3 tests/run.py library_fetcher
"""
import gzip
import hashlib
import importlib.util
import json
import os
import subprocess
import sys
import tempfile
import threading
import time
import unittest
import urllib.parse
from datetime import datetime, timedelta, timezone
from pathlib import Path
from unittest import mock

from bar_fakes import JsonServer, install_secret_tool
from shell_harness import SOURCE

SCRIPT = SOURCE / 'scripts/homeserver/library.py'
KEY = 'kavita-test-key'
TOKEN = 'kavita-session-token'
JELLYFIN_KEY = 'jellyfin-test-key'
ARR_KEY = 'arr-test-key'
SEERR_KEY = 'seerr-test-key'
NAVIDROME_PASSWORD = 'navidrome-test-login'
KEYS = (KEY, JELLYFIN_KEY, ARR_KEY, SEERR_KEY, NAVIDROME_PASSWORD)
TICKS = 10_000_000


def series(id, name, library, cover, read=0, pages=100, format=1, created=None):
    return {'id': id, 'name': name, 'libraryId': library, 'coverImage': cover, 'pagesRead': read, 'pages': pages, 'format': format,
            **({'created': created} if created else {})}


SERIES = [series(82, 'Bleach (Full Color)', 1, 'v340_c1644.png', 90, 100, created='2026-12-01T10:00:00'),
          series(77, '1984', 2, 'v181_c1485.png', 4, 100, 3, created='2026-12-10T10:00:00'), series(84, '20th Century Boys', 1, '')]


def tagless(id, name, has_cover=True):
    """A series as Kavita 0.9.2 sends it: no cover file name, only whether it has a cover."""
    return {'id': id, 'name': name, 'libraryId': 1, 'hasCoverImage': has_cover, 'coverImageLocked': False,
            'lastChapterAddedUtc': '2026-12-08T16:21:01.4893241', 'pagesRead': 0, 'pages': 100, 'format': 1}


COLLECTIONS = [{'id': 3, 'title': 'Shōnen', 'coverImage': 'c3.png'}, {'id': 1, 'title': 'Cosmere', 'coverImage': ''}]
TAGLESS_COLLECTIONS = [{'id': 3, 'title': 'Shōnen', 'hasCoverImage': True}, {'id': 1, 'title': 'Cosmere', 'hasCoverImage': False}]


def chapter(id, number, pages, read, title='', special=False):
    return {'id': id, 'minNumber': number, 'pages': pages, 'pagesRead': read, 'titleName': title, 'isSpecial': special}


# A series' volumes as /api/Series/volumes answers them, out of order: Bleach's two volumes, its specials and its chapter in
# no volume; 1984's one book, a chapter of no number in no volume
VOLUMES = {'82': [{'id': 12, 'minNumber': 2, 'pages': 40, 'pagesRead': 25,
                   'chapters': [chapter(1644, 4, 20, 5), chapter(103, 3, 20, 20)]},
                  {'id': 99, 'minNumber': 100000, 'pages': 10, 'pagesRead': 0, 'chapters': [chapter(199, 1, 10, 0, special=True)]},
                  {'id': -1, 'minNumber': -100000, 'pages': 20, 'pagesRead': 0,
                   'chapters': [chapter(105, 5, 20, 0, 'Bleach (Full Color) Ch. 5 Fin')]},
                  {'id': 11, 'minNumber': 1, 'pages': 40, 'pagesRead': 40, 'chapters': [chapter(101, 1, 20, 20), chapter(102, 2, 20, 20)]}],
           '77': [{'id': 7, 'minNumber': -100000, 'pages': 100, 'pagesRead': 4, 'chapters': [chapter(1485, -100000, 100, 4, '1984')]}],
           # A prequel's volume 0 beside volume 1, and two books of no number in no volume, one named as the series
           '84': [{'id': 40, 'minNumber': 0, 'pages': 10, 'pagesRead': 0, 'chapters': [chapter(400, 0, 10, 0)]},
                  {'id': 41, 'minNumber': 1, 'pages': 10, 'pagesRead': 0, 'chapters': [chapter(410, 1, 10, 0)]},
                  {'id': 42, 'minNumber': -100000, 'pages': 20, 'pagesRead': 0,
                   'chapters': [chapter(420, -100000, 10, 0, '20th Century Boys'), chapter(421, -100000, 10, 0, 'Side Story')]}]}
METADATA = {'82': {'summary': '<p>Ichigo &amp; the Soul Reapers.</p>\n<p>Hollows.</p>', 'releaseYear': 2001,
                   'writers': [{'name': 'Tite Kubo'}], 'genres': [{'title': 'Action'}, {'title': 'Shounen'}]},
            '77': {'summary': '', 'releaseYear': 0, 'writers': [{'name': 'George Orwell'}], 'genres': []},
            '84': {}}


WRITERS = {5: 'Tite Kubó', 6: 'K. N. Lee-Moor', 7: 'Nobody Else'}


class Kavita:
    def __init__(self, refuse=False, series=SERIES, collections=COLLECTIONS):
        self.refuse = refuse
        self.writes = []
        self.series = list(series)
        self.collections = collections
        self.modified = 'Sun, 20 Dec 2026 00:16:35 GMT'  # The collection covers' Last-Modified; None fails them
        self.sent = []  # The collection covers sent whole, not answered with a 304
        self.covers = threading.Event()  # Cleared, every cover waits until it's set
        self.covers.set()
        self.people_asked, self.peopleless = 0, False  # Times its writers were asked for, and whether that fails
        self.genreless = False  # Whether its genres fail
        self.authored = []  # The series whose metadata was asked for
        self.authorless, self.asking, self.most_asking = set(), 0, 0  # Those it fails for; how many it is asked for at once, and the most
        self.goes_after = None  # How many series' metadata it answers for before it fails at everything
        self.asked_at = None  # When the first cover was asked for (time.monotonic)

    def __call__(self, method, path, headers, body):
        url = urllib.parse.urlsplit(path)
        query = dict(urllib.parse.parse_qsl(url.query))
        if url.path == '/api/Plugin/authenticate':
            return (200, {'token': TOKEN}) if query.get('apiKey') == KEY and not self.refuse else (401, {})
        if headers.get('Authorization') != f'Bearer {TOKEN}':
            return 401, {}
        if self.goes_after is not None and len(self.authored) >= self.goes_after:
            self.authored.append(query.get('seriesId'))
            return 502, {}
        answers = {
            '/api/Library/libraries': [{'id': 2, 'name': 'Libros'}, {'id': 1, 'name': 'Manga'}],
            '/api/Series/on-deck': self.series[:2],
            '/api/Series/all-v2': self.series,
            '/api/Metadata/genres': [{'id': 9, 'title': 'Sci-Fi'}, {'id': 4, 'title': 'Action'}],
            '/api/Image/series-cover': f'cover of {query.get("seriesId")}',
        }
        if '/api/Image/' in url.path:
            self.asked_at = self.asked_at or time.monotonic()
            self.covers.wait(20)
        if url.path == '/api/Search/search':
            self.searched = query
            return 200, {'series': [{'seriesId': 82, 'name': 'Bleach (Full Color)', 'libraryId': 1, 'libraryName': 'Manga', 'format': 1},
                                    {'seriesId': 77, 'name': '1984', 'libraryId': 2, 'libraryName': 'Libros', 'format': 3}]}
        if url.path == '/api/Metadata/people-by-role':
            self.people_asked += 1
            return (200, [{'id': id, 'name': name} for id, name in WRITERS.items()]) if query['role'] == '3' and not self.peopleless else (500, {})
        if url.path == '/api/Series/all-v2' and (statements := json.loads(body or b'{}').get('statements')):
            by = {'5': [SERIES[0]], '6': [SERIES[2]]}
            if statements == [{'comparison': 0, 'field': 18, 'value': '9'}]:
                return 200, [SERIES[1], SERIES[2]]
            return 200, [{**item, 'libraryName': 'Manga'} for statement in statements if (statement['comparison'], statement['field']) == (0, 17) for item in by.get(statement['value'], [])]
        if url.path == '/api/Collection':
            return 200, self.collections
        if url.path == '/api/Series/series-by-collection':
            return 200, {'1': [SERIES[1]], '3': [SERIES[0], SERIES[2]]}[query['collectionId']]
        if url.path == '/api/Image/collection-cover':
            if not self.modified:
                return 500, {}
            if headers.get('If-Modified-Since') == self.modified:
                return 304, b'', 'image/png'
            self.sent.append(query['collectionTagId'])
            return 200, f'cover of collection {query["collectionTagId"]} at {self.modified}', 'application/json', {'Last-Modified': self.modified}
        if url.path == '/api/want-to-read/v2':
            return 200, [SERIES[2]]
        if method == 'POST' and url.path in ('/api/Reader/mark-read', '/api/Reader/mark-unread', '/api/want-to-read/add-series',
                                             '/api/want-to-read/remove-series', '/api/Series/remove-from-on-deck',
                                             '/api/Collection/update-for-series'):
            self.writes.append((url.path, query, json.loads(body or b'null')))
            return 200, None
        if url.path.startswith('/api/Series/') and url.path.rsplit('/', 1)[1].isdigit():
            return 200, next(item for item in self.series if str(item['id']) == url.path.rsplit('/', 1)[1])
        if url.path == '/api/Series/volumes':
            return 200, VOLUMES[query['seriesId']]
        if url.path == '/api/Metadata/genres' and self.genreless:
            return 500, {}
        if url.path == '/api/Series/metadata':
            self.authored.append(query['seriesId'])
            self.asking += 1
            self.most_asking = max(self.most_asking, self.asking)
            time.sleep(0.02)
            self.asking -= 1
            return (500, {}) if query['seriesId'] in self.authorless else (200, METADATA.get(query['seriesId'], {}))
        if url.path == '/api/Reader/continue-point':
            return 200, {'id': 1644 if query['seriesId'] == '82' else 1485, 'titleName': 'Bleach (Full Color) Vol. 01'}
        return (200, answers[url.path]) if url.path in answers else (404, {})


def jellyfin_item(id, name, kind, position=0, runtime=3000, played=False, **extra):
    # As Jellyfin answers: once played to the end, the position and its percentage go back to 0.
    return dict({'Id': id, 'ServerId': 'server-1', 'Name': name, 'Type': kind, 'RunTimeTicks': runtime * TICKS, 'ImageTags': {'Primary': f'tag-{id}'},
                 'UserData': {'PlaybackPositionTicks': position * TICKS, 'PlayedPercentage': 100 * position / runtime, 'Played': played}}, **extra)


EPISODE = jellyfin_item('ep7', 'Episodio 7', 'Episode', 1000, SeriesName='MINDHUNTER', SeriesId='mh', SeriesPrimaryImageTag='mh-tag',
                        ParentIndexNumber=2, IndexNumber=7, SeasonId='mh-s2')
MINDHUNTER = jellyfin_item('mh', 'MINDHUNTER', 'Series', ProductionYear=2017, Genres=['Crime', 'Drama'],
                           Overview='FBI agents interview imprisoned serial killers.')
# A series' seasons and their episodes, as /Shows/{id}/Seasons and /Shows/{id}/Episodes answer them
SEASONS = {'mh-s0': [jellyfin_item('sp1', 'Especial', 'Episode', 0, 1800, IndexNumber=1, ParentIndexNumber=0)],
           'mh-s1': [jellyfin_item('ep1', 'Episodio 1', 'Episode', 0, 3600, played=True, IndexNumber=1, ParentIndexNumber=1)],
           'mh-s2': [jellyfin_item('ep6', 'Episodio 6', 'Episode', 0, 3000, played=True, IndexNumber=6, ParentIndexNumber=2), EPISODE]}
FILM = jellyfin_item('film', 'Night Train', 'Movie', 2900, ProductionYear=1977, DateCreated='2026-12-07T10:00:00Z')
SERIES_ITEM = jellyfin_item('crown', 'The Crown', 'Series', played=True, ProductionYear=2016, ProviderIds={'Tmdb': '65494'}, DateLastMediaAdded='2026-12-08T10:00:00Z')


class Jellyfin:
    def __init__(self, writable=False, series=(SERIES_ITEM,), films=(FILM,), resume=(EPISODE, FILM)):
        self.resume = list(resume)
        self.writes = []
        self.writable = writable
        self.added = {'Series': list(series), 'Movie': list(films)}  # Newest first, as Jellyfin sorts them
        self.paged = []
        self.named = [jellyfin_item('sev', 'Severance', 'Series', ProviderIds={'Tvdb': '371980'})]

    def videos(self, kinds):
        return [item for kind in kinds for item in self.added[kind]]

    def __call__(self, method, path, headers, body):
        if f'Token="{JELLYFIN_KEY}"' not in (headers.get('Authorization') or ''):
            return 401, {}
        url = urllib.parse.urlsplit(path)
        query = dict(urllib.parse.parse_qsl(url.query))
        if method in ('POST', 'DELETE'):
            self.writes.append((method, url.path, query.get('userId'), json.loads(body or b'null')))
            return (200, None) if self.writable else (405, {})
        items = {'ep7': EPISODE, 'film': FILM, 'crown': SERIES_ITEM, 'mh': MINDHUNTER}
        self.asked = getattr(self, 'asked', []) + [path]
        if url.path.startswith('/Shows/') and query.get('userId') != 'user':
            return 400, {}
        if url.path == '/Shows/mh/Seasons':
            return 200, {'Items': [{'Id': 'mh-s0', 'Name': 'Specials', 'IndexNumber': 0}, {'Id': 'mh-s1', 'Name': 'Season 1', 'IndexNumber': 1},
                                   {'Id': 'mh-s2', 'Name': 'Season 2', 'IndexNumber': 2}]}
        if url.path == '/Shows/mh/Episodes':
            return 200, {'Items': SEASONS[query['seasonId']]}
        if url.path == '/Users':
            return 200, [{'Id': 'guest', 'Policy': {'IsAdministrator': False}}, {'Id': 'user', 'Policy': {'IsAdministrator': True}}]
        if query.get('userId') not in (None, 'user'):
            return 400, {}
        if url.path == '/UserItems/Resume':
            return 200, {'Items': self.resume}
        if url.path == '/Shows/NextUp':
            return 200, {'Items': [EPISODE] if query.get('seriesId') in (None, 'crown') else []}
        if url.path == '/Items' and 'searchTerm' in query:
            self.searched = query
            found, start = [FILM, SERIES_ITEM], int(query.get('StartIndex', 0))
            return 200, {'Items': found[start:start + int(query.get('Limit', len(found)))], 'TotalRecordCount': len(found)}
        kinds = query.get('IncludeItemTypes', '').split(',')
        if url.path == '/Genres':
            return 200, {'Items': [{'Name': name} for name in sorted({name for item in self.videos(kinds) for name in item.get('Genres', [])})]}
        if url.path == '/Items' and 'StartIndex' not in query:
            return 200, {'Items': self.videos(kinds) + self.named}
        if url.path == '/Items':
            start, limit = int(query['StartIndex']), int(query['Limit'])
            self.paged.append((query['IncludeItemTypes'], query['SortBy'], query['SortOrder'], start, limit))
            found = [item for item in self.videos(kinds) if query.get('Genres') in (None, *item.get('Genres', []))]
            if query['SortBy'].split(',')[0] not in ('DateCreated', 'DateLastContentAdded'):  # Those two are as they're given
                values = {'SortName': lambda item: item['Name'], 'ProductionYear': lambda item: item.get('ProductionYear', 0),
                          'IsPlayed': lambda item: item['UserData']['Played']}
                for field, way in reversed(list(zip(query['SortBy'].split(','), query['SortOrder'].split(','), strict=True))):
                    found.sort(key=values[field], reverse=way == 'Descending')
            return 200, {'Items': found[start:start + limit], 'TotalRecordCount': len(found)}
        if url.path.startswith('/Items/') and url.path.endswith('/Images/Primary'):
            return 200, f'poster of {url.path.split("/")[2]}'
        if url.path.startswith('/Items/'):
            return 200, items[url.path.split('/')[2]]
        return 404, {}


def arr(kind):
    monday = datetime.now(timezone.utc).date() - timedelta(days=datetime.now(timezone.utc).weekday())

    def answer(method, path, headers, body):
        if headers.get('X-Api-Key') != ARR_KEY:
            return 401, {}
        query = dict(urllib.parse.parse_qsl(urllib.parse.urlsplit(path).query))
        assert query['start'] == f'{monday}' and query['end'] == f'{monday + timedelta(days=7)}', query
        if kind == 'sonarr':
            return 200, [{'seasonNumber': 1, 'episodeNumber': 2, 'title': 'Pilot', 'airDateUtc': f'{monday + timedelta(days=3)}T20:00:00Z',
                          'series': {'title': 'Severance', 'tvdbId': 371980}}]
        return 200, [{'title': 'La bola negra', 'tmdbId': 371980, 'inCinemas': '2025-01-01', 'digitalRelease': f'{monday + timedelta(days=1)}T00:00:00Z'},
                     {'title': 'Out of the week', 'digitalRelease': f'{monday + timedelta(days=9)}T00:00:00Z'}]
    return answer


def seerr(method, path, headers, body):
    if headers.get('X-Api-Key') != SEERR_KEY:
        return 401, {}
    url = urllib.parse.urlsplit(path).path
    if url == '/api/v1/request':
        return 200, {'results': [{'status': 2, 'type': 'movie', 'media': {'tmdbId': 1, 'mediaType': 'movie', 'status': 5}},
                                 {'status': 1, 'type': 'tv', 'media': {'tmdbId': 2, 'mediaType': 'tv', 'status': 4}}]}  # Another season of it is in
    return 200, {'/api/v1/movie/1': {'title': 'Night Train', 'releaseDate': '1977-05-01'},
                 '/api/v1/tv/2': {'name': 'One Piece', 'firstAirDate': '1999-10-20'}}[url]


class LibraryFetcherTest(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory(prefix='library-fetcher-')
        self.addCleanup(self.temp.cleanup)
        self.home = Path(self.temp.name)
        self.secrets = self.home / 'secrets'
        install_secret_tool(self.home / 'bin', self.secrets)
        for account, key in (('kavita', KEY), ('jellyfin', JELLYFIN_KEY), ('sonarr', ARR_KEY), ('radarr', ARR_KEY), ('seerr', SEERR_KEY),
                             ('navidrome', f'user:{NAVIDROME_PASSWORD}')):
            (self.secrets / account).write_text(key)
        self.cache = self.home / 'cache/quickshell/media/library/kavita'

    def env(self):
        return dict(os.environ, PATH=f'{self.home / "bin"}:{os.environ["PATH"]}', XDG_CACHE_HOME=str(self.home / 'cache'))

    def run_script(self, *args, stdin=None):
        """The command's answer, its first line; the covers its later lines brought, by id, are left in self.landed."""
        result = subprocess.run(['python3', str(SCRIPT), *args], capture_output=True, text=True, env=self.env(), timeout=30, input=stdin)
        for key in KEYS:
            self.assertNotIn(key, result.stdout + result.stderr)
        answer, *later = [json.loads(line) for line in result.stdout.splitlines()]
        self.landed = {id: cover for line in later for id, cover in line.get('covers', {}).items()}
        self.later = later
        return answer

    def server(self, handler):
        server = JsonServer(handler)
        server.handler = handler
        self.addCleanup(server.close)
        return server

    def test_read(self):
        server = self.server(Kavita())
        answer = self.run_script('read', server.url + '/')
        self.assertEqual(answer['state'], 'ok', answer)
        self.assertEqual(answer['libraries'], [{'id': 1, 'name': 'Manga'}, {'id': 2, 'name': 'Libros'}])
        self.assertEqual(answer['genres'], [{'id': 4, 'title': 'Action'}, {'id': 9, 'title': 'Sci-Fi'}], 'by name')
        self.assertEqual(sorted(answer['series'], key=lambda item: item['sort'])[0]['title'], '20th Century Boys', '20 before 1984: a number by its size')
        self.assertEqual([item['title'] for item in answer['series']], ['1984', 'Bleach (Full Color)', '20th Century Boys'],
                         'the newest added first, one with no date last')
        bleach = answer['continue'][0]
        self.assertEqual(bleach['url'], f'{server.url}/library/1/series/82/manga/1644')
        self.assertEqual(bleach['progress'], 0.9)
        self.assertEqual(bleach['subtitle'], 'Vol. 01', 'the series name left out')
        self.assertEqual(answer['continue'][1]['url'], f'{server.url}/library/2/series/77/book/1485', 'an epub opens the book reader')
        self.assertEqual(answer['series'][0]['url'], f'{server.url}/library/2/series/77')
        self.assertEqual(answer['series'][0]['subtitle'], 'Libros')
        self.assertEqual({item['cover'] for item in answer['continue'] + answer['series']}, {''}, 'the list comes without waiting for a cover')
        self.assertEqual(sorted(self.landed), ['77', '82'], 'then the covers, and none for a series without one')
        self.assertEqual(Path(self.landed['82']), self.cache / 'series-82-v340_c1644.png')
        self.assertEqual(Path(self.landed['82']).read_text(), '"cover of 82"')

        # The key went only to the login; covers asked with the session token, and a second run asks for none.
        key_requests = [path for _, path, _, _ in server.requests if KEY in path]
        self.assertEqual(len(key_requests), 1)
        self.assertTrue(key_requests[0].startswith('/api/Plugin/authenticate'))
        covers = len([path for _, path, _, _ in server.requests if '/api/Image/' in path])
        self.assertEqual(covers, 2)
        first = self.landed
        again = self.run_script('read', server.url)
        self.assertEqual(len([path for _, path, _, _ in server.requests if '/api/Image/' in path]), covers)
        self.assertEqual(again['continue'][0]['cover'], first['82'], 'a cover in the cache comes with the list')
        self.assertEqual(again['series'][2]['cover'], '')
        self.assertEqual(self.landed, {}, 'and nothing follows')

    def test_the_list_comes_while_kavita_holds_every_cover_back(self):
        server = self.server(Kavita())
        server.handler.covers.clear()
        kept = self.cache.parent / 'read.json'
        process = subprocess.Popen(['python3', str(SCRIPT), 'read', server.url], stdout=subprocess.PIPE, text=True, env=self.env())
        self.addCleanup(process.wait)
        self.addCleanup(server.handler.covers.set)
        first = process.stdout.readline()
        # A read that waited for its covers would answer once each had timed out (4 s), that long after asking for the first
        waited = time.monotonic() - (server.handler.asked_at or time.monotonic())
        self.assertLess(waited, 2, 'the answer came without waiting for a cover')
        answer = json.loads(first)
        self.assertEqual([item['title'] for item in answer['series']], ['1984', 'Bleach (Full Color)', '20th Century Boys'])
        self.assertFalse(kept.exists(), 'and an answer without its covers is not the one kept')
        server.handler.covers.set()
        rest = process.stdout.read()
        for key in KEYS:
            self.assertNotIn(key, first + rest)
        landed = {id: cover for line in rest.splitlines() for id, cover in json.loads(line)['covers'].items()}
        process.wait(timeout=30)
        self.assertEqual(sorted(landed), ['77', '82'])
        self.assertEqual([item['cover'] for item in json.loads(kept.read_text())['continue']], [landed['82'], landed['77']],
                         'the answer kept for the next start has them')

    def test_read_covers_a_kavita_that_names_no_cover_file(self):
        # Kavita 0.9.2: hasCoverImage in place of coverImage.  An older one's series, beside them, keeps its name.
        akira = tagless(782, 'Akira')
        server = self.server(Kavita(series=[akira, tagless(783, 'Berserk', has_cover=False), SERIES[0]]))

        def covers():
            answer = self.run_script('read', server.url)
            self.assertEqual(answer['state'], 'ok', answer)
            return {item['title']: self.landed.get(str(item['seriesId']), item['cover']) for item in answer['series']}

        def asked():
            return len([path for _, path, _, _ in server.requests if '/api/Image/' in path])

        first = covers()
        self.assertEqual(Path(first['Akira']).read_text(), '"cover of 782"')
        self.assertEqual(first['Berserk'], '', 'a series without a cover has none')
        self.assertEqual(Path(first['Bleach (Full Color)']), self.cache / 'series-82-v340_c1644.png')
        self.assertEqual(asked(), 2)
        self.assertEqual(covers(), first, 'the same covers')
        self.assertEqual(asked(), 2, 'and none asked for again')

        # What may bring a new cover asks for it again: a chapter added, a cover set by hand (which locks it).
        akira['lastChapterAddedUtc'] = '2026-12-20T09:00:00.0000001'
        second = covers()
        self.assertNotEqual(second['Akira'], first['Akira'])
        self.assertEqual(asked(), 3)
        akira['coverImageLocked'] = True
        self.assertNotEqual(covers()['Akira'], second['Akira'])
        self.assertEqual(asked(), 4)

    def test_shelves_cover_a_kavita_that_names_no_cover_file(self):
        server = self.server(Kavita(collections=TAGLESS_COLLECTIONS))

        def covers():
            answer = self.run_script('shelves', server.url)
            self.assertEqual(answer['state'], 'ok', answer)
            return {item['title']: self.landed.get(str(item['id']), item['cover']) for item in answer['collections']}

        first = covers()
        self.assertIn('cover of collection 3', Path(first['Shōnen']).read_text())
        self.assertEqual(first['Cosmere'], '', 'a collection without a cover has none')
        self.assertEqual(covers(), first)
        self.assertEqual(server.handler.sent, ['3'], 'an unchanged cover is sent once')

        server.handler.modified = 'Mon, 21 Dec 2026 03:00:00 GMT'
        self.assertIn(server.handler.modified, Path(covers()['Shōnen']).read_text(), 'a changed one is fetched again')
        self.assertEqual(server.handler.sent, ['3', '3'])
        self.assertEqual(len(list(self.cache.glob('collection-3-*'))), 1, 'in place of the old one')

        latest = covers()
        server.handler.modified = None
        self.assertEqual(covers(), latest, 'the cover kept is shown while Kavita fails to send it')

    def test_the_last_good_answer_is_kept_for_the_next_start(self):
        server = self.server(Kavita())
        kept = self.cache.parent / 'read.json'
        self.run_script('read', server.url)
        answer = self.run_script('read', server.url)  # With its covers, now in the cache
        self.assertEqual(json.loads(kept.read_text()), answer | {'at': mock.ANY})
        server.close()
        self.assertEqual(self.run_script('read', server.url)['state'], 'unreachable')
        self.assertEqual(json.loads(kept.read_text()), answer | {'at': mock.ANY}, 'a failure leaves the last good answer')

    def test_covers_past_the_cap_go_least_recently_used_first(self):
        spec = importlib.util.spec_from_file_location('library_under_test', SCRIPT)
        library = importlib.util.module_from_spec(spec)
        sys.path[:0] = [str(SCRIPT.parent), str(SCRIPT.parent.parent / 'music')]
        self.addCleanup(lambda: sys.path.remove(str(SCRIPT.parent)) or sys.path.remove(str(SCRIPT.parent.parent / 'music')))
        spec.loader.exec_module(library)
        library.CACHE = self.home / 'cache/quickshell/media/library'
        library.COVER_CAP = 200 # Of the covers that may go: the two kept below don't count
        folder = library.CACHE / 'kavita'
        folder.mkdir(parents=True)
        (library.CACHE / 'watch.json').write_text('x' * 1000)
        # The Read tab still shows this one, from the last run of read; this run (another command) handed out "oldest".
        (library.CACHE / 'read.json').write_text(json.dumps({'series': [{'title': 'Shown', 'cover': str(folder / 'shown')}]}))
        for age, name in enumerate(['newest', 'newer', 'old', 'oldest', 'shown']):
            path = folder / name
            path.write_bytes(b'x' * 100)
            os.utime(path, (1_000_000 - age, 1_000_000 - age))
        library.used = {folder / 'oldest'}
        library.prune()
        self.assertEqual(sorted(path.name for path in folder.iterdir()), ['newer', 'newest', 'oldest', 'shown'],
                         "the least recently used go, never one this run handed out or one a kept answer names")
        self.assertTrue((library.CACHE / 'watch.json').exists(), 'the kept answers are not covers')

    def test_covers_in_use_past_the_cap_leave_the_rest_alone(self):
        # The shown covers alone pass the cap (the Read tab's many): a preview an earlier run handed the Photos viewer
        # must outlive the next run, which hands out another
        spec = importlib.util.spec_from_file_location('library_under_test', SCRIPT)
        library = importlib.util.module_from_spec(spec)
        sys.path[:0] = [str(SCRIPT.parent), str(SCRIPT.parent.parent / 'music')]
        self.addCleanup(lambda: sys.path.remove(str(SCRIPT.parent)) or sys.path.remove(str(SCRIPT.parent.parent / 'music')))
        spec.loader.exec_module(library)
        library.CACHE = self.home / 'cache/quickshell/media/library'
        library.COVER_CAP = 300
        kavita, immich = library.CACHE / 'kavita', library.CACHE / 'immich'
        kavita.mkdir(parents=True)
        immich.mkdir(parents=True)
        shelf = [str(kavita / f'series-{i}') for i in range(5)]
        for cover in shelf:
            Path(cover).write_bytes(b'x' * 100)
        (library.CACHE / 'read.json').write_text(json.dumps({'series': [{'title': str(i), 'cover': cover} for i, cover in enumerate(shelf)]}))
        (immich / 'first-preview').write_bytes(b'x' * 100) # Handed out by the last photo-preview run
        (immich / 'second-preview').write_bytes(b'x' * 100)
        library.used = {immich / 'second-preview'} # This run's
        library.prune()
        self.assertTrue((immich / 'first-preview').exists())
        self.assertEqual(len(list(kavita.iterdir())), 5)

    def test_states(self):
        server = self.server(Kavita(refuse=True))
        answer = self.run_script('read', server.url)
        self.assertEqual(answer['state'], 'rejected')
        self.assertNotIn(KEY, answer['error'])
        (self.secrets / 'kavita').unlink()
        self.assertEqual(self.run_script('read', server.url)['state'], 'not_configured')
        (self.secrets / 'kavita').write_text(KEY)
        server.close()
        self.assertEqual(self.run_script('read', server.url)['state'], 'unreachable')

    def test_search(self):
        kavita, fake = Kavita(), Jellyfin()
        kavita_server, jellyfin = self.server(kavita), self.server(fake)
        answer = self.run_script('search', kavita_server.url, jellyfin.url, 'night & day')
        self.assertEqual((answer['state'], answer['words']), ('ok', 'night & day'), answer)
        self.assertEqual([(item['title'], item['subtitle'], item['kind']) for item in answer['items']],
                         [('Bleach (Full Color)', 'Manga', 'manga'), ('1984', 'Libros', 'book'),
                          ('Night Train', '1977', 'film'), ('The Crown', '2016', 'series')], "Kavita's first")
        self.assertEqual(answer['items'][0]['url'], f'{kavita_server.url}/library/1/series/82')
        self.assertEqual(answer['items'][2]['url'], f'{jellyfin.url}/web/#/details?id=film&serverId=server-1')
        self.assertEqual(kavita.searched['queryString'], 'night & day', 'the words reach it whole')
        self.assertEqual(fake.searched['IncludeItemTypes'], 'Movie,Series')
        self.assertTrue(all(not item.get('cover') for item in answer['items']), 'no covers in the launcher')
        self.assertEqual([item.get('tmdbId') for item in answer['items']], [None, None, '', '65494'], "by which Seerr's match of it is told")
        self.assertEqual(answer['videoTotal'], 2, "how many Jellyfin has, for Watch's search to page through")
        self.assertEqual([item.get('played') for item in answer['items']], [None, None, False, True],
                         'a film or series watched to the end says so, for its menu to offer Mark as unwatched')

        # One source down leaves the other; both down is the failure.
        (self.secrets / 'kavita').unlink()
        answer = self.run_script('search', kavita_server.url, jellyfin.url, 'night')
        self.assertEqual((answer['state'], len(answer['items'])), ('ok', 2))
        self.assertIn('kavita', answer['error'])
        answer = self.run_script('search', kavita_server.url, '', 'night')
        self.assertEqual((answer['state'], answer['words'], answer['items']), ('not_configured', 'night', []), 'the words even when it fails')
        self.assertEqual(self.run_script('search', '', '', 'night')['state'], 'not_configured')

    def test_search_with_authors(self):
        kavita = Kavita()
        server = self.server(kavita)

        def found(words, *authors):
            answer = self.run_script('search', server.url, '', words, *authors)
            self.assertEqual(answer['state'], 'ok', answer)
            return [(item['title'], item['subtitle'], item.get('byAuthor', False), item.get('authors')) for item in answer['items']]

        titled = [('Bleach (Full Color)', 'Manga', False, []), ('1984', 'Libros', False, ['George Orwell'])]
        by_moor = ('20th Century Boys', 'K. N. Lee-Moor · Manga', True, ['K. N. Lee-Moor'])
        self.assertEqual(found('moor', 'full'), titled + [by_moor], 'after those whose names have the words')
        for words in ('k n lee', 'lee moor', 'MOOR'):
            self.assertEqual(found(words, 'full')[2:], [by_moor], f'{words}: as somebody types it')
        self.assertEqual(found('kubo', 'full'), titled, 'found without its accent, and not said twice: its series is there by name')
        self.assertEqual(found('moon', 'full'), titled)
        asked = kavita.people_asked
        self.assertEqual(found('mo', 'full'), titled)
        self.assertEqual(found('moor'), [(title, subtitle, False, None) for title, subtitle, _, _ in titled], "the launcher's search is as it was")
        self.assertEqual(kavita.people_asked, asked, 'two letters, or a search that wants no authors, ask for none')
        kavita.peopleless = True
        self.assertEqual(found('moor', 'full'), titled, 'without its writers the names still answer')

    def test_videos(self):
        fake = Jellyfin()
        jellyfin = self.server(fake)
        answer = self.run_script('videos', jellyfin.url, 'night', '1')
        self.assertEqual((answer['state'], answer['words'], answer['total']), ('ok', 'night', 2), answer)
        self.assertEqual([(item['title'], item['kind'], item['itemId']) for item in answer['items']], [('The Crown', 'series', 'crown')],
                         'the page after the first item')
        self.assertEqual((fake.searched['StartIndex'], fake.searched['Limit'], fake.searched['IncludeItemTypes']), ('1', '24', 'Movie,Series'))
        self.assertEqual(answer['items'][0]['url'], f'{jellyfin.url}/web/#/details?id=crown&serverId=server-1', 'as search lists it')
        cover = f'{jellyfin.url}/Items/crown/Images/Primary?fillHeight=450&quality=90&tag=tag-crown'
        self.assertEqual(answer['items'][0]['cover'], cover, 'its poster for the row to fetch, with no key in the address')
        full = self.run_script('search', '', jellyfin.url, 'night', 'full')['items']
        self.assertEqual(full[1]['cover'], cover)

    def test_a_kavita_that_cant_say_its_genres_still_lists_its_series(self):
        kavita = Kavita()
        kavita.genreless = True
        answer = self.run_script('read', self.server(kavita).url)
        self.assertEqual((answer['state'], len(answer['series']), 'genres' in answer), ('ok', 3, False))

    def test_the_series_of_a_genre(self):
        server = self.server(Kavita())
        answer = self.run_script('genre-series', server.url, '9')
        self.assertEqual((answer['state'], answer['seriesIds']), ('ok', [77, 84]), answer)
        server.close()
        self.assertEqual(self.run_script('genre-series', server.url, '9')['state'], 'unreachable', 'not told as a genre with none')

    def test_authors_are_asked_once_for_each_series(self):
        kavita = Kavita(series=[dict(item, lastChapterAddedUtc='2026-12-08T16:21:01') for item in SERIES])
        server = self.server(kavita)

        def known():
            lines = [self.run_script('authors', server.url), *self.later]
            self.assertEqual(lines[-1]['state'], 'ok', lines)
            return {id: one['names'] for line in lines for id, one in {**line.get('kept', {}), **line.get('authors', {})}.items()}, lines

        named, _ = known()
        self.assertEqual((named['77'], named['82']), ('George Orwell', 'Tite Kubo'))
        self.assertEqual(sorted(kavita.authored), ['77', '82', '84'])
        kavita.authored.clear()
        again, lines = known()
        self.assertEqual(again, named)
        self.assertEqual(lines[0]['kept']['77'], {'names': 'George Orwell', 'sort': 'george orwell'}, 'what was kept comes first, and says so')
        self.assertEqual(kavita.authored, [], 'and none is asked for again')
        kavita.series[0] = dict(kavita.series[0], lastChapterAddedUtc='2026-12-20T16:21:01')
        known()
        self.assertEqual(kavita.authored, ['82'], 'but the one that changed')

    def authors(self, server):
        return [self.run_script('authors', server.url), *self.later]

    def test_a_reading_of_the_authors_that_misses_some_says_so_and_is_carried_on(self):
        kavita = Kavita(series=[dict(SERIES[0], id=id) for id in range(100, 200)])
        kavita.authorless = {'150'}
        server = self.server(kavita)
        lines = self.authors(server)
        self.assertEqual((lines[-1]['state'], lines[-1]['error']), ('incomplete', "some series' authors didn't come"))
        self.assertEqual(len({id for line in lines for id in line.get('authors', {})}), 99, 'the rest came')
        self.assertNotIn('kept', lines[0], 'nothing was')
        self.assertLessEqual(kavita.most_asking, 2)
        self.assertEqual([line.get('state') for line in self.authors(server)], [None, None, 'incomplete'], 'though it is the only one asked about')
        kavita.authorless, kavita.authored = set(), []
        lines = self.authors(server)
        self.assertEqual((len(lines[0]['kept']), lines[-1]['state'], kavita.authored), (99, 'ok', ['150']), 'only what was missing')

    def test_kavita_going_down_halfway_ends_the_reading_of_the_authors(self):
        kavita = Kavita(series=[dict(SERIES[0], id=id) for id in range(100, 200)])
        kavita.goes_after = 50  # In the middle of a batch
        server = self.server(kavita)
        lines = self.authors(server)
        self.assertEqual((lines[-1]['state'], len({id for line in lines for id in line.get('authors', {})})), ('unreachable', 50))
        self.assertLessEqual(len(kavita.authored), 65, 'the rest are not asked for, only whether Kavita is there')

    def test_what_was_kept_of_the_authors(self):
        kavita = Kavita()
        server = self.server(kavita)
        self.authors(server)
        path = self.cache.parent / 'authors.json'
        whole = json.loads(path.read_text())
        for days, asked in ((2, 0), (31, 3)):  # A series with no writer is asked about no sooner than the others
            kavita.authored.clear()
            path.write_text(json.dumps({**whole, 'series': {id: {**one, 'names': [], 'at': time.time() - days * 86400} for id, one in whole['series'].items()}}))
            self.authors(server)
            self.assertEqual(len(kavita.authored), asked, f'{days} days')
        for broken in ('{"base"', '[]', '{}', 'null', json.dumps({**whole, 'series': None}), json.dumps({**whole, 'series': {'77': {'names': 'x'}}}),
                       json.dumps({**whole, 'series': {'77': None}})):
            path.write_text(broken)
            lines = self.authors(server)
            self.assertEqual((lines[-1]['state'], 'kept' in lines[0]), ('ok', False), broken)
            self.assertEqual(json.loads(path.read_text())['series'].keys(), whole['series'].keys(), 'written again')
        server.close()
        lines = self.authors(server)
        self.assertEqual((len(lines[0]['kept']), lines[-1]['state']), (3, 'unreachable'), 'what was kept is told with Kavita down')

    def test_runs_that_keep_the_same_file_at_once(self):
        code = ('import sys; from concurrent.futures import ThreadPoolExecutor; from pathlib import Path; sys.path.insert(0, sys.argv[1]); import library\n'
                'path = Path(sys.argv[2])\n'
                'def write(n):\n'
                '    library.store(path, bytes([65 + n % 20]) * 300000); library.keep("watch", {"n": "x" * 300000})\n'
                '    assert len(set(path.read_bytes())) == 1\n'
                'with ThreadPoolExecutor(16) as pool: list(pool.map(write, range(200)))')
        done = subprocess.run(['python3', '-c', code, str(SCRIPT.parent), str(self.cache / 'one.jpg')], capture_output=True, text=True, env=self.env(), timeout=30)
        self.assertEqual(done.returncode, 0, done.stderr[-600:])
        self.assertEqual([path.name for path in self.cache.parent.glob('**/*.part')], [])

    def videos(self, server, order='newest', kind='all', genre='', next='', count='60'):
        answer = self.run_script('video-list', server.url, order, kind, genre, next, count)
        self.assertEqual(answer['state'], 'ok', answer)
        return answer

    def test_the_library_newest_first_pages_films_and_series_as_one_list(self):
        series = [jellyfin_item(f'show{n}', f'Show {n}', 'Series', DateLastMediaAdded=f'2026-11-{30 - n:02}T10:00:00Z') for n in range(20)]
        films = [jellyfin_item(f'film{n}', f'Film {n}', 'Movie', DateCreated=f'2026-11-{30 - n:02}T09:00:00Z') for n in range(5)]
        fake = Jellyfin(series=series, films=films)
        jellyfin = self.server(fake)
        pages = [self.videos(jellyfin, count='8')]
        self.assertEqual(sorted(fake.paged), [('Movie', 'DateCreated,SortName', 'Descending,Ascending', 0, 8),
                                              ('Series', 'DateLastContentAdded,SortName', 'Descending,Ascending', 0, 8)])
        self.assertEqual([item['title'] for item in pages[0]['items']][:4], ['Show 0', 'Film 0', 'Show 1', 'Film 1'])
        while pages[-1]['next']:
            pages.append(self.videos(jellyfin, count='8', next=pages[-1]['next']))
        self.assertEqual([len(page['items']) for page in pages], [8, 8, 8, 1])
        self.assertEqual({page['total'] for page in pages}, {25})
        told = [item['itemId'] for page in pages for item in page['items']]
        self.assertEqual(sorted(told), sorted(item['Id'] for item in series + films), 'each once')
        self.assertEqual([item for item in told if item.startswith('show')], [item['Id'] for item in series], 'in order across the pages')
        self.assertEqual(['genres' in page for page in pages], [True, False, False, False], 'the genres once, with the first')

    def test_the_library_in_each_order_and_filter(self):
        def video(id, name, kind, year, played, *genres):
            return jellyfin_item(id, name, kind, ProductionYear=year, played=played, Genres=list(genres), DateCreated='2026-11-01T09:00:00Z')
        fake = Jellyfin(films=[video('b', 'Borealis', 'Movie', 2020, True, 'Drama'), video('d', 'Driftwood', 'Movie', 2024, False, 'Sci-Fi & Fantasy')],
                        series=[video('c', 'Cinder', 'Series', 2020, False, 'Drama'), video('a', 'Anchor', 'Series', 2011, True, 'Comedy')])
        jellyfin = self.server(fake)

        def listed(*args, **kwargs):
            return ''.join(item['itemId'] for item in self.videos(jellyfin, *args, **kwargs)['items'])
        self.assertEqual(listed('title'), 'abcd')
        self.assertEqual(listed('year'), 'dbca', 'the latest year first, those of one year by title')
        self.assertEqual(listed('unwatched'), 'cdab', 'the watched ones after, each by title')
        self.assertEqual((listed('title', 'film'), listed('title', 'series')), ('bd', 'ac'))
        self.assertEqual(listed('newest', 'series'), 'ca')
        self.assertEqual(listed('title', genre='Sci-Fi & Fantasy'), 'd', "a genre's name reaches Jellyfin whole")
        self.assertEqual(listed('title', 'series', genre='Drama'), 'c')
        none = self.videos(jellyfin, 'title', 'series', genre='Sci-Fi & Fantasy')
        self.assertEqual((none['items'], none['total'], none['next']), ([], 0, ''))
        self.assertEqual(none['genres'], ['Comedy', 'Drama'], 'the genres of the kind, whichever is chosen')
        first = self.videos(jellyfin, 'title', count='3')
        rest = self.videos(jellyfin, 'title', next=first['next'], count='3')
        self.assertEqual([''.join(item['itemId'] for item in page['items']) for page in (first, rest)], ['abc', 'd'])
        self.assertEqual((rest['next'], rest['total']), ('', 4))

        one = first['items'][1]
        self.assertEqual({key: one[key] for key in ('title', 'subtitle', 'kind', 'played')}, {'title': 'Borealis', 'subtitle': '2020', 'kind': 'Movie', 'played': True})
        self.assertEqual(fake.writes, [], 'looking through it marks nothing')
        for wrong in (('oldest', 'all', '', '', '60'), ('title', 'book', '', '', '60'), ('title', 'all', '', '5-5', '60'), ('newest', 'all', '', '5', '60'),
                      ('title', 'all', '', 'x', '60')):
            self.assertNotEqual(subprocess.run(['python3', str(SCRIPT), 'video-list', jellyfin.url, *wrong], capture_output=True, env=self.env(), timeout=30).returncode, 0, wrong)

    def test_the_library_sends_its_covers_after_and_keeps_only_the_unfiltered_start(self):
        kept = self.cache.parent / 'video-list.json'
        jellyfin = self.server(Jellyfin())
        self.videos(jellyfin, 'title', 'film')
        self.assertFalse(kept.exists(), 'a filter is gone by the next start')
        answer = self.videos(jellyfin, 'title', count='1')
        self.assertEqual([item['cover'] for item in answer['items']], ['' if self.landed else answer['items'][0]['cover']])
        told = json.loads(kept.read_text())
        self.assertEqual((told['order'], [item['title'] for item in told['items']], told['total']), ('title', ['Night Train'], 2))
        self.assertEqual(Path(told['items'][0]['cover']).read_text(), '"poster of film"')
        second = self.videos(jellyfin, 'title', count='1', next=answer['next'])
        self.assertEqual(second['items'][0]['cover'], '', 'the page comes without waiting for its posters')
        self.assertEqual(Path(self.landed['crown']).read_text(), '"poster of crown"', 'which follow')
        self.assertEqual(json.loads(kept.read_text()), told, 'a later page is not the start')

    def test_the_minutes_left_are_never_under_one_nor_told_without_a_length(self):
        def film(id, position, **extra):
            return jellyfin_item(id.replace(' ', '-'), id, 'Movie', position, **extra)
        unmeasured = film('unmeasured', 600)
        del unmeasured['RunTimeTicks']
        fake = Jellyfin(resume=[film('last seconds', 2980), film('not begun', 0), unmeasured, film('no length', 600, RunTimeTicks=None),
                                film('past its end', 3600), film('at its end', 3000)])
        jellyfin = self.server(fake)
        answer = self.run_script('watch', jellyfin.url, '', '', '')
        self.assertEqual({item['title']: item['left'] for item in answer['resume']},
                         {'last seconds': 1, 'not begun': 0, 'unmeasured': 0, 'no length': 0, 'past its end': 0, 'at its end': 0})

    def test_watch(self):
        fake = Jellyfin()
        jellyfin, sonarr, radarr, requests = (self.server(fake), self.server(arr('sonarr')), self.server(arr('radarr')),
                                              self.server(seerr))
        answer = self.run_script('watch', jellyfin.url, sonarr.url, radarr.url, requests.url)
        self.assertEqual(answer['state'], 'ok', answer)
        episode = answer['resume'][0]
        self.assertEqual({key: episode[key] for key in ('itemId', 'title', 'subtitle', 'kind')},
                         {'itemId': 'ep7', 'title': 'MINDHUNTER', 'subtitle': 'S2E7 · Episodio 7', 'kind': 'Episode'})
        self.assertAlmostEqual(episode['progress'], 1000 / 3000, places=3)
        self.assertEqual([(item['episode'], item['left']) for item in answer['resume']], [('S2E7', 33), ('', 2)], 'the minutes left, from the same answer')
        self.assertEqual(episode['url'], f'{jellyfin.url}/web/#/details?id=ep7&serverId=server-1', "its page in Jellyfin's web client")
        self.assertEqual(Path(episode['cover']).name, 'mh-mh-tag.jpg', "an episode shows its series' poster")
        self.assertEqual(answer['resume'][1]['subtitle'], '1977')
        self.assertEqual(answer['calendar']['state'], 'ok')
        self.assertEqual([(item['title'], item['subtitle']) for item in answer['calendar']['items']],
                         [('La bola negra', 'Digital'), ('Severance', 'S01E02 · Pilot')], 'by date, only this week')
        self.assertEqual([item['itemId'] for item in answer['calendar']['items']], ['', 'sev'],
                         "its series in Jellyfin, by its TVDB id; a film of that number in another catalogue isn't it")
        self.assertEqual([(item['title'], item['subtitle'], item['year']) for item in answer['requests']['items']],
                         [('Night Train', 'Available', '1977'), ('One Piece', 'Pending', '1999')])

        # Without Seerr's key or Radarr's URL, the rest still answers.
        (self.secrets / 'seerr').unlink()
        answer = self.run_script('watch', jellyfin.url, sonarr.url, '', requests.url)
        self.assertEqual(answer['requests']['state'], 'not_configured')
        self.assertEqual([item['source'] for item in answer['calendar']['items']], ['sonarr'])
        self.assertEqual(len(answer['resume']), 2)
        self.assertEqual(fake.writes, [], "Jellyfin's own client keeps the progress")

    def test_item(self):
        fake = Jellyfin()
        jellyfin = self.server(fake)
        film = self.run_script('item', jellyfin.url, 'film')
        self.assertEqual(film['state'], 'ok', film)
        self.assertEqual({key: film['item'][key] for key in ('itemId', 'kind', 'title', 'next', 'year', 'minutes', 'left', 'played')},
                         {'itemId': 'film', 'kind': 'film', 'title': 'Night Train', 'next': '', 'year': '1977', 'minutes': 50,
                          'left': 2, 'played': False}, 'a 3000 s film 2900 s in: 50 minutes long, 2 left')
        self.assertEqual(film['item']['url'], f'{jellyfin.url}/web/#/details?id=film&serverId=server-1', "Play opens its page in Jellyfin's web client")
        self.assertEqual(film['episodes'], [])

        # An episode from Continue watching opens its series, that episode next and its season's episodes
        episode = self.run_script('item', jellyfin.url, 'ep7')
        self.assertEqual({key: episode['item'][key] for key in ('itemId', 'kind', 'title', 'next', 'year', 'genres', 'overview')},
                         {'itemId': 'ep7', 'kind': 'series', 'title': 'MINDHUNTER', 'next': 'S2E7 · Episodio 7', 'year': '2017',
                          'genres': ['Crime', 'Drama'], 'overview': 'FBI agents interview imprisoned serial killers.'},
                         "the series' name, year and plot, and the episode that Play and the marks act on")
        self.assertEqual(episode['seasons'], [{'id': 'mh-s0', 'name': 'Specials'}, {'id': 'mh-s1', 'name': 'Season 1'},
                                              {'id': 'mh-s2', 'name': 'Season 2'}])
        self.assertEqual(episode['season'], 'mh-s2', "the next episode's season")
        self.assertEqual([(e['itemId'], e['number'], e['played'], e['left']) for e in episode['episodes']],
                         [('ep6', 6, True, 0), ('ep7', 7, False, 33)])

        # A series opens on what's next, or when nothing is its first season's first episode, not a special; another
        # season on asking
        series = self.run_script('item', jellyfin.url, 'mh')
        self.assertEqual((series['item']['itemId'], series['item']['next'], series['season']), ('ep1', 'S1E1 · Episodio 1', 'mh-s1'))
        other = self.run_script('item', jellyfin.url, 'ep7', 'mh-s1')
        self.assertEqual(([e['itemId'] for e in other['episodes']], other['item']['itemId']), (['ep1'], 'ep7'))
        self.assertEqual(fake.writes, [], 'the page only reads')

    def test_a_series_page_asks_for_its_parts_at_once_and_packed(self):
        kavita, together, packed = Kavita(), threading.Barrier(4, timeout=3), []

        def answer(method, path, headers, body):
            status, value, *kind = kavita(method, path, headers, body)
            if 'authenticate' in path:
                return status, value
            together.wait()  # None is answered until all four are asked: one after another, the first waits for nothing
            packed.append(headers.get('Accept-Encoding'))
            return status, gzip.compress(json.dumps(value).encode()), 'application/json', {'Content-Encoding': 'GZip'}  # Its name is the same in any case
        answered = self.run_script('series', self.server(answer).url, '82')
        self.assertEqual([answered['state'], answered['item']['title'], len(answered['parts'])], ['ok', 'Bleach (Full Color)', 3])
        self.assertEqual(packed, ['gzip'] * 4)

    def test_series(self):
        kavita = Kavita()
        server = self.server(kavita)
        manga = self.run_script('series', server.url, '82')
        self.assertEqual(manga['state'], 'ok', manga)
        reader = f'{server.url}/library/1/series/82/manga/'
        self.assertEqual(manga['item'], {'seriesId': 82, 'libraryId': 1, 'kind': 'manga', 'title': 'Bleach (Full Color)', 'next': 'Vol. 01',
                                         'year': '2001', 'writers': ['Tite Kubo'], 'genres': ['Action', 'Shounen'],
                                         'summary': 'Ichigo & the Soul Reapers. Hollows.', 'pages': 100, 'pagesRead': 90,
                                         'progress': 0.9, 'read': False, 'url': reader + '1644'},
                         "Continue reading opens Kavita's continue point; the summary as plain text")
        self.assertEqual([(part['kind'], part['number'], part['title'], part['chapters'], part['read'], part['progress'], part['url'])
                          for part in manga['parts']],
                         [('volume', '1', '', 2, True, 1, reader + '101'), ('volume', '2', '', 2, False, 0.625, reader + '1644'),
                          ('chapter', '5', 'Ch. 5 Fin', 0, False, 0, reader + '105')],
                         'its volumes in order, each opening its first chapter not read through, then the chapters in no volume; no specials')
        book = self.run_script('series', server.url, '77')
        self.assertEqual({key: book['item'][key] for key in ('kind', 'title', 'next', 'year', 'writers', 'url')},
                         {'kind': 'book', 'title': '1984', 'next': '', 'year': '', 'writers': ['George Orwell'],
                          'url': f'{server.url}/library/2/series/77/book/1485'}, "a book of one part names no chapter; no year is ''")
        self.assertEqual([(part['kind'], part['number']) for part in book['parts']], [('chapter', '')])
        boys = self.run_script('series', server.url, '84')
        self.assertEqual([(part['kind'], part['number'], part['title']) for part in boys['parts']],
                         [('volume', '0', ''), ('volume', '1', ''), ('chapter', '', '20th Century Boys'), ('chapter', '', 'Side Story')],
                         "a volume 0 is a volume since Kavita 0.8; a book of no number keeps a name, the series' when its own is that")
        self.assertEqual(kavita.writes, [], 'the page only reads')

    def test_shelves(self):
        server = self.server(Kavita())
        answer = self.run_script('shelves', server.url)
        self.assertEqual(answer['state'], 'ok', answer)
        self.assertEqual([(item['title'], item['seriesIds']) for item in answer['collections']], [('Cosmere', [77]), ('Shōnen', [82, 84])], 'by title')
        self.assertEqual(answer['collections'][0]['cover'], '', 'a collection without a cover has none')
        self.assertEqual(Path(self.landed['3']), self.cache / 'collection-3-c3.png')
        self.assertEqual(answer['later'], [84])
        self.assertEqual(server.handler.writes, [], 'reading the shelves writes nothing')

    def test_book(self):
        kavita = Kavita()
        server = self.server(kavita)
        for args in (('read', '82'), ('unread', '82'), ('later', '84'), ('not-later', '84'), ('off-deck', '77'), ('collect', '82', '3')):
            with self.subTest(args=args):
                self.assertEqual(self.run_script('book', server.url, *args), {'error': '', 'state': 'ok'})
        self.assertEqual(kavita.writes, [
            ('/api/Reader/mark-read', {}, {'seriesId': 82}), ('/api/Reader/mark-unread', {}, {'seriesId': 82}),
            ('/api/want-to-read/add-series', {}, {'seriesIds': [84]}), ('/api/want-to-read/remove-series', {}, {'seriesIds': [84]}),
            ('/api/Series/remove-from-on-deck', {'seriesId': '77'}, {}),
            ('/api/Collection/update-for-series', {}, {'collectionTagId': 3, 'seriesIds': [82], 'collectionTagTitle': 'Shōnen'})])
        result = subprocess.run(['python3', str(SCRIPT), 'book', server.url, 'collect', '82'], capture_output=True, text=True, timeout=30)
        self.assertNotEqual(result.returncode, 0, 'collect needs the collection')
        self.assertEqual(len(kavita.writes), 6)

    def test_video(self):
        fake = Jellyfin(writable=True)
        jellyfin = self.server(fake)
        for action in ('watched', 'unwatched', 'forget'):
            self.assertEqual(self.run_script('video', jellyfin.url, action, 'film')['state'], 'ok')
        self.assertEqual(fake.writes, [('POST', '/UserPlayedItems/film', 'user', None), ('DELETE', '/UserPlayedItems/film', 'user', None),
                                       ('POST', '/UserItems/film/UserData', 'user', {'PlaybackPositionTicks': 0})], "the admin's own")
        self.assertEqual(self.run_script('video', self.server(Jellyfin()).url, 'watched', 'film')['state'], 'unreachable', 'a refused write says so')

    def test_request(self):
        answered = []

        def seerr_writes(method, path, headers, body):
            if headers.get('X-Api-Key') != SEERR_KEY:
                return 401, {}
            answered.append((method, path))
            return 200, {}
        requests = self.server(seerr_writes)
        self.assertEqual(self.run_script('request', requests.url, 'approve', '4')['state'], 'ok')
        self.assertEqual(self.run_script('request', requests.url, 'decline', '5')['state'], 'ok')
        self.assertEqual(answered, [('POST', '/api/v1/request/4/approve'), ('POST', '/api/v1/request/5/decline')])
        self.assertEqual(self.run_script('request', '', 'approve', '4')['state'], 'not_configured')

    def test_seerr_search(self):
        def results(*items):
            return [dict({'mediaType': 'movie', 'mediaInfo': None}, **item) for item in items]
        answers = {'arrival': results({'id': 1, 'title': 'Arrival', 'releaseDate': '2016-11-11', 'posterPath': '/arrival.jpg', 'mediaInfo': {'status': 3, 'jellyfinMediaId': 'here'}},
                                      {'id': 2, 'mediaType': 'person', 'name': 'Arrival Person'},
                                      {'id': 3, 'mediaType': 'tv', 'name': 'Arrival Day', 'firstAirDate': '2022-01-01'}),
                   'the office': results({'id': 4, 'mediaType': 'tv', 'name': 'The Office', 'firstAirDate': '2005-03-24'},
                                         {'id': 5, 'mediaType': 'tv', 'name': 'The Office', 'firstAirDate': '2001-07-09'},
                                         {'id': 6, 'title': 'Office Space'}, {'id': 7, 'title': 'The Office Party'}),
                   'juegos del hambre 2012': [],
                   'juegos del hambre': results({'id': 1300968, 'title': 'Los juegos del hambre: Amanecer en la cosecha', 'releaseDate': '2026-11-20'},
                                                {'id': 70160, 'title': 'Los Juegos del Hambre', 'releaseDate': '2012-03-12'},
                                                {'id': 101299, 'title': 'Los Juegos del Hambre: En llamas', 'releaseDate': '2013-11-15'}),
                   'blade runner 2049': results({'id': 335984, 'title': 'Blade Runner 2049', 'releaseDate': '2017-10-04'}),
                   'blade runner': results({'id': 78, 'title': 'Blade Runner', 'releaseDate': '1982-06-25'})}
        english_only = {'the godfather': results({'id': 238, 'title': 'The Godfather', 'releaseDate': '1972-03-14'})}
        asked = []

        def fake(method, path, headers, body):
            if headers.get('X-Api-Key') != SEERR_KEY:
                return 401, {}
            url = urllib.parse.urlsplit(path)
            asked.append(url.query)
            query = dict(urllib.parse.parse_qsl(url.query))
            words = query['query'].casefold()
            if words in english_only:
                return 200, {'results': english_only[words] if query['language'] == 'en' else []}
            return 200, {'results': answers[words]}
        server = self.server(fake)
        answer = self.run_script('seerr-search', server.url, 'Arrival')
        self.assertEqual(answer['state'], 'ok')
        self.assertEqual(answer['items'], [{'tmdbId': 1, 'kind': 'movie', 'title': 'Arrival', 'year': '2016', 'status': 'requested', 'itemId': 'here',
                                            'cover': f'{server.url}/_next/image?url=https%3A%2F%2Fimage.tmdb.org%2Ft%2Fp%2Fw300_and_h450_face%2Farrival.jpg&w=256&q=75'},
                                           {'tmdbId': 3, 'kind': 'tv', 'title': 'Arrival Day', 'year': '2022', 'status': '', 'itemId': '', 'cover': ''}],
                         'the title that is the words first, as the library may have it already, then the others, and no person; a poster from Seerr itself')
        self.assertEqual([item['tmdbId'] for item in self.run_script('seerr-search', server.url, 'the office')['items']], [4, 5, 6, 7],
                         'two of that title first')
        self.assertIn('query=the%20office', asked[-1], 'spaces as %20, as Seerr wants')
        self.assertTrue(asked[-1].endswith('&language=es-ES'), 'Spanish first')
        self.assertEqual(self.run_script('seerr-search', server.url, 'juegos del hambre 2012')['items'],
                         [{'tmdbId': 70160, 'kind': 'movie', 'title': 'Los Juegos del Hambre', 'year': '2012', 'status': '', 'itemId': '', 'cover': ''}],
                         'a year at the end picks the title of that year')
        self.assertEqual([item['tmdbId'] for item in self.run_script('seerr-search', server.url, 'blade runner 2049')['items']], [335984],
                         'a year that is part of the title stays in it')
        self.assertEqual([item['tmdbId'] for item in self.run_script('seerr-search', server.url, 'the godfather')['items']], [238])
        self.assertEqual([dict(urllib.parse.parse_qsl(query))['language'] for query in asked[-2:]], ['es-ES', 'en'],
                         'English when Spanish finds nothing')
        self.assertEqual(self.run_script('seerr-search', '', 'x'), {'words': 'x', 'items': [], 'state': 'not_configured', 'error': 'no Seerr URL'},
                         'a failure keeps its words, so one for older words is dropped')

    def test_ask(self):
        asked = []

        def fake(method, path, headers, body):
            if headers.get('X-Api-Key') != SEERR_KEY:
                return 401, {}
            asked.append((method, path, json.loads(body)))
            return (409, {}) if json.loads(body)['mediaId'] == 1 else (201, {})
        server = self.server(fake)
        self.assertEqual(self.run_script('ask', server.url, 'movie', '329865')['state'], 'ok')
        self.assertEqual(self.run_script('ask', server.url, 'tv', '82856')['state'], 'ok')
        self.assertEqual(asked, [('POST', '/api/v1/request', {'mediaType': 'movie', 'mediaId': 329865}),
                                 ('POST', '/api/v1/request', {'mediaType': 'tv', 'mediaId': 82856, 'seasons': 'all'})])
        self.assertEqual(self.run_script('ask', '', 'movie', '1')['state'], 'not_configured')
        self.assertEqual(self.run_script('ask', server.url, 'movie', '1')['state'], 'unreachable', 'one Seerr turns down (asked already) fails')

    def test_sets(self):
        folder = self.home / 'sets'
        folder.mkdir()
        for name in ('REC-2026-11-11', 'REC-2026-10-28', 'REC-2026-09-01'):
            (folder / f'{name}.wav').write_bytes(b'')
        (folder / 'REC-2026-11-11.decks.json').write_text(json.dumps(DECKS))
        (folder / 'REC-2026-10-28.cue').write_text(CUE)
        (folder / 'notes.txt').write_text('not a set')
        answer = self.run_script('sets', str(folder))
        self.assertEqual(answer['state'], 'ok', answer)
        self.assertEqual([found['name'] for found in answer['sets']], ['REC-2026-11-11', 'REC-2026-10-28', 'REC-2026-09-01'])
        decks, cue, bare = answer['sets']
        self.assertEqual(decks['seconds'], 3085)
        self.assertEqual([(track['time'], track['artist'], track['bpm'], track['key']) for track in decks['tracks']],
                         [(0.0, 'Orla', 149.0, 'Eb'), (55.0, 'Tessel', 140.0, 'A')], 'by when each first went on air')
        self.assertEqual([(track['time'], track['title']) for track in cue['tracks']],
                         [(0, 'Paper Boats (Original Mix)'), (62.2, 'Slow Signal (Original Mix)')], 'a track back in the mix once')
        self.assertEqual(cue['tracks'][0]['file'], 'F:/DJ Library/Fast/Orla - Paper Boats (Original Mix).aiff')
        self.assertEqual(bare['tracks'], [])
        self.assertEqual(self.run_script('sets', str(self.home / 'nowhere'))['state'], 'not_configured')

    def test_save_playlist(self):
        tracks = json.dumps([{'artist': 'Orla', 'title': 'Paper Boats (Original Mix)'}, {'artist': 'Tessel', 'title': 'Slow Signal'}])
        navidrome = Navidrome()
        server = self.server(navidrome)
        answer = self.run_script('save-playlist', server.url, 'Warm-up', stdin=tracks)
        self.assertEqual(answer['state'], 'ok', answer)
        self.assertEqual(answer['added'], 1)
        self.assertEqual(answer['missing'], [{'artist': 'Tessel', 'title': 'Slow Signal'}])
        self.assertEqual(navidrome.writes, [('createPlaylist', navidrome.writes[0][1])])
        self.assertEqual(navidrome.writes[0][1]['songId'], ['s1'], 'the song by that artist, not another with the title')
        self.assertEqual(navidrome.writes[0][1]['name'], ['Warm-up'])

        # One of their own with that name gets the tracks added; a smart (read-only) one or someone else's doesn't.
        navidrome = Navidrome([{'id': 'smart', 'name': 'Warm-up', 'owner': 'user', 'readonly': True},
                               {'id': 'mine', 'name': 'Warm-up', 'owner': 'user', 'readonly': False}])
        server = self.server(navidrome)
        answer = self.run_script('save-playlist', server.url, 'Warm-up', stdin=tracks)
        self.assertEqual(answer['playlist'], {'id': 'mine', 'name': 'Warm-up'})
        self.assertEqual([(name, query['playlistId'], query['songIdToAdd']) for name, query in navidrome.writes],
                         [('updatePlaylist', ['mine'], ['s1'])])

        # Saving again adds nothing the playlist already has.
        navidrome = Navidrome([{'id': 'mine', 'name': 'Warm-up', 'owner': 'user', 'readonly': False, 'songs': ['s1']}])
        server = self.server(navidrome)
        answer = self.run_script('save-playlist', server.url, 'Warm-up', stdin=tracks)
        self.assertEqual((answer['state'], answer['added'], navidrome.writes), ('ok', 0, []))

        (self.secrets / 'navidrome').write_text('user:wrong')
        self.assertEqual(self.run_script('save-playlist', server.url, 'Warm-up', stdin=tracks)['state'], 'rejected')
        (self.secrets / 'navidrome').unlink()
        self.assertEqual(self.run_script('save-playlist', server.url, 'Warm-up', stdin=tracks)['state'], 'not_configured')


DECKS = {'version': 1, 'length': 3085.4, 'tracks': [
    {'title': 'Slow Signal (Original Mix)', 'artist': 'Tessel', 'file': '/mnt/dj/DJ Library/Fast/b.aiff', 'bpm': 140.0,
     'key': 'A', 'on_air': [[55.0, 300.0], [900.0, 950.0]]},
    {'title': 'Paper Boats (Original Mix)', 'artist': 'Orla', 'file': '/mnt/dj/DJ Library/Fast/a.aiff', 'bpm': 149.0,
     'key': 'Eb', 'on_air': [[0.0, 55.0]]}]}
CUE = '''REM RECORDED_BY "rekordbox-dj"
TITLE "REC-2026-10-28"
FILE "01 REC-2026-10-28.wav" WAVE
\tTRACK 01 AUDIO
\t\tTITLE "Paper Boats (Original Mix)"
\t\tPERFORMER "Orla"
\t\tFILE "F:/DJ Library/Fast/Orla - Paper Boats (Original Mix).aiff" WAVE
\t\tINDEX 01 00:00:00
\tTRACK 02 AUDIO
\t\tTITLE "Slow Signal (Original Mix)"
\t\tPERFORMER "Tessel"
\t\tINDEX 01 01:02:15
\tTRACK 03 AUDIO
\t\tTITLE "Paper Boats (Original Mix)"
\t\tPERFORMER "Orla"
\t\tINDEX 01 02:00:00
'''


class Navidrome:
    SONGS = [{'id': 's1', 'title': 'Paper Boats (Original Mix)', 'artist': 'Orla', 'path': 'Orla/Second Draft/Paper Boats.aiff'},
             {'id': 's9', 'title': 'Paper Boats (Original Mix)', 'artist': 'Someone Else', 'path': 'X/Y/Paper Boats.aiff'}]

    def __init__(self, playlists=()):
        self.playlists = list(playlists)
        self.writes = []

    def __call__(self, method, path, headers, body):
        url = urllib.parse.urlsplit(path)
        query = urllib.parse.parse_qs(url.query)
        login = query['u'] == ['user'] and query['t'] == [hashlib.md5((NAVIDROME_PASSWORD + query['s'][0]).encode()).hexdigest()]
        if not login:
            return 200, {'subsonic-response': {'status': 'failed', 'error': {'code': 40, 'message': 'Wrong username or password'}}}
        ok = {'status': 'ok', 'version': '1.16.1'}
        name = url.path.removeprefix('/rest/')
        if name == 'search3':
            songs = [song for song in self.SONGS if query['query'][0].lower() in song['title'].lower()]
            return 200, {'subsonic-response': dict(ok, searchResult3={'song': songs})}
        if name == 'getPlaylists':
            return 200, {'subsonic-response': dict(ok, playlists={'playlist': self.playlists})}
        if name == 'getPlaylist':
            found = next(playlist for playlist in self.playlists if playlist['id'] == query['id'][0])
            return 200, {'subsonic-response': dict(ok, playlist=dict(found, entry=[{'id': id} for id in found.get('songs', [])]))}
        self.writes.append((name, query))
        return 200, {'subsonic-response': dict(ok, playlist={'id': 'new'}) if name == 'createPlaylist' else ok}



if __name__ == '__main__':
    unittest.main()
