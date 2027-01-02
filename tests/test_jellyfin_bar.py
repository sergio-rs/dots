#!/usr/bin/env python3
"""The bar's Jellyfin widget: scripts/homeserver/homeserver.py against a fake Jellyfin and keyring,
then the Jellyfin service in isolated, offscreen Quickshell (tests/shell_harness.py).
Run with: python3 tests/run.py jellyfin
"""
import json
import os
from pathlib import Path
import subprocess
import tempfile
import unittest

from bar_fakes import JsonServer, install_secret_tool
from shell_harness import ShellHarnessTest, SOURCE

SCRIPT = SOURCE / 'scripts/homeserver/homeserver.py'
KEY = 'jellyfin-key'
SESSIONS = [
    {'Id': 's1', 'UserName': 'Guest', 'DeviceName': 'LG Smart TV', 'PlayState': {'PositionTicks': 900 * 10**7, 'IsPaused': False},
     'NowPlayingItem': {'Name': 'The North Remembers', 'SeriesName': 'Game of Thrones', 'ParentIndexNumber': 2,
                        'IndexNumber': 1, 'RunTimeTicks': 3600 * 10**7}},
    {'UserName': 'user', 'DeviceName': 'Zen'},
]
USERS = [{'Name': 'Guest', 'Id': 'guest', 'Policy': {'IsAdministrator': False}},
         {'Name': 'user', 'Id': 'user', 'Policy': {'IsAdministrator': True}}]
# Jellyfin groups a batch of a series' episodes under the series; the series' own date is when it first came in.
LATEST = [{'Id': 'boruto', 'Type': 'Series', 'Name': 'Boruto', 'DateCreated': '2026-10-23T12:00:00Z'},
          {'Id': 'dune', 'Type': 'Movie', 'Name': 'Dune', 'DateCreated': '2026-11-28T09:00:00Z'},
          {'Id': 'office', 'Type': 'Series', 'Name': 'The Office', 'DateCreated': '2026-10-18T17:00:00Z'}]
BORUTO_LATELY = {'Items': [{'Name': 'Ao', 'DateCreated': '2026-11-29T11:11:00Z'}], 'TotalRecordCount': 30}
# Left half way: an episode (its series' poster) and a film (its own). Next up repeats the series, which counts once.
RESUME = {'Items': [{'Id': 'ep7', 'Name': 'Episodio 7', 'SeriesName': 'MINDHUNTER', 'SeriesId': 'mind', 'ParentIndexNumber': 2,
                     'IndexNumber': 7, 'RunTimeTicks': 3600 * 10**7, 'UserData': {'PlaybackPositionTicks': 900 * 10**7},
                     'SeriesPrimaryImageTag': 'mtag'},
                    {'Id': 'dune', 'Name': 'Dune', 'RunTimeTicks': 9000 * 10**7, 'UserData': {'PlaybackPositionTicks': 4500 * 10**7},
                     'ImageTags': {'Primary': 'dtag'}}]}
NEXT_UP = {'Items': [{'Id': 'ep8', 'Name': 'Episodio 8', 'SeriesName': 'MINDHUNTER', 'SeriesId': 'mind', 'ParentIndexNumber': 2,
                      'IndexNumber': 8, 'SeriesPrimaryImageTag': 'mtag'},
                     {'Id': 'off2', 'Name': 'Diversity Day', 'SeriesName': 'The Office', 'SeriesId': 'office', 'ParentIndexNumber': 1,
                      'IndexNumber': 2}]}


MISSING = set()  # Paths this Jellyfin answers 404, as an older one does a call it hasn't got


def jellyfin(method, path, headers, body):
    if headers.get('Authorization') != f'MediaBrowser Token="{KEY}"':
        return 401, {}
    if any(path.startswith(missing) for missing in MISSING):
        return 404, {}
    if path.startswith('/Sessions'):
        return 200, SESSIONS
    if path.startswith('/Users'):
        return 200, USERS
    if path.startswith('/Items/Latest?userId=user&'):
        return 200, LATEST
    if path.startswith('/Items?ParentId=boruto&') and 'MinDateCreated=' in path:
        return 200, BORUTO_LATELY
    if path.startswith('/Items?ParentId=office&'):
        return 200, {'Items': [], 'TotalRecordCount': 0}
    if path.startswith('/UserItems/Resume?userId=user&'):
        return 200, RESUME
    if path.startswith('/Shows/NextUp?userId=user&'):
        return 200, NEXT_UP
    return 404, {}


class Fixture:
    def make(self, key):
        self.fake = JsonServer(jellyfin)
        self.addCleanup(self.fake.close)
        self.temp = Path(tempfile.mkdtemp(prefix='jellyfin-bar-'))
        install_secret_tool(self.temp / 'bin', self.temp / 'secrets')
        if key:
            (self.temp / 'secrets' / 'jellyfin').write_text(key)
        return f'{self.temp / "bin"}:{os.environ["PATH"]}'


class JellyfinScriptTest(Fixture, unittest.TestCase):
    def run_script(self, key):
        env = dict(os.environ, PATH=self.make(key))
        found = subprocess.run(['python3', str(SCRIPT), 'jellyfin', self.fake.url], capture_output=True, text=True, env=env)
        return json.loads(found.stdout)

    def test_who_watches_and_what_came_in_grouped_by_series(self):
        answer = self.run_script(KEY)
        self.assertEqual(answer['state'], 'ok')
        self.assertEqual(answer['watching'], [{'id': 's1', 'user': 'Guest', 'device': 'LG Smart TV', 'series': 'Game of Thrones',
                                               'title': 'The North Remembers', 'episode': 'S2E1', 'paused': False,
                                               'progress': 0.25, 'left': 2700}])
        # One row per series (with how many of its episodes came in lately, and when the newest did), as the
        # administrator sees the library.
        self.assertEqual([(a['id'], a['name'], a['count'], a['kind'], a['added']) for a in answer['added']],
                         [('boruto', 'Boruto', 30, 'Series', '2026-11-29T11:11:00Z'), ('dune', 'Dune', 1, 'Movie', '2026-11-28T09:00:00Z'),
                          ('office', 'The Office', 0, 'Series', '')])

    def test_what_to_watch_next_is_one_row_per_series_or_film_with_its_poster(self):
        answer = self.run_script(KEY)
        base = self.fake.url
        self.assertEqual(answer['continuing'], [
            {'itemId': 'ep7', 'name': 'MINDHUNTER', 'episode': 'S2E7', 'progress': 0.25, 'left': 2700,
             'image': f'{base}/Items/mind/Images/Primary?fillHeight=300&quality=90&tag=mtag', 'url': f'{base}/web/#/details?id=ep7'},
            {'itemId': 'dune', 'name': 'Dune', 'episode': '', 'progress': 0.5, 'left': 4500,
             'image': f'{base}/Items/dune/Images/Primary?fillHeight=300&quality=90&tag=dtag', 'url': f'{base}/web/#/details?id=dune'},
            {'itemId': 'off2', 'name': 'The Office', 'episode': 'S1E2', 'progress': 0, 'left': 0, 'image': '', 'url': f'{base}/web/#/details?id=off2'},
        ])
        self.assertNotIn(KEY, json.dumps(answer['continuing']))

    def test_a_jellyfin_without_resume_still_says_who_watches_and_what_is_next(self):
        MISSING.add('/UserItems/Resume')
        self.addCleanup(MISSING.clear)
        answer = self.run_script(KEY)
        self.assertEqual(answer['state'], 'ok')
        self.assertEqual([w['user'] for w in answer['watching']], ['Guest'])
        self.assertEqual([a['name'] for a in answer['added']], ['Boruto', 'Dune', 'The Office'])
        self.assertEqual([c['episode'] for c in answer['continuing']], ['S2E8', 'S1E2'])

    def test_no_key_in_the_keyring_is_not_configured_and_asks_nothing(self):
        answer = self.run_script('')
        self.assertEqual(answer['state'], 'not_configured')
        self.assertEqual(self.fake.requests, [])

    def test_a_refused_key_says_so_without_the_key(self):
        answer = self.run_script('wrong')
        self.assertEqual(answer['state'], 'rejected')
        self.assertNotIn('wrong', json.dumps(answer))


HARNESS = '''//@ pragma UseQApplication
//@ pragma Env QT_QUICK_CONTROLS_STYLE=Basic

import qs.modules.common
import qs.services
import QtQuick
import Quickshell

ShellRoot {
    id: harnessRoot
    readonly property bool started: Jellyfin.enabled || true
    property int waited: 0

    StepTimer {
        interval: 100
        running: true
        onFired: {
            harnessRoot.waited += interval;
            if (!["ready", "error"].includes(Jellyfin.load.status) && harnessRoot.waited < 10000)
                return;
            console.log("TEST load ok: true");
            console.log("TEST state: " + Jellyfin.load.status);
            console.log("TEST watching: " + Jellyfin.watching.map(w => w.user + " " + w.progress).join(", "));
            console.log("TEST added: " + Jellyfin.added.map(a => a.name + " " + a.count).join(", "));
            Qt.quit();
        }
    }
}
'''


class JellyfinWidgetTest(Fixture, ShellHarnessTest):
    SHELL = HARNESS
    KEPT_SERVICES = ShellHarnessTest.KEPT_SERVICES + ('Jellyfin.qml',)
    KEY = KEY

    def setUp(self):
        path = os.environ['PATH']
        os.environ['PATH'] = self.make(self.KEY)
        self.addCleanup(os.environ.__setitem__, 'PATH', path)
        self.CONFIG = {'bar': {'jellyfin': {'enable': True, 'url': self.fake.url}}}
        super().setUp()
        self.stub_bar_popups()

    def test_shows_who_watches_and_what_came_in(self):
        values = self.run_harness()
        self.assertEqual(values['state'], 'ready')
        self.assertEqual(values['watching'], 'Guest 0.25')
        self.assertEqual(values['added'], 'Boruto 30, Dune 1, The Office 0')


if __name__ == '__main__':
    unittest.main()
