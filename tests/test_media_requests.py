#!/usr/bin/env python3
"""How each film and series asked for stands, scripts/homeserver/media_requests.py, against a fake Seerr, Sonarr, Radarr and
Jellyfin and a fake keyring: a request in every state, judged by its own seasons; what is missing with no request; a
request's steps and episodes; a search, its end and its failures; each server down; that list and page only read; and that
no key leaves it. Nothing reaches the real servers, keyring or desktop.

Run with: python3 tests/run.py media_requests
"""
import json
import os
import subprocess
import tempfile
import unittest
from datetime import datetime, timedelta, timezone
from pathlib import Path
from urllib.parse import parse_qs, urlsplit

from bar_fakes import JsonServer, install_secret_tool
from shell_harness import SOURCE

SCRIPT = SOURCE / 'scripts/homeserver/media_requests.py'
KEYS = {app: f'{app}-test-key' for app in ('sonarr', 'radarr', 'seerr', 'jellyfin')}
NOW = datetime.now(timezone.utc)


def at(**offset):
    return (NOW + timedelta(**offset)).strftime('%Y-%m-%dT%H:%M:%SZ')


LOOKED = at(hours=-2)


def episode(series, season, number, state):
    """An episode here, missing, not aired, with no date or not monitored."""
    return {'id': series * 10000 + season * 100 + number, 'seriesId': series, 'seasonNumber': season, 'episodeNumber': number, 'title': f'Part {number}',
            'hasFile': state == 'here', 'monitored': state != 'unmonitored',
            **({'episodeFile': {'quality': {'quality': {'name': 'WEBDL-1080p', 'resolution': 1080}}, 'languages': [{'name': 'Spanish'}]}} if state == 'here' else {}),
            **({} if state == 'undated' else {'airDateUtc': at(days=7 * number if state == 'unaired' else -30)}),
            **({'lastSearchTime': LOOKED} if state == 'missing' else {})}


def series(id, title, monitored=True, **seasons):
    """A series and its episodes, `s1='here here missing'`: its figures as Sonarr counts them, where only what is monitored
    and has aired, or is here, is in episodeCount."""
    listed = [episode(id, int(name[1:]), number + 1, state) for name, states in seasons.items() for number, state in enumerate(states.split())]
    figures = []
    for name in seasons:
        own = [one for one in listed if one['seasonNumber'] == int(name[1:])]
        here = [one for one in own if one['hasFile']]
        due = [one for one in own if one['hasFile'] or one['monitored'] and one.get('airDateUtc', at(days=1)) < at()]
        figures.append({'seasonNumber': int(name[1:]), 'monitored': True, 'statistics': {'episodeFileCount': len(here), 'episodeCount': len(due), 'totalEpisodeCount': len(own)}})
    return {'id': id, 'title': title, 'year': 2000 + id, 'tvdbId': id + 500, 'tmdbId': id + 900, 'monitored': monitored, 'added': at(days=-9), 'seasons': figures, 'images': []}, listed


def film(id, title, **fields):
    return {'id': id, 'title': title, 'year': 1990 + id, 'tmdbId': id, 'monitored': True, 'hasFile': False, 'isAvailable': True, 'added': at(days=-9), 'images': [], **fields}


def asked(id, kind, media, status=2, seasons=(), **fields):
    owner = {'id': 1, 'displayName': 'Owner', 'permissions': 2}
    return {'id': id, 'type': kind, 'status': status, 'createdAt': at(days=-id), 'updatedAt': at(days=-id, minutes=5), 'requestedBy': owner, 'modifiedBy': owner,
            'media': {'mediaType': kind, 'tmdbId': media, 'tvdbId': media - 400 if kind == 'tv' else None, 'status': 4}, 'seasons': [{'seasonNumber': n} for n in seasons], **fields}


SERIES = [series(1, 'Whole', s1='here here', s2='here', s3='unmonitored unmonitored'),
          series(2, 'Partly in', s1='here missing missing unaired'),
          series(3, 'Same Name', s1='missing missing'),
          series(4, 'Same Name', s1='here here'),
          series(5, 'Airing', s1='here unaired unaired', s0='missing'),
          series(6, 'Not followed', s1='unmonitored unmonitored'),
          series(7, 'Rest not followed', s1='here unmonitored'),
          series(8, 'Nobody asked', s1='here missing', s2='missing'),
          series(9, 'Coming down', s1='here missing missing')]
FILMS = [film(1, 'In', hasFile=True, movieFile={'dateAdded': at(days=-1), 'quality': {'quality': {'name': 'Bluray-1080p', 'resolution': 1080}}, 'languages': [{'name': 'English'}]}),
         film(2, 'Nowhere', lastSearchTime=LOOKED), film(3, 'Digital soon', isAvailable=False, digitalRelease=at(days=9)),
         film(4, 'No date', isAvailable=False), film(5, 'Failed'), film(6, 'Stuck'), film(7, 'Not followed film', monitored=False),
         film(8, 'Nobody asked film', lastSearchTime=LOOKED), film(9, 'Cinemas', isAvailable=False, releaseDate=at(days=40)), film(10, 'Tried again')]
REQUESTS = [asked(1, 'tv', 901, 5, (1, 2)), asked(2, 'tv', 902, 2, (1,)), asked(3, 'tv', 903, 2, (1,)), asked(4, 'tv', 904, 5, (1,)), asked(5, 'tv', 905, 2, (1,)),
            asked(6, 'tv', 906, 2, (1,)), asked(7, 'tv', 907, 2, (1,)), asked(8, 'movie', 1, 5), asked(9, 'movie', 2), asked(10, 'movie', 3), asked(11, 'movie', 4),
            asked(12, 'movie', 5), asked(13, 'movie', 6), asked(14, 'movie', 7), asked(15, 'movie', 77), asked(16, 'movie', 78, 1, modifiedBy=None), asked(17, 'movie', 79, 3),
            asked(18, 'movie', 80, 4), asked(19, 'tv', 909, 2, (1,)), asked(20, 'tv', 905, 2, (0,)), asked(21, 'movie', 9)]
SIZE = 4_000_000_000
QUEUES = {'sonarr': [{'id': 1, 'seriesId': 9, 'seasonNumber': 1, 'episodeId': 90102, 'downloadId': 'pack', 'size': SIZE, 'sizeleft': SIZE / 4, 'timeleft': '00:04:00',
                      'status': 'downloading', 'trackedDownloadState': 'downloading', 'trackedDownloadStatus': 'ok'},
                     {'id': 2, 'seriesId': 9, 'seasonNumber': 1, 'episodeId': 90103, 'downloadId': 'pack', 'size': SIZE, 'sizeleft': SIZE / 4, 'timeleft': '00:04:00',
                      'status': 'downloading', 'trackedDownloadState': 'downloading', 'trackedDownloadStatus': 'ok'}],
          'radarr': [{'id': 3, 'movieId': 5, 'downloadId': 'a', 'size': SIZE, 'sizeleft': SIZE, 'status': 'failed', 'trackedDownloadState': 'failed', 'errorMessage': 'The archive is broken'},
                     {'id': 4, 'movieId': 6, 'downloadId': 'b', 'size': SIZE, 'sizeleft': 0, 'status': 'completed', 'trackedDownloadState': 'importPending', 'trackedDownloadStatus': 'warning',
                      'statusMessages': [{'title': 'x', 'messages': ['No files found']}]}]}


def past(kind, episode=None, download='d1', when=None, **fields):
    data = {key: fields.pop(key) for key in ('size', 'message', 'reason') if key in fields}
    return {'id': hash((kind, episode, download)) % 10**9, 'eventType': kind, 'date': when or at(days=-1), 'downloadId': download, 'episodeId': episode, 'data': data,
            'quality': {'quality': {'name': 'WEBDL-1080p', 'resolution': 1080}}, 'languages': [{'name': 'Spanish'}, {'name': 'English'}], **fields}


EVENTS = {1: 'grabbed', 3: 'downloadFolderImported', 4: 'downloadFailed', 5: 'episodeFileDeleted', 6: 'movieFileDeleted'}
HISTORY = {('series', '2'): [past('grabbed', 20101, 'one', at(days=-2), size='1500000000'), past('downloadFolderImported', 20101, 'one', at(days=-2, minutes=2), size='1400000000'),
                             past('downloadFailed', 20102, 'two', at(days=-1), message='No such file'), past('grabbed', 99999, 'other', at(days=-3))],
           ('movie', '1'): [past('grabbed', None, 'm', at(days=-1)), past('downloadFolderImported', None, 'm', at(days=-1, minutes=1), size='9000000000')]}


class Arr:
    def __init__(self, kind):
        self.command_message = 'Completed'
        self.kind, self.status, self.commands, self.command_status, self.refuse = kind, 200, [], 'completed', False
        self.broken = ()  # What it can't answer while the rest of it can
        self.active = []  # Commands it is already at

    def __call__(self, method, path, headers, body):
        if headers.get('X-Api-Key') != KEYS[self.kind]:
            return 401, {}
        if self.status != 200:
            return self.status, {}
        parts = urlsplit(path)
        query = {key: values[0] for key, values in parse_qs(parts.query).items()}
        where = parts.path.removeprefix('/api/v3/').split('/')
        if where[0] in self.broken:
            return 503, {}
        if where == ['command'] and method == 'POST':
            if self.refuse:
                return 500, {}
            self.commands.append(json.loads(body))
            return 201, {'id': len(self.commands), 'status': 'queued'}
        if where == ['command']:
            return 200, self.active + [{'id': 900, 'name': 'EpisodeSearch', 'status': 'completed', 'body': {'episodeIds': [20102]}}]
        if where[0] == 'command':
            return 200, {'id': int(where[1]), 'status': self.command_status, **({'message': 'Search gave up', 'exception': 'System.Exception: at line 1\n  at line 2'} if self.command_status == 'failed' else {'message': self.command_message})}
        if where[0] == 'queue':
            return 200, {'records': QUEUES[self.kind]}
        if where[0] == 'history':
            key = query.get('seriesId') or query.get('movieId')
            return 200, [record for record in HISTORY.get((where[1], key), []) if record['eventType'] == EVENTS[int(query['eventType'])]]
        if where[0] == 'episode':
            listed = next(listed for one, listed in SERIES if one['id'] == int(query['seriesId']))
            return 200, [one for one in listed if query.get('seasonNumber') in (None, str(one['seasonNumber']))]
        found = [one for one, _ in SERIES] if where[0] == 'series' else FILMS
        if len(where) == 1:
            return 200, found
        one = next((one for one in found if one['id'] == int(where[1])), None)
        return (200, one) if one else (404, {})


class Seerr:
    status = 200

    def __call__(self, method, path, headers, body):
        if headers.get('X-Api-Key') != KEYS['seerr'] or self.status != 200:
            return self.status if self.status != 200 else 401, {}
        where = urlsplit(path).path.removeprefix('/api/v1/').split('/')
        if where == ['request']:
            return 200, {'results': REQUESTS}
        if where[0] == 'request':
            one = next((one for one in REQUESTS if one['id'] == int(where[1])), None)
            return (200, one) if one else (404, {})
        return 200, {'title': f'Only Seerr knows {where[1]}', 'releaseDate': '2031-01-02'}


def jellyfin(method, path, headers, body):
    parts = urlsplit(path)
    if parts.path == '/Users':
        return 200, [{'Id': 'me', 'Policy': {'IsAdministrator': True}}]
    if parts.path == '/Items':
        return 200, {'Items': [{'Id': 'other', 'ProviderIds': {'Tmdb': '55'}}, {'Id': 'jf-2', 'ProviderIds': {'Tmdb': '902'}}, {'Id': 'jf-film', 'ProviderIds': {'Tmdb': '1'}}]}
    if parts.path == '/Shows/jf-2/Episodes':
        return 200, {'Items': [{'Id': 'jf-2-1', 'ParentIndexNumber': 1, 'IndexNumber': 1, 'DateCreated': at(days=-2), 'UserData': {'Played': False}, 'ServerId': 'home'},
                               {'Id': 'jf-2-9', 'ParentIndexNumber': 3, 'IndexNumber': 1, 'DateCreated': at(days=-5)}]}
    return (200, {'Id': parts.path.split('/')[-1], 'DateCreated': at(days=-1), 'ServerId': 'home'}) if parts.path.startswith('/Items/') else (404, {})


class MediaRequestsTest(unittest.TestCase):
    maxDiff = None

    def setUp(self):
        temp = tempfile.TemporaryDirectory(prefix='media-requests-')
        self.addCleanup(temp.cleanup)
        self.home = Path(temp.name)
        install_secret_tool(self.home / 'bin', self.home / 'secrets')
        for app, key in KEYS.items():
            (self.home / 'secrets' / app).write_text(key)
        self.fakes = {'sonarr': Arr('sonarr'), 'radarr': Arr('radarr'), 'seerr': Seerr(), 'jellyfin': jellyfin}
        self.servers = {app: JsonServer(fake) for app, fake in self.fakes.items()}
        for server in self.servers.values():
            self.addCleanup(server.close)
        self.urls = [self.servers[app].url for app in ('sonarr', 'radarr', 'seerr')]

    def run_script(self, *args):
        env = dict(os.environ, PATH=f'{self.home / "bin"}:{os.environ["PATH"]}', XDG_CACHE_HOME=str(self.home / 'cache'))
        result = subprocess.run(['python3', str(SCRIPT), *args], capture_output=True, text=True, env=env, timeout=30)
        self.assertEqual(result.returncode, 0, result.stderr)
        for key in KEYS.values():
            self.assertNotIn(key, result.stdout + result.stderr)
        return [json.loads(line) for line in result.stdout.splitlines()]

    def list(self, urls=None):
        answer = self.run_script('list', *(urls or self.urls))[0]
        self.assertEqual(answer['state'], 'ok', answer)
        return {item['key']: item for item in answer['items']}, answer['sources']

    def page(self, key, jellyfin=None):
        item = self.list()[0][key]
        return self.run_script('page', *self.urls, self.servers['jellyfin'].url if jellyfin is None else jellyfin, json.dumps(item))[0]

    def writes(self):
        return [(method, path) for server in self.servers.values() for method, path, _, _ in server.requests if method != 'GET']

    def test_each_request_stands_by_its_own_seasons(self):
        items, sources = self.list()
        self.assertEqual({key: item['state'] for key, item in items.items()}, {
            'request:1': 'complete', 'request:2': 'missing', 'request:3': 'missing', 'request:4': 'complete', 'request:5': 'airing', 'request:6': 'unmonitored',
            'request:7': 'partial', 'request:8': 'complete', 'request:9': 'missing', 'request:10': 'unaired', 'request:11': 'unaired', 'request:12': 'failed',
            'request:13': 'stuck', 'request:14': 'unmonitored', 'request:15': 'gone', 'request:16': 'pending', 'request:17': 'declined', 'request:18': 'unsent',
            'request:19': 'downloading', 'request:20': 'missing', 'request:21': 'unaired', 'series:8': 'missing', 'film:8': 'missing', 'film:10': 'missing'})
        self.assertEqual({source['state'] for source in sources.values()}, {'ok'})
        self.assertEqual(self.writes(), [], 'it only reads')
        counts = lambda key: [items[key][field] for field in ('total', 'here', 'missing', 'unaired', 'unmonitored', 'coming')]
        self.assertEqual(counts('request:1'), [3, 3, 0, 0, 0, 0], 'the season nobody asked for has no say')
        self.assertEqual(counts('request:2'), [4, 1, 2, 1, 0, 0])
        self.assertEqual(items['request:2']['looked'], LOOKED)
        self.assertEqual(counts('request:6'), [2, 0, 0, 0, 2, 0], 'a season with nothing monitored in it misses nothing')
        self.assertEqual(counts('request:20'), [1, 0, 1, 0, 0, 0], 'the specials, asked for by themselves')
        self.assertEqual(items['request:5']['next'], at(days=14))

    def test_two_series_of_one_name_are_told_by_their_ids(self):
        items, _ = self.list()
        self.assertEqual([[items[key][field] for field in ('title', 'year', 'arrId', 'here')] for key in ('request:3', 'request:4')],
                         [['Same Name', '2003', 3, 0], ['Same Name', '2004', 4, 2]])

    def test_what_a_film_waits_for(self):
        items, _ = self.list()
        self.assertEqual([[items[f'request:{id}'][field] for field in ('next', 'nextHow')] for id in (10, 11, 21)],
                         [[at(days=9), 'digital'], ['', ''], [at(days=40), 'expected']])
        self.assertEqual([items['request:12']['download'], items['request:13']['download']['error']],
                         [{'progress': 0.0, 'state': 'failed', 'eta': None, 'error': 'The archive is broken'}, 'No files found'])
        self.assertEqual([items['request:16'][field] for field in ('title', 'year', 'arrId', 'cover')], ['Only Seerr knows 78', '2031', None, ''],
                         'one no server has yet: its name from Seerr, and no cover')

    def test_a_pack_is_one_download(self):
        item = self.list()[0]['request:19']
        self.assertEqual([item['download']['progress'], item['download']['eta'], item['coming'], item['missing']], [0.75, 240, 2, 0])

    def test_what_nobody_asked_for_is_there_by_series(self):
        items, _ = self.list()
        self.assertEqual([items['series:8'][field] for field in ('request', 'seasons', 'missing', 'looked')], [None, [1, 2], 2, LOOKED])
        self.assertNotIn('series:2', items, 'a request names it already')
        self.assertEqual(items['film:8']['looked'], LOOKED)

    def test_a_server_down_empties_its_own_part(self):
        self.fakes['sonarr'].status = 503
        items, sources = self.list()
        self.assertEqual([sources[app]['state'] for app in ('seerr', 'sonarr', 'radarr')], ['ok', 'unreachable', 'ok'])
        self.assertEqual([items['request:1']['state'], items['request:2']['state'], items['request:9']['state']], ['complete', 'unknown', 'missing'],
                         'Seerr says itself that one is whole')
        self.fakes['sonarr'].status, self.fakes['seerr'].status = 200, 503
        items, sources = self.list()
        self.assertEqual(sources['seerr']['state'], 'unreachable')
        self.assertTrue(all(item['request'] is None for item in items.values()))
        self.assertIn('film:2', items, "what the others miss still shows")
        items, sources = self.list([self.urls[0], '', self.urls[2]])
        self.assertEqual(sources['radarr'], {'state': 'not_configured', 'error': 'no Radarr URL'})

    def test_with_none_of_them_it_says_why(self):
        for app in ('sonarr', 'radarr', 'seerr'):
            self.fakes[app].status = 401
        answer = self.run_script('list', *self.urls)[0]
        self.assertEqual([answer['state'], sorted(answer['sources'])], ['rejected', ['radarr', 'seerr', 'sonarr']])

    def test_a_series_page_tells_its_steps_and_episodes(self):
        page = self.page('request:2')
        self.assertEqual([(step['kind'], step['at']) for step in page['steps']], [
            ('asked', at(days=-2)), ('approved', at(days=-2)), ('found', at(days=-2)), ('arrived', at(days=-2, minutes=2)), ('failed', at(days=-1)), ('watchable', at(days=-2))])
        self.assertEqual([page['steps'][0]['by'], page['steps'][0]['you'], page['steps'][1]['itself']], ['Owner', True, True])
        found, arrived, failed, watchable = page['steps'][2:]
        self.assertEqual([found['quality'], found['languages'], found['size'], found['episodes']], [['1080p'], ['Spanish', 'English'], 1500000000, [[1, 1]]])
        self.assertEqual([arrived['size'], failed['why'], failed['episodes'], watchable['count']], [1400000000, 'No such file', [[1, 2]], 1])
        self.assertEqual([(row['number'], row['state'], row['jellyfinId']) for row in page['episodes']],
                         [(1, 'here', 'jf-2-1'), (2, 'missing', ''), (3, 'missing', ''), (4, 'unaired', '')])
        self.assertEqual([page['episodes'][0]['quality'], page['episodes'][1]['looked']], ['1080p', LOOKED])
        self.assertEqual([page['play']['itemId'], page['item']['state']], ['jf-2-1', 'missing'])
        self.assertEqual(self.writes(), [])

    def test_a_film_page(self):
        page = self.page('request:8')
        self.assertEqual([step['kind'] for step in page['steps']], ['asked', 'approved', 'found', 'arrived', 'watchable'])
        self.assertEqual([page['steps'][1]['at'], page['episodes'], page['play']['title'], page['item']['quality']], [at(days=-8), [], 'In', '1080p'])
        self.assertEqual([step['kind'] for step in self.page('film:8')['steps']], ['added'], 'one nobody asked for')

    def test_the_pages_of_what_went_no_further(self):
        self.assertEqual([[step['kind'] for step in self.page(key)['steps']] for key in ('request:16', 'request:17', 'request:18')],
                         [['asked'], ['asked', 'declined'], ['asked', 'approved', 'unsent']])
        item = dict(self.list()[0]['request:16'], request=999, key='request:999')
        page = self.run_script('page', *self.urls, '', json.dumps(item))[0]
        self.assertEqual([page['item']['state'], page['steps']], ['gone', []], 'deleted from Seerr while its page was open')
        item = dict(self.list()[0]['request:9'], arrId=404)
        self.assertEqual(self.run_script('page', *self.urls, '', json.dumps(item))[0]['item']['state'], 'gone', 'and from Radarr')

    def test_a_page_with_a_server_down_has_the_rest(self):
        page = self.page('request:2', jellyfin='http://127.0.0.1:9')
        self.assertEqual([page['sources']['jellyfin']['state'], page['play'], len(page['episodes'])], ['unreachable', None, 4])
        item = self.list()[0]['request:2']
        self.fakes['sonarr'].status = 503
        page = self.run_script('page', *self.urls, self.servers['jellyfin'].url, json.dumps(item))[0]
        self.assertEqual([page['sources']['sonarr']['state'], [step['kind'] for step in page['steps']], page['item']['here']],
                         ['unreachable', ['asked', 'approved', 'watchable'], 1])

    def test_a_search_says_how_many_copies_it_took(self):
        for message, found in [('Season search completed. 0 reports downloaded.', {'found': 0}), ('Season search completed. 1 report downloaded.', {'found': 1}),
                               ('Completed', {})]:
            with self.subTest(message):
                self.fakes['sonarr'].command_message = message
                self.assertEqual(self.run_script('look', 'sonarr', self.urls[0], '2', '1')[1], {'error': '', 'state': 'ok', 'looked': 2, **found})

    def test_a_search_asks_for_what_is_missing_alone(self):
        self.assertEqual(self.run_script('look', 'sonarr', self.urls[0], '2', '1'), [{'step': 'looking'}, {'error': '', 'state': 'ok', 'looked': 2}])
        self.assertEqual(self.run_script('look', 'sonarr', self.urls[0], '3', '1')[1]['looked'], 2)
        self.run_script('look', 'sonarr', self.urls[0], '2', '1', '20103')
        self.run_script('look', 'radarr', self.urls[1], '2')
        self.assertEqual(self.fakes['sonarr'].commands, [{'name': 'EpisodeSearch', 'episodeIds': [20102, 20103]}, {'name': 'SeasonSearch', 'seriesId': 3, 'seasonNumber': 1},
                                                         {'name': 'EpisodeSearch', 'episodeIds': [20103]}])
        self.assertEqual(self.fakes['radarr'].commands, [{'name': 'MoviesSearch', 'movieIds': [2]}])

    def test_a_search_with_nothing_missing_asks_nothing(self):
        self.assertEqual(self.run_script('look', 'sonarr', self.urls[0], '1', '1,2'), [{'error': '', 'state': 'ok', 'looked': 0}])
        self.assertEqual(self.run_script('look', 'radarr', self.urls[1], '1'), [{'error': '', 'state': 'ok', 'looked': 0}])
        self.assertEqual(self.writes(), [])

    def test_a_search_that_fails_says_why(self):
        self.fakes['sonarr'].refuse = True
        refused = self.run_script('look', 'sonarr', self.urls[0], '2', '1')
        self.assertEqual([len(refused), refused[0]['state']], [1, 'unreachable'], 'never "looking": the server took nothing')
        self.fakes['radarr'].command_status = 'failed'
        self.assertEqual(self.run_script('look', 'radarr', self.urls[1], '2'), [{'step': 'looking'}, {'state': 'failed', 'error': 'Search gave up'}])

    def changed(self, listed, *new):
        """Those servers' lists with more in them, until the test ends."""
        before = listed[:]
        self.addCleanup(lambda: listed.__setitem__(slice(None), before))
        listed.extend(new)

    # There is one Sonarr and one Radarr, not those of the 4K copies
    def test_a_4k_request_stands_as_seerr_says(self):
        def uhd(id, kind, media, status4k, status=2, seasons=()):
            one = asked(id, kind, media, status, seasons, is4k=True)
            one['media'].update(status=5, status4k=status4k, jellyfinMediaId='plain', jellyfinMediaId4k='uhd' if status4k == 5 else None)
            return one
        self.changed(REQUESTS, uhd(41, 'movie', 1, 3), uhd(42, 'movie', 77, 3), uhd(43, 'movie', 2, 5, 5), uhd(44, 'tv', 902, 4, seasons=(1,)), uhd(45, 'movie', 8, 1, 1))
        items, _ = self.list()
        told = {key: [items[f'request:{key}'][field] for field in ('state', 'fourK', 'arrId', 'total', 'quality', 'jellyfinId')] for key in range(41, 46)}
        self.assertEqual(told, {41: ['approved', 'requested', None, 0, '', ''], 42: ['approved', 'requested', None, 0, '', ''], 43: ['complete', 'available', None, 0, '', 'uhd'],
                                44: ['approved', 'partial', None, 0, '', ''], 45: ['pending', 'requested', None, 0, '', '']})
        self.assertEqual([items['request:41']['title'], items['request:42']['title']], ['In', 'Only Seerr knows 77'])
        self.assertIn('film:8', items, 'the plain copy is still missed')
        for server in self.servers.values():
            server.requests.clear()
        page = self.page('request:41')
        self.assertEqual([page['item']['state'], page['item']['arrId'], page['episodes'], [step['kind'] for step in page['steps']]], ['approved', None, [], ['asked', 'approved']])
        self.assertFalse([path for _, path, _, _ in self.servers['radarr'].requests if '/history' in path or '/movie/' in path], 'nor its page judged there')

    def test_a_page_of_one_approved_elsewhere_since(self):
        waiting = dict(self.list()[0]['request:16'])
        for media, state, here in ((2, 'missing', 0), (1, 'complete', 1), (78, 'gone', 0)):
            with self.subTest(media=media):
                self.changed(REQUESTS, asked(50 + media, 'movie', media))
                item = dict(waiting, request=50 + media, key=f'request:{50 + media}', tmdbId=media)
                page = self.run_script('page', *self.urls, '', json.dumps(item))[0]
                self.assertEqual([page['item']['state'], page['item']['here']], [state, here])
                self.assertEqual([step['kind'] for step in page['steps']][:2], ['asked', 'approved'])
        self.changed(REQUESTS, asked(61, 'tv', 902, seasons=(1,)))
        item = dict(waiting, request=61, key='request:61', app='sonarr', kind='tv', tmdbId=902, seasons=[1])
        page = self.run_script('page', *self.urls, '', json.dumps(item))[0]
        self.assertEqual([page['item']['state'], page['item']['arrId'], len(page['episodes'])], ['missing', 2, 4])
        self.fakes['sonarr'].status = 503
        self.assertEqual(self.run_script('page', *self.urls, '', json.dumps(item))[0]['item']['state'], 'unknown')

    def test_one_approved_a_moment_ago_is_on_its_way(self):
        self.changed(REQUESTS, asked(60, 'movie', 78, updatedAt=at(seconds=-20)))
        self.assertEqual(self.list()[0]['request:60']['state'], 'approved', "not gone from Radarr, which Seerr hasn't told yet")
        self.assertEqual(self.page('request:60')['item']['state'], 'approved')

    def test_a_server_that_answers_by_halves_has_nothing_unrequested(self):
        for broken in ('queue', 'episode'):
            with self.subTest(broken=broken):
                self.fakes['sonarr'].broken = self.fakes['radarr'].broken = (broken,)
                items, sources = self.list()
                self.assertEqual(sources['sonarr']['state'], 'unreachable')
                self.assertEqual([key for key in items if key.startswith('series:')], [])
                self.assertEqual([key for key in items if key.startswith('film:')], [] if broken == 'queue' else ['film:8', 'film:10'])

    def test_the_page_judges_an_episodes_downloads_as_the_list(self):
        failed = {'id': 7, 'seriesId': 9, 'seasonNumber': 1, 'episodeId': 90102, 'downloadId': 'first', 'size': SIZE, 'sizeleft': SIZE, 'status': 'failed',
                  'trackedDownloadState': 'failed', 'errorMessage': 'The archive is broken'}
        self.changed(QUEUES['sonarr'])
        QUEUES['sonarr'].insert(0, failed)  # Its second try comes after it
        listed, page = self.list()[0]['request:19'], self.page('request:19')
        self.assertEqual(listed['state'], 'failed')
        self.assertEqual([page['item'][field] for field in ('state', 'download', 'coming')], [listed[field] for field in ('state', 'download', 'coming')])
        self.assertEqual([row['state'] for row in page['episodes']], ['here', 'coming', 'coming'])

    def test_nothing_where_a_server_should_say_something(self):
        bare, listed = series(30, 'Bare', s1='missing')
        bare.update(seasons=None, images=None)
        empty, more = series(31, 'Empty', s1='missing')
        empty['seasons'][0]['statistics'] = {'episodeFileCount': None, 'episodeCount': None, 'totalEpisodeCount': None}
        self.changed(SERIES, (bare, listed), (empty, more))
        self.changed(FILMS, film(30, None, hasFile=True, movieFile={'dateAdded': None, 'quality': {'quality': {'name': None}}, 'languages': None}))
        self.changed(REQUESTS, asked(30, 'tv', 930, seasons=(1,)), asked(31, 'tv', 931, seasons=(1,)), asked(32, 'movie', 30, seasons=(), requestedBy=None))
        REQUESTS[-1]['seasons'] = None
        HISTORY[('series', '31')] = [past('grabbed', 310101, 'one', size=None), dict(past('grabbed', 310101, 'one'), date=None), dict(past('downloadFailed', 310101, 'two'), date=None)]
        self.addCleanup(HISTORY.pop, ('series', '31'))
        items, sources = self.list()
        self.assertEqual([sources['sonarr']['state'], items['request:30']['state'], items['request:31']['state'], items['request:32']['state'], items['request:32']['at']],
                         ['ok', 'missing', 'missing', 'complete', ''])
        self.assertEqual([step['kind'] for step in self.page('request:31')['steps']], ['asked', 'approved', 'failed', 'found'])
        self.assertEqual(self.page('request:32')['item']['state'], 'complete')

    def test_times_are_compared_as_moments(self):
        whole, part = '2031-01-01T00:00:00Z', '2031-01-01T00:00:00.5Z'  # As text, the later one comes first
        one, listed = series(33, 'Fractions', s1='unaired unaired')
        listed[0]['airDateUtc'], listed[1]['airDateUtc'] = part, whole
        self.changed(SERIES, (one, listed))
        self.changed(FILMS, film(33, 'Fractions film', isAvailable=False, digitalRelease=part, physicalRelease=whole))
        self.changed(REQUESTS, asked(33, 'tv', 933, seasons=(1,)), asked(34, 'movie', 33))
        HISTORY[('series', '33')] = [past('downloadFailed', 330101, 'a', '2026-01-01T12:00:00.5Z'), past('grabbed', 330101, 'b', '2026-01-01T12:00:00Z')]
        self.addCleanup(HISTORY.pop, ('series', '33'))
        items, _ = self.list()
        self.assertEqual([items['request:33']['next'], items['request:34']['next'], items['request:34']['nextHow']], [whole, whole, 'disc'])
        self.assertEqual([step['kind'] for step in self.page('request:33')['steps']][2:], ['found', 'failed'])

    def test_a_page_plays_what_came_since_the_list(self):
        item = dict(self.list()[0]['request:8'], here=0, missing=1, state='missing', jellyfinId='')
        page = self.run_script('page', *self.urls, self.servers['jellyfin'].url, json.dumps(item))[0]
        self.assertEqual([page['item']['here'], (page['play'] or {}).get('itemId'), page['steps'][-1]['kind']], [1, 'jf-film', 'watchable'])

    def given(self, listed, **fields):
        return json.dumps(dict(self.list()[0][listed], **fields))

    def page_of(self, given):
        return self.run_script('page', *self.urls, '', given)[0]

    def test_seerr_alone_decides(self):
        self.changed(REQUESTS, asked(71, 'tv', 902, 1, (1,)), asked(72, 'tv', 902, 3, (1,)))
        for key, state in (('request:71', 'pending'), ('request:72', 'declined')):
            with self.subTest(state=state):
                given = self.given(key)
                self.assertEqual(json.loads(given)['state'], state)
                self.fakes['seerr'].status = 503
                page = self.page_of(given)
                self.assertEqual([page['item']['state'], page['item']['missing'], page['sources']['seerr']['state']], [state, 2, 'unreachable'], 'its counts change no decision')
                self.fakes['seerr'].status = 200
                self.fakes['sonarr'].status = 503
                yes = dict(json.loads(given), request=2, key='request:2')  # Seerr gave its yes since
                self.assertEqual(self.page_of(json.dumps(yes))['item']['state'], 'unknown')
                self.fakes['sonarr'].status = 200
                self.assertEqual(self.page_of(json.dumps(yes))['item']['state'], 'missing')
        no = self.given('request:2', request=72, key='request:72')
        self.fakes['sonarr'].status = 503
        self.assertEqual(self.page_of(no)['item']['state'], 'declined', 'a no since, with Sonarr down')

    def test_what_was_declined_is_not_there_as_unrequested(self):
        self.changed(REQUESTS, asked(73, 'tv', 908, 3, (1,)), asked(74, 'movie', 8, 3))
        items, _ = self.list()
        self.assertEqual([items['series:8']['seasons'], 'film:8' in items], [[2], False])

    def test_a_server_that_failed_any_part_changes_nothing(self):
        for key, broken in (('series:8', 'episode'), ('series:8', 'queue'), ('request:2', 'history'), ('request:19', 'queue'), ('film:8', 'queue'), ('request:9', 'movie')):
            with self.subTest(key=key, broken=broken):
                given = self.given(key)
                self.fakes['sonarr'].broken = self.fakes['radarr'].broken = (broken,)
                page = self.page_of(given)
                self.assertEqual([page['item'], page['episodes']], [json.loads(given), []])
                self.fakes['sonarr'].broken = self.fakes['radarr'].broken = ()
        self.fakes['sonarr'].broken = self.fakes['radarr'].broken = ('queue',)
        items, _ = self.list()
        self.assertEqual([[items[key][field] for field in ('title', 'state', 'missing', 'total')] for key in ('request:2', 'request:9')],
                         [['Partly in', 'unknown', 0, 0], ['Nowhere', 'unknown', 0, 0]])

    def test_a_page_has_the_seasons_seerr_says_now(self):
        self.changed(REQUESTS, asked(75, 'tv', 908, seasons=(2,)))
        given = self.given('request:75', seasons=[1], total=2, here=1, missing=1)
        page = self.page_of(given)
        self.assertEqual([page['item'][field] for field in ('seasons', 'total', 'here', 'missing')] + [[row['season'] for row in page['episodes']]], [[2], 1, 0, 1, [2]])
        self.fakes['sonarr'].status = 503
        self.assertEqual([self.page_of(given)['item'][field] for field in ('seasons', 'total', 'state')], [[2], 0, 'unknown'], 'the counts were of others')

    def test_a_search_covers_no_more_than_is_missing(self):
        for id, states in ((40, 'missing missing unmonitored'), (41, 'missing missing unaired'), (42, 'missing missing missing')):
            self.changed(SERIES, series(id, f'Mixed {id}', s1=states))
        self.changed(QUEUES['sonarr'], {'id': 9, 'seriesId': 42, 'seasonNumber': 1, 'episodeId': 420103, 'status': 'queued'})
        for id in (40, 41, 42):
            self.assertEqual(self.run_script('look', 'sonarr', self.urls[0], str(id), '1')[1]['looked'], 2)
        self.assertEqual(self.fakes['sonarr'].commands, [{'name': 'EpisodeSearch', 'episodeIds': [id * 10000 + 101, id * 10000 + 102]} for id in (40, 41, 42)])
        for id, why in ((5, 'queued'), (7, 'not monitored'), (3, 'not out'), (1, 'here')):
            self.assertEqual(self.run_script('look', 'radarr', self.urls[1], str(id)), [{'error': '', 'state': 'ok', 'looked': 0}], why)
        self.assertEqual(self.fakes['radarr'].commands, [])

    def test_a_search_under_way_there_is_followed_and_not_sent_again(self):
        self.fakes['sonarr'].active = [{'id': 5, 'name': 'EpisodeSearch', 'status': 'started', 'body': {'episodeIds': [20102]}}]
        self.assertEqual(self.run_script('look', 'sonarr', self.urls[0], '2', '1', '20102'), [{'step': 'looking'}, {'error': '', 'state': 'ok', 'looked': 1}])
        self.assertEqual(self.fakes['sonarr'].commands, [])
        self.run_script('look', 'sonarr', self.urls[0], '2', '1')
        self.assertEqual(self.fakes['sonarr'].commands, [{'name': 'EpisodeSearch', 'episodeIds': [20103]}], 'the rest alone')
        self.fakes['sonarr'].active = [{'id': 6, 'name': 'SeasonSearch', 'status': 'queued', 'body': {'seriesId': 3, 'seasonNumber': 1}}]
        self.run_script('look', 'sonarr', self.urls[0], '3', '1')
        self.assertEqual(len(self.fakes['sonarr'].commands), 1)
        self.fakes['radarr'].active = [{'id': 7, 'name': 'MoviesSearch', 'status': 'started', 'body': {'movieIds': [2]}}]
        self.run_script('look', 'radarr', self.urls[1], '2')
        self.assertEqual(self.fakes['radarr'].commands, [])

    def test_a_search_past_the_time_it_is_followed_is_still_looking(self):
        self.fakes['radarr'].command_status = 'started'
        env = dict(os.environ, PATH=f'{self.home / "bin"}:{os.environ["PATH"]}', XDG_CACHE_HOME=str(self.home / 'cache'))
        code = f"import sys; sys.path.insert(0, {str(SCRIPT.parent)!r}); import media_requests as m; m.LOOK_WAIT = m.LOOK_EVERY = 0.1; m.main(['look', 'radarr', {self.urls[1]!r}, '2'])"
        result = subprocess.run(['python3', '-c', code], capture_output=True, text=True, env=env, timeout=30)
        self.assertEqual([json.loads(line) for line in result.stdout.splitlines()], [{'step': 'looking'}, {'error': '', 'state': 'ok', 'looked': 1, 'still': True}], result.stderr)

    def test_the_answer_kept_is_never_one_without_the_requests(self):
        self.list()
        kept = next(self.home.rglob('requests.json'))
        before = kept.read_text()
        self.fakes['seerr'].status = 503
        self.list()
        self.assertEqual(kept.read_text(), before)


if __name__ == '__main__':
    unittest.main()
