#!/usr/bin/env python3
"""The Photos tab's fetcher, `library.py photos`, and the Photos card's viewer's commands (photo-preview, photo-save,
favourite), an album's pages and a video in mpv (a stand-in) against a fake Immich and keyring: what they print, where
they cache and save, that favourite is the one write, and that the key goes in its header alone, never in mpv's
arguments. Nothing reaches the real Immich, keyring or desktop.

Run with: python3 tests/run.py library_photos
"""
import json
import os
import shutil
import subprocess
import sys
import tempfile
import time
import unittest
import urllib.parse
from datetime import datetime
from pathlib import Path
from unittest import mock

from bar_fakes import JsonServer, install_secret_tool
from shell_harness import SOURCE

SCRIPT = SOURCE / 'scripts/homeserver/library.py'
KEY = 'immich-test-key'
THIS_YEAR = datetime.now().year


def asset(id, thumbhash, kind='IMAGE', visibility='timeline', trashed=False, taken='2026-12-18T09:30:00.000Z', favourite=False):
    return {'id': id, 'thumbhash': thumbhash, 'type': kind, 'visibility': visibility, 'isTrashed': trashed, 'isFavorite': favourite,
            'isArchived': visibility == 'archive', 'fileCreatedAt': taken, 'localDateTime': taken}


MEMORIES = [
    {'id': 'mem-3', 'type': 'on_this_day', 'memoryAt': f'{THIS_YEAR - 3}-12-19T00:00:00.000Z', 'data': {'year': THIS_YEAR - 3},
     'assets': [asset('beach', 'AbC/12+=='), asset('dunes', 'dd1')]},
    {'id': 'mem-1', 'type': 'on_this_day', 'memoryAt': f'{THIS_YEAR - 1}-12-19T00:00:00.000Z', 'data': {'year': THIS_YEAR - 1},
     'assets': [asset('snow', 'sn1')]},
    # Every photo of it since trashed: nothing to show
    {'id': 'mem-9', 'type': 'on_this_day', 'memoryAt': f'{THIS_YEAR - 9}-12-19T00:00:00.000Z', 'data': {'year': THIS_YEAR - 9},
     'assets': [asset('gone', 'g1', trashed=True)]},
]
RECENT = [asset('latest', 'la1', taken='2026-12-19T08:00:00.000Z', favourite=True), asset('clip', 'cl1', kind='VIDEO'),
          asset('archived', 'ar1', visibility='archive'), asset('binned', 'bi1', trashed=True), asset('older', 'ol1')]
ALBUMS = [
    {'id': 'alb-old', 'albumName': 'Lisbon 2019', 'assetCount': 1, 'albumThumbnailAssetId': 'cover-old',
     'updatedAt': '2026-01-01T00:00:00.000Z', 'endDate': '2019-05-01T00:00:00.000Z',
     'lastModifiedAssetTimestamp': '2026-12-15T00:00:00.000Z'},  # An old photo of it edited lately
    {'id': 'alb-new', 'albumName': 'Cat', 'assetCount': 412, 'albumThumbnailAssetId': 'cover-new',
     'updatedAt': '2025-01-01T00:00:00.000Z', 'endDate': '2026-12-09T00:00:00.000Z',
     'lastModifiedAssetTimestamp': '2026-12-10T00:00:00.000Z'},
    {'id': 'alb-empty', 'albumName': 'Empty', 'assetCount': 0, 'albumThumbnailAssetId': None,
     'updatedAt': '2020-01-01T00:00:00.000Z'},
]


class Immich:
    def __init__(self, refuse=False, refuse_thumbnails=False, album=0):
        self.refuse = refuse
        self.refuse_thumbnails = refuse_thumbnails  # As for a key without asset.view
        self.albums = [dict(item) for item in ALBUMS]
        self.album = [asset(f'in-{n}', f't{n}', kind='VIDEO' if n == 1 else 'IMAGE') for n in range(album)]
        self.searches = []
        self.queries = []
        self.updates = []  # The bodies of PUT /api/assets

    def __call__(self, method, path, headers, body):
        if self.refuse or headers.get('x-api-key') != KEY:
            return 401, {'message': 'Invalid API key'}
        url = urllib.parse.urlsplit(path)
        self.queries.append(dict(urllib.parse.parse_qsl(url.query)))
        if method == 'GET' and url.path == '/api/memories':
            return 200, MEMORIES
        if method == 'POST' and url.path == '/api/search/metadata':
            search = json.loads(body)
            self.searches.append(search)
            if 'albumIds' in search['filter']:  # A page of an album; its cursor stands for where the next one starts
                start = int(search.get('cursor', 'at-0').removeprefix('at-'))
                end = start + search['size']
                return 200, {'assets': {'items': self.album[start:end], 'nextCursor': f'at-{end}' if end < len(self.album) else None}}
            return 200, {'assets': {'items': RECENT, 'count': len(RECENT), 'nextCursor': None, 'nextPage': None}}
        if method == 'GET' and url.path == '/api/albums':
            return 200, self.albums
        if method == 'GET' and url.path.startswith('/api/assets/') and url.path.endswith('/thumbnail'):
            if self.refuse_thumbnails:
                return 403, {'message': 'Missing required permission: asset.view'}
            size = dict(urllib.parse.parse_qsl(url.query)).get('size')
            return 200, f'{size} of {url.path.split("/")[3]}'.encode(), 'image/webp'
        if method == 'GET' and url.path.startswith('/api/assets/') and url.path.endswith('/original'):
            return 200, f'original of {url.path.split("/")[3]}'.encode(), 'image/jpeg'
        if method == 'GET' and url.path.startswith('/api/assets/'):
            return 200, {'id': url.path.split('/')[3], 'originalFileName': 'PXL_20261218_093000.jpg'}
        if method == 'PUT' and url.path == '/api/assets':
            self.updates.append(json.loads(body))
            return 204, b''
        return 404, {}


class LibraryPhotosTest(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory(prefix='library-photos-')
        self.addCleanup(self.temp.cleanup)
        self.home = Path(self.temp.name)
        self.secrets = self.home / 'secrets'
        install_secret_tool(self.home / 'bin', self.secrets)
        (self.secrets / 'immich').write_text(KEY)
        self.cache = self.home / 'cache/quickshell/media/library'

    def run_lines(self, *args, path=None):
        env = dict(os.environ, PATH=path or f'{self.home / "bin"}:{os.environ["PATH"]}', XDG_CACHE_HOME=str(self.home / 'cache'))
        result = subprocess.run([sys.executable, str(SCRIPT), *args], capture_output=True, text=True, env=env, timeout=30)
        self.assertNotIn(KEY, result.stdout + result.stderr)
        return [json.loads(line) for line in result.stdout.splitlines()]

    def run_script(self, *args, path=None):
        lines = self.run_lines(*args, path=path)
        self.assertEqual(len(lines), 1, lines)
        return lines[0]

    def install_mpv(self, does):
        """An mpv that writes down its arguments, environment and what it reads, then does this."""
        mpv = self.home / 'bin/mpv'
        mpv.write_text(f'#!/bin/sh\nprintf "%s\\n" "$@" > {self.home}/mpv.args\nenv > {self.home}/mpv.env\ncat > {self.home}/mpv.stdin\n{does}\n')
        mpv.chmod(0o755)

    def server(self, fake):
        server = JsonServer(fake)
        self.addCleanup(server.close)
        return server

    def test_memories_recent_and_albums(self):
        fake = Immich()
        server = self.server(fake)
        answer = self.run_script('photos', server.url + '/')
        self.assertEqual(answer['state'], 'ok', answer)

        self.assertEqual([(m['id'], m['year'], m['title'], m['count'], m['subtitle']) for m in answer['memories']],
                         [('mem-1', THIS_YEAR - 1, '1 year ago', 1, '1 item'), ('mem-3', THIS_YEAR - 3, '3 years ago', 2, '2 items')],
                         'newest first; a memory with nothing left on the timeline is left out')
        self.assertEqual(answer['memories'][1]['url'], f'{server.url}/memories/mem-3')
        self.assertEqual(Path(answer['memories'][1]['cover']), self.cache / 'immich/beach-AbC_12___', 'its first photo, by id and thumbhash')
        self.assertEqual(Path(answer['memories'][1]['cover']).read_bytes(), b'thumbnail of beach')

        self.assertEqual([(p['id'], p['video']) for p in answer['recent']], [('latest', False), ('clip', True), ('older', False)],
                         'archived and trashed ones left out, the order kept')
        self.assertEqual(answer['recent'][0]['url'], f'{server.url}/photos/latest')
        self.assertEqual([p['favorite'] for p in answer['recent']], [True, False, False])
        self.assertEqual([(a['id'], a['video'], a['url']) for a in answer['memories'][1]['assets']],
                         [('beach', False, f'{server.url}/photos/beach'), ('dunes', False, f'{server.url}/photos/dunes')],
                         "a memory's photos, for the viewer to step through, with no cover of their own")
        self.assertEqual(answer['recent'][0]['taken'], '2026-12-19T08:00:00.000Z')
        self.assertEqual(Path(answer['recent'][1]['cover']), self.cache / 'immich/clip-cl1')

        self.assertEqual([(a['title'], a['subtitle']) for a in answer['albums']],
                         [('Cat', '412 items'), ('Lisbon 2019', '1 item'), ('Empty', '0 items')], 'by their newest photo, an empty one last')
        self.assertEqual((answer['albums'][0]['url'], answer['albums'][0]['count'], answer['albums'][0]['order']),
                         (f'{server.url}/albums/alb-new', 412, 'desc'))
        self.assertEqual(Path(answer['albums'][0]['cover']), self.cache / 'immich/cover-new-2026-12-10T00_00_00.000Z',
                         "its cover's id and the album's newest asset change")
        self.assertEqual(Path(answer['albums'][0]['cover']).read_bytes(), b'thumbnail of cover-new')
        self.assertEqual(answer['albums'][2]['cover'], '', 'an album with no photo has no cover')

        # Only today's On this day, and the search asks for the timeline's latest
        self.assertIn({'for': f'{datetime.now().date():%Y-%m-%d}', 'type': 'on_this_day'}, fake.queries)
        self.assertEqual(fake.searches, [{'size': 24, 'orderBy': {'field': 'fileCreatedAt', 'direction': 'desc'},
                                          'filter': {'visibility': {'eq': 'timeline'}, 'trashedAt': {'eq': None}}}])

    def test_it_only_reads_and_the_key_stays_in_its_header(self):
        server = self.server(Immich())
        self.run_script('photos', server.url)
        writes = [(method, path) for method, path, _, _ in server.requests if method != 'GET']
        self.assertEqual(writes, [('POST', '/api/search/metadata')], 'the search is its only POST')
        self.assertTrue(all(KEY not in path for _, path, _, _ in server.requests), 'never in a URL')
        thumbnails = len([path for _, path, _, _ in server.requests if path.endswith('/thumbnail?size=thumbnail')])
        self.assertEqual(thumbnails, 7)
        self.assertEqual([path for _, path, _, _ in server.requests if path.startswith('/api/assets/') and not path.endswith('/thumbnail?size=thumbnail')],
                         [], 'no asset is read: an album names its cover')
        self.run_script('photos', server.url)
        self.assertEqual(len([path for _, path, _, _ in server.requests if path.endswith('/thumbnail?size=thumbnail')]), thumbnails,
                         'a cached thumbnail is never fetched again')

    def test_an_albums_cover_is_fetched_again_once_its_assets_change(self):
        fake = Immich()
        server = self.server(fake)
        first = self.run_script('photos', server.url)['albums'][0]['cover']
        fake.albums[1]['lastModifiedAssetTimestamp'] = '2026-12-18T00:00:00.000Z'  # Cat's cover edited
        again = self.run_script('photos', server.url)['albums'][0]['cover']
        self.assertNotEqual(again, first)
        self.assertEqual(Path(again).read_bytes(), b'thumbnail of cover-new')
        self.assertEqual(len([path for _, path, _, _ in server.requests if path == '/api/assets/cover-new/thumbnail?size=thumbnail']), 2)

    def test_the_last_good_answer_is_kept_for_the_next_start(self):
        server = self.server(Immich())
        answer = self.run_script('photos', server.url)
        kept = self.cache / 'photos.json'
        self.assertAlmostEqual(json.loads(kept.read_text())['at'] / 1000, time.time(), delta=60, msg='with when it was kept')
        self.assertEqual(json.loads(kept.read_text()), answer | {'at': mock.ANY})
        server.close()
        self.assertEqual(self.run_script('photos', server.url)['state'], 'unreachable')
        self.assertEqual(json.loads(kept.read_text()), answer | {'at': mock.ANY}, 'a failure leaves the last good answer')

    def test_favourite_is_the_one_write(self):
        fake = Immich()
        server = self.server(fake)
        self.assertEqual(self.run_script('favourite', server.url, 'latest', 'off')['state'], 'ok')
        self.assertEqual(self.run_script('favourite', server.url, 'older', 'on')['state'], 'ok')
        self.assertEqual(fake.updates, [{'ids': ['latest'], 'isFavorite': False}, {'ids': ['older'], 'isFavorite': True}])
        self.assertEqual([(method, path) for method, path, _, _ in server.requests], [('PUT', '/api/assets')] * 2)
        self.assertEqual(self.run_script('favourite', self.server(Immich(refuse=True)).url, 'older', 'on')['state'], 'rejected')

    def test_a_preview_is_fetched_once_and_only_read(self):
        server = self.server(Immich())
        answer = self.run_script('photo-preview', server.url, 'latest')
        self.assertEqual(Path(answer['path']), self.cache / 'immich/latest-preview')
        self.assertEqual(Path(answer['path']).read_bytes(), b'preview of latest')
        self.assertEqual(self.run_script('photo-preview', server.url, 'latest'), answer)
        self.assertEqual([(method, path) for method, path, _, _ in server.requests], [('GET', '/api/assets/latest/thumbnail?size=preview')])
        refused = self.server(Immich(refuse_thumbnails=True))
        self.assertEqual(self.run_script('photo-preview', refused.url, 'older')['state'], 'rejected')

    def test_save_downloads_the_original_under_its_own_name(self):
        server = self.server(Immich())
        folder = self.home / 'Pictures'
        first = Path(self.run_script('photo-save', server.url, 'latest', str(folder))['path'])
        second = Path(self.run_script('photo-save', server.url, 'latest', str(folder))['path'])
        self.assertEqual((first, second), (folder / 'PXL_20261218_093000.jpg', folder / 'PXL_20261218_093000 (1).jpg'), 'never over a file')
        self.assertEqual(second.read_bytes(), b'original of latest')
        self.assertEqual(sorted(path.name for path in folder.iterdir()), ['PXL_20261218_093000 (1).jpg', 'PXL_20261218_093000.jpg'])
        self.assertTrue(all(method == 'GET' and KEY not in path for method, path, _, _ in server.requests))

    def test_an_albums_photos_come_a_page_at_a_time_and_are_only_read(self):
        fake = Immich(album=150)
        server = self.server(fake)
        first = self.run_lines('album', server.url, 'alb-new', 'asc', '')
        page = first[0]
        self.assertEqual((page['state'], len(page['photos']), page['next']), ('ok', 120, 'at-120'))
        self.assertEqual({key: page['photos'][1][key] for key in ('id', 'video', 'favorite', 'url', 'cover')},
                         {'id': 'in-1', 'video': True, 'favorite': False, 'url': f'{server.url}/photos/in-1', 'cover': ''},
                         "listed before their covers are down, so the grid doesn't wait for them")
        covers = {id: file for line in first[1:] for id, file in line['covers'].items()}
        self.assertEqual(set(covers), {photo['id'] for photo in page['photos']}, 'which follow by id')
        self.assertEqual(Path(covers['in-1']).read_bytes(), b'thumbnail of in-1')

        last = self.run_lines('album', server.url, 'alb-new', 'asc', page['next'])[0]
        self.assertEqual(([photo['id'] for photo in last['photos']], last['next']), ([f'in-{n}' for n in range(120, 150)], ''))
        asked = {'size': 120, 'orderBy': {'field': 'fileCreatedAt', 'direction': 'asc'},
                 'filter': {'albumIds': {'any': ['alb-new']}, 'visibility': {'in': ['timeline', 'archive']}, 'trashedAt': {'eq': None}}}
        self.assertEqual(fake.searches, [asked, {**asked, 'cursor': 'at-120'}])
        self.assertEqual({(method, urllib.parse.urlsplit(path).path.split('/')[2]) for method, path, _, _ in server.requests},
                         {('POST', 'search'), ('GET', 'assets')}, 'the search is its only POST, and nothing needs more than reading')
        self.assertTrue(all(KEY not in path for _, path, _, _ in server.requests))

        again = self.run_script('album', server.url, 'alb-new', 'asc', '')
        self.assertEqual(again['photos'][1]['cover'], covers['in-1'], 'covers it has come with the page')

    def test_an_albums_states(self):
        self.assertEqual(self.run_script('album', self.server(Immich()).url, 'alb-empty', 'desc', ''),
                         {'state': 'ok', 'error': '', 'photos': [], 'next': ''})
        self.assertEqual(self.run_script('album', self.server(Immich(refuse=True)).url, 'alb-new', 'desc', '')['state'], 'rejected')
        gone = self.server(Immich())
        gone.close()
        self.assertEqual(self.run_script('album', gone.url, 'alb-new', 'desc', '')['state'], 'unreachable')

    def test_a_video_plays_in_mpv_which_gets_the_key_from_a_pipe_alone(self):
        self.install_mpv('echo PLAYING; exec sleep 0.2')
        server = self.server(Immich())
        self.assertEqual(self.run_script('photo-play', server.url, 'clip')['state'], 'ok')
        args = (self.home / 'mpv.args').read_text().splitlines()
        self.assertEqual(args[-1], f'{server.url}/api/assets/clip/video/playback')
        self.assertIn('--no-config', args, "nor may the user's own mpv.conf log it")
        self.assertNotIn(KEY, '\n'.join(args) + (self.home / 'mpv.env').read_text())
        header = f'x-api-key: {KEY}'
        self.assertEqual((self.home / 'mpv.stdin').read_text(), f'http-header-fields-append=%{len(header)}%{header}\n')
        kept = [path for path in self.home.rglob('*') if path.is_file() and KEY.encode() in path.read_bytes()]
        self.assertEqual({path.name for path in kept}, {'immich', 'mpv.stdin'}, "the fake keyring and this test's own record")

    def test_a_video_that_doesnt_play_says_so(self):
        self.install_mpv('echo "Failed to open"; exit 2')
        server = self.server(Immich())
        self.assertEqual(self.run_script('photo-play', server.url, 'clip')['state'], 'failed')
        (self.home / 'bin/mpv').unlink()
        (self.home / 'bin/cat').symlink_to(shutil.which('cat'))  # All the fake keyring needs of a PATH without the real mpv
        self.assertEqual(self.run_script('photo-play', server.url, 'clip', path=str(self.home / 'bin'))['state'], 'not_installed')

    def test_an_id_that_isnt_one_goes_nowhere(self):
        server = self.server(Immich())
        env = dict(os.environ, PATH=f'{self.home / "bin"}:{os.environ["PATH"]}', XDG_CACHE_HOME=str(self.home / 'cache'))
        result = subprocess.run(['python3', str(SCRIPT), 'favourite', server.url, '../users/me', 'on'], capture_output=True, text=True, env=env, timeout=30)
        self.assertNotEqual(result.returncode, 0)
        self.assertEqual(server.requests, [])

    def test_states(self):
        server = self.server(Immich(refuse=True))
        answer = self.run_script('photos', server.url)
        self.assertEqual(answer['state'], 'rejected', answer)
        refused = self.server(Immich(refuse_thumbnails=True))
        answer = self.run_script('photos', refused.url)
        self.assertEqual(answer['state'], 'rejected', 'a key that lists but may not view: every cover would be blank')
        self.assertIn('asset.view', answer['error'])
        self.assertFalse((self.cache / 'photos.json').exists(), 'kept only when good')
        (self.secrets / 'immich').unlink()
        self.assertEqual(self.run_script('photos', server.url)['state'], 'not_configured')
        self.assertEqual(self.run_script('photos', '')['state'], 'not_configured', 'no address')


if __name__ == '__main__':
    unittest.main()
