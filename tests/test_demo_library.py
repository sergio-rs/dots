#!/usr/bin/env python3
"""The demo's own library (bin/dots demo --library): scripts/demo/library.py builds it from the shell's kept answers
and their cached covers, and the fixture shows it in place of the free set.
Run with: python3 tests/run.py demo_library
"""
import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from shell_harness import SOURCE, ShellHarnessTest  # noqa: E402
from test_worst_case_qml import install_fake_services  # noqa: E402

from cli.demo import deep_merge, library_dir  # noqa: E402
from cli.dev import Refusal  # noqa: E402

BUILDER = SOURCE / 'scripts/demo/library.py'


class BuilderTest(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory(prefix='demo-library-')
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        cache = self.root / 'cache/quickshell/media/library'
        (cache / 'kavita').mkdir(parents=True)
        (cache / 'jellyfin').mkdir()
        (cache / 'kavita/series-7-a').write_bytes(b'book cover')
        (cache / 'jellyfin/42-b.jpg').write_bytes(b'film poster')
        # The kept answers carry progress, ids and the server's address: none of it may reach the library
        (cache / 'read.json').write_text(json.dumps({'state': 'ok', 'series': [
            {'seriesId': 7, 'libraryId': 3, 'title': 'Night Train', 'subtitle': 'Manga', 'progress': 0.6,
             'cover': f'file://{cache}/kavita/series-7-a', 'url': 'https://books.private.example/series/7'}]}))
        (cache / 'watch.json').write_text(json.dumps({'state': 'ok', 'resume': [], 'nextUp': [
            {'itemId': '42', 'title': 'Harbour Town', 'subtitle': 'S2E4 · The Pier', 'progress': 0.3, 'kind': 'Episode',
             'cover': f'file://{cache}/jellyfin/42-b.jpg', 'url': 'https://films.private.example/42'}], 'latest': []}))
        self.folder = self.root / 'library'
        self.folder.mkdir()

    def build(self, picks):
        (self.folder / 'picks.json').write_text(json.dumps(picks))
        return subprocess.run([sys.executable, str(BUILDER), 'build', str(self.folder)], capture_output=True, text=True,
                              env=dict(os.environ, XDG_CACHE_HOME=str(self.root / 'cache'),
                                       XDG_CONFIG_HOME=str(self.root / 'config')), timeout=60)

    def test_it_keeps_the_titles_picked_and_their_cached_covers_and_nothing_else(self):
        result = self.build({'libraries': ['Manga'], 'books': [{'title': 'Night Train', 'author': 'A. Writer'}],
                             'films': [{'title': 'Harbour Town', 'year': 2019}],
                             'home': {'sensor.air': {'state': '21.5', 'unit': '°C'}}})
        self.assertEqual(result.returncode, 0, result.stderr)
        library = json.loads((self.folder / 'library.json').read_text())
        self.assertEqual(library['books'], [{'title': 'Night Train', 'author': 'A. Writer', 'library': 0}])
        self.assertEqual(library['films'], [{'title': 'Harbour Town', 'year': 2019, 'kind': 'Series'}])
        self.assertEqual(library['home'], {'sensor.air': {'state': '21.5', 'unit': '°C'}})
        self.assertEqual((self.folder / 'covers' / library['covers']['Night Train']).read_bytes(), b'book cover')
        self.assertEqual((self.folder / 'covers' / library['covers']['Harbour Town']).read_bytes(), b'film poster')
        text = (self.folder / 'library.json').read_text()
        for private in ('private.example', 'progress', '0.6', 'S2E4'):
            self.assertNotIn(private, text)

    def test_the_photos_picked_are_listed_in_order_and_one_not_in_its_folder_stops_the_build(self):
        (self.folder / 'photos').mkdir()
        for name in ('b.jpg', 'a.jpg'):
            (self.folder / 'photos' / name).write_bytes(b'jpeg')
        self.assertEqual(self.build({'photos': ['b.jpg', 'a.jpg']}).returncode, 0)
        self.assertEqual(json.loads((self.folder / 'library.json').read_text())['photos'], ['b.jpg', 'a.jpg'])
        result = self.build({'photos': ['b.jpg', 'gone.jpg']})
        self.assertNotEqual(result.returncode, 0)
        self.assertIn('gone.jpg', result.stderr)

    def test_a_title_the_shell_doesnt_have_stops_the_build_and_the_last_build_stays_whole(self):
        self.assertEqual(self.build({'books': [{'title': 'Night Train', 'author': ''}]}).returncode, 0)
        before = (self.folder / 'library.json').read_text()
        result = self.build({'books': [{'title': 'Not on the shelf', 'author': ''}]})
        self.assertNotEqual(result.returncode, 0)
        self.assertIn('Not on the shelf', result.stderr)
        self.assertEqual((self.folder / 'library.json').read_text(), before)
        cover = json.loads(before)['covers']['Night Train']
        self.assertEqual((self.folder / 'covers' / cover).read_bytes(), b'book cover')

    def test_a_book_shows_under_the_name_and_at_the_place_picked(self):
        self.assertEqual(self.build({'books': [{'title': 'Night Train', 'as': 'Tren nocturno', 'author': 'A. Writer',
                                                'progress': 0.45, 'at': 'Vol. 02'}]}).returncode, 0)
        library = json.loads((self.folder / 'library.json').read_text())
        self.assertEqual(library['books'], [{'title': 'Tren nocturno', 'author': 'A. Writer', 'library': 0, 'progress': 0.45, 'at': 'Vol. 02'}])
        self.assertEqual((self.folder / 'covers' / library['covers']['Tren nocturno']).read_bytes(), b'book cover')

    def test_a_meal_with_no_time_of_day_is_refused(self):
        for meal in ({'grams': 20}, {'at': '19h', 'grams': 20}):
            result = self.build({'meals': [meal]})
            self.assertNotEqual(result.returncode, 0)
            self.assertIn('HH:MM', result.stderr)

    def test_a_recorded_set_has_each_track_once_at_its_first_play_in_hours_minutes_and_seconds(self):
        def track(n, title, at):
            return f'  TRACK {n:02} AUDIO\n    TITLE "{title}"\n    PERFORMER "Someone"\n    FILE "/music/{title}.aiff" WAVE\n    INDEX 01 {at}\n'
        cue = self.root / 'REC-2026-12-01.cue'
        cue.write_text('REM DATE 2026-12-01\nTITLE "REC"\nPERFORMER "User"\nFILE "REC.wav" WAVE\n'
                       + track(1, 'One (Original Mix)', '00:00:00') + track(2, 'Two', '00:01:02') + track(3, 'One (Original Mix)', '01:02:03'))
        result = self.build({'sets': [str(cue)]})
        self.assertEqual(result.returncode, 0, result.stderr)
        text = (self.folder / 'library.json').read_text()
        [recorded] = json.loads(text)['sets']
        self.assertEqual([(t['title'], t['time']) for t in recorded['tracks']], [('One', 0), ('Two', 62)])
        self.assertEqual(recorded['seconds'], 3723 + 180)  # No recording beside it: its last track's start, and three minutes
        self.assertNotIn('/music/', text)


class FlagTest(unittest.TestCase):
    def test_a_folder_with_no_library_is_refused_before_any_run(self):
        with tempfile.TemporaryDirectory() as folder, self.assertRaises(Refusal) as refused:
            library_dir(folder)
        self.assertIn("no library.json", str(refused.exception))

    def test_its_settings_go_over_the_demos_object_by_object(self):
        demo = {"bar": {"jellyfin": {"enable": True, "url": "https://watch.example.com"}, "homeserver": {"areas": [1, 2]}}}
        own = {"bar": {"jellyfin": {"enable": False}, "homeserver": {"areas": [3]}}}
        self.assertEqual(deep_merge(demo, own), {"bar": {"jellyfin": {"enable": False, "url": "https://watch.example.com"},
                                                         "homeserver": {"areas": [3]}}})


HARNESS = '''//@ pragma UseQApplication
//@ pragma Env QT_QUICK_CONTROLS_STYLE=Basic
import qs
import qs.services
import qs.modules.common
import QtQuick
import Quickshell

ShellRoot {
    Timer {
        interval: 300
        running: Config.ready && ForkConfig.ready
        onTriggered: {
            Fixture.start();
            console.log("TEST books: " + JSON.stringify(Library.series.map(s => [s.title, s.subtitle, s.libraryId, s.cover])));
            console.log("TEST libraries: " + JSON.stringify(Library.libraries.map(l => l.name)));
            console.log("TEST resume: " + JSON.stringify(Library.resume.map(s => [s.title, s.kind, s.subtitle])));
            console.log("TEST albums: " + JSON.stringify(Fixture.albums));
            console.log("TEST playlist: " + JSON.stringify(Fixture.playlist(Fixture.playlists[0].id)));
            console.log("TEST photos: " + JSON.stringify([Immich.recent.map(p => p.cover), Immich.memories.map(m => m.cover),
                Immich.albums.map(a => [a.title, a.cover])]));
            console.log("TEST song: " + JSON.stringify([Fixture.songSeconds(0, 1), Fixture.songBpm(0, 1), Fixture.likedAlbums, Music.queue.map(q => q.filename)]));
            console.log("TEST sets: " + JSON.stringify(Music.sets.map(s => [s.name, s.tracks.length])));
            console.log("TEST reading: " + JSON.stringify(Library.continueReading.map(s => [s.title, s.subtitle, s.progress])));
            console.log("TEST today: " + JSON.stringify([Vikunja.list.map(t => t.content), Github.ownPrs.map(p => [p.number, p.checkStatus]), Homeserver.alerts.map(a => a.title)]));
            console.log("TEST air: " + JSON.stringify(HomeAssistant.entities["sensor.air"] ?? null));
            console.log("TEST load ok: true");
            Qt.quit();
        }
    }
}
'''


class FixtureLibraryTest(ShellHarnessTest):
    SHELL = HARNESS
    CONFIG = {'homeAssistant': {'sections': [{'title': 'Office', 'entities': ['sensor.air']}]}}

    def install_services(self):
        super().install_services()
        install_fake_services(self.config)

    def run_once(self):
        folder = self.home / 'library'
        (folder / 'covers').mkdir(parents=True)
        (folder / 'library.json').write_text(json.dumps({
            'libraries': ['Manga', 'Novels'],
            'books': [{'title': 'Night Train', 'author': 'A. Writer', 'library': 1, 'progress': 0.45, 'at': 'Vol. 02'}],
            'films': [{'title': 'Harbour Town', 'year': 2019, 'kind': 'Series'}],
            'sets': [{'name': 'REC-2026-12-01', 'recorded': 1796151600, 'seconds': 3903,
                      'tracks': [{'time': 0, 'artist': 'Someone', 'title': 'One', 'bpm': 141, 'key': '', 'file': ''}]}],
            'tasks': [{'title': 'Finish the book'}], 'alert': 'One file restored',
            'pulls': {'own': [{'number': 31, 'title': 'More light', 'repo': 'site', 'checks': 'PENDING'}]},
            'music': {'albums': [{'name': 'Low Light', 'artist': 'Someone', 'cover': 'low-light.jpg', 'songs': ['One', 'Two'],
                                  'seconds': [300, 319], 'bpm': [140, 141]}],
                      'liked': [0], 'queue': [[0, 1], [0, 0]],
                      'playlists': [{'name': 'Deep', 'songs': [[0, 1], [0, 0]]}], 'playing': [0, 1]},
            'home': {'sensor.air': {'state': '47', 'unit': '%'}},
            'covers': {'Night Train': 'night-train.jpg', 'Low Light': 'low-light.jpg'},
            'photos': [f'photo-{n:02d}.jpg' for n in range(1, 24)]}))
        with mock.patch.dict(os.environ, {'QS_FIXTURE': 'demo', 'QS_FIXTURE_LIBRARY': str(folder)}):
            values = self.run_harness()
        type(self).values = {key: json.loads(value) for key, value in values.items() if key != 'load ok'}
        type(self).folder = folder
        # As the builder writes one picked with books only: empty lists, no music
        (folder / 'library.json').write_text(json.dumps({'libraries': [], 'books': [{'title': 'Night Train', 'author': 'A. Writer', 'library': 0}],
                                                         'films': [], 'home': {}, 'covers': {}}))
        with mock.patch.dict(os.environ, {'QS_FIXTURE': 'demo', 'QS_FIXTURE_LIBRARY': str(folder)}):
            values = self.run_harness()
        type(self).partial = {key: json.loads(value) for key, value in values.items() if key != 'load ok'}

    def test_read_shows_the_librarys_books_in_its_libraries_with_its_covers(self):
        self.assertEqual(self.values['books'], [['Night Train', 'A. Writer', 2, f'file://{self.folder}/covers/night-train.jpg']])
        self.assertEqual(self.values['libraries'], ['Manga', 'Novels'])

    def test_watch_shows_the_librarys_films_as_they_are(self):
        self.assertEqual(self.values['resume'][0], ['Harbour Town', 'Series', '2019'])

    def test_the_music_is_the_librarys_albums_and_playlists(self):
        self.assertEqual(self.values['albums'], [['Low Light', 'Someone', ['One', 'Two']]])
        playlist = self.values['playlist']
        self.assertEqual(playlist['name'], 'Deep')
        self.assertEqual([song['title'] for song in playlist['songs']], ['Two', 'One'])
        self.assertEqual(playlist['songs'][0]['album'], 'Low Light')

    def test_a_song_has_its_own_length_and_tempo_and_the_queue_and_liked_albums_are_the_librarys(self):
        self.assertEqual(self.values['song'], [319, 141, ['album-0'], ['demo/stream/song-0-1', 'demo/stream/song-0-0']])
        self.assertEqual(self.values['sets'], [['REC-2026-12-01', 1]])

    def test_a_book_begun_is_at_the_place_the_library_says(self):
        self.assertEqual(self.values['reading'], [['Night Train', 'Vol. 02', 0.45]])

    def test_the_tasks_pull_requests_and_notice_are_the_librarys(self):
        self.assertEqual(self.values['today'], [['Finish the book'], [[31, 'PENDING']], ['One file restored']])

    def test_a_library_of_books_alone_keeps_the_free_sets_films_and_music(self):
        self.assertEqual(self.partial['books'][0][0], 'Night Train')
        self.assertEqual(self.partial['libraries'], ['Books'])
        self.assertEqual(self.partial['resume'][0][0], 'Big Buck Bunny')
        self.assertEqual(self.partial['albums'][0][0], 'Low Tide Signals')

    def test_photos_shows_the_librarys_photos_none_twice_with_the_demos_own_dates_and_albums(self):
        recent, memories, albums = self.values['photos']
        photo = lambda n: f'file://{self.folder}/photos/photo-{n:02d}.jpg'  # noqa: E731
        self.assertEqual(recent, [photo(n) for n in range(1, 13)])
        self.assertEqual(memories, [photo(n) for n in range(13, 16)])
        self.assertEqual(albums[0], ['Weekend hikes', photo(16)])
        self.assertEqual(len(set(recent + memories + [a[1] for a in albums])), 21)

    def test_a_library_without_photos_keeps_the_free_sets_drawn_ones(self):
        recent = self.partial['photos'][0]
        self.assertTrue(recent and all(cover.endswith('.svg') for cover in recent), recent)

    def test_home_shows_the_librarys_reading_over_the_demos_own(self):
        self.assertEqual((self.values['air']['state'], self.values['air']['unit']), ('47', '%'))


if __name__ == '__main__':
    unittest.main()
