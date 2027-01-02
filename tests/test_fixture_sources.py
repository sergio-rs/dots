#!/usr/bin/env python3
"""While the fixture is active (QS_FIXTURE), no service reaches a real source: the shell's real services, every
module on and every address pointing at a server of the test's own, are asked to fetch, and nothing calls a command
that reads the keyring, an account, the network or this machine's personal files (each one on PATH is a stand-in that
writes down how it was called and fails), and no request reaches the server. Without the fixture the same run does call
them, so the check sees what it looks for.

The machine's own devices (Wi-Fi through nmcli, the compositor through hyprctl) are left to the demo profile's sandbox,
which replaces them, so they're allowed here.
Run with: python3 tests/run.py fixture_sources
"""
import json
import os
import shutil
import unittest
from unittest import mock

from bar_fakes import JsonServer
from shell_harness import SOURCE, ShellHarnessTest

# What a service could reach a real source through
SOURCES = ('secret-tool', 'curl', 'wget', 'gh', 'bw', 'python3', 'python', 'cliphist', 'checkupdates', 'yay', 'whoami',
           'songrec', 'ssh', 'tailscale', 'notify-send', 'xdg-open', 'wl-copy', 'wl-paste', 'mpv')
# The machine's devices, which the demo profile's sandbox replaces
DEVICES = ('nmcli', 'hyprctl')

STAND_IN = '''#!/bin/sh
printf '%s\\n' "$(basename "$0") $*" >> "LOG"
exit 1
'''

HARNESS = '''//@ pragma UseQApplication
//@ pragma Env QT_QUICK_CONTROLS_STYLE=Basic
import qs
import qs.services
import qs.modules.common
import qs.modules.ii.home
import QtQuick
import Quickshell

ShellRoot {
    // A camera's still and its video on the Home tab, which fetches them itself
    HomeStill { width: 160; entity: "camera.room"; active: true; live: "camera.room"; onScreen: true }
    Timer {
        interval: 300
        running: Config.ready && ForkConfig.ready
        onTriggered: {
            Music.load();
            Agents.refresh();
            Downloads.refresh();
            Jellyfin.refresh();
            DjMusic.refresh();
            Homeserver.refresh();
            HomeAssistant.refresh();
            HomeAssistant.refreshHistory();
            Cliphist.refresh();
            WindowLayouts.ask();
            Weather.getData();
            Github.refresh();
            GoogleCalendar.refresh();
            SystemUpdates.refreshPacman();
            SystemUpdates.refreshAur();
            Library.refreshRead();
            Library.refreshWatch();
            Library.refreshShelves();
            Immich.refresh();
            Documents.refresh();
            KeyringStorage.fetchKeyringData();
            GoogleCloud.load();
            Music.refreshSets();
            Music.refreshDownloaded();
            Vikunja.refresh();
            Bitwarden.checkStatus();
            Bitwarden.sync();
            LauncherSearch.query = "night train";
            console.log("TEST user: " + SystemInfo.username + " " + Network.networkName.length);
            Fixture.start();
            if (Fixture.active)
                Music.addToPlaylist("focus", ["song-2-3", "song-0-0"]);
            done.start();
        }
    }
    Timer {
        id: done
        interval: 5000
        onTriggered: {
            const covers = [...Library.series, ...Library.resume, ...Library.nextUp, ...WatchLibrary.items,
                ...Immich.memories, ...Immich.recent, ...Immich.albums].map(item => item.cover)
                .concat(Jellyfin.continuing.map(item => item.image), Music.albums.map(album => Music.coverUrl(album.cover)));
            console.log("TEST covers: " + JSON.stringify(covers));
            console.log("TEST change: " + JSON.stringify([Music.change?.text ?? "", Music.change?.detail ?? "", Music.change?.previous?.length ?? -1, Music.coverUrl("")]));
            console.log("TEST music: " + JSON.stringify([Music.songs.length, Music.playlists.length, Music.favourites.length]));
            console.log("TEST albums: " + JSON.stringify([Music.albums.length, Music.likedAlbums.length, Music.albums.filter(album => album.year > 0 && album.genre).length,
                Music.albums.filter(album => new Set(Music.songs.filter(song => song.albumId === album.id).map(song => song.disc)).size > 1).length,
                Music.songs.filter(song => song.track > 0).length === Music.songs.length, Music.albumlessSongs,
                Music.songs.filter(song => song.album === "[Unknown Album]").length]));
            console.log("TEST documents: " + JSON.stringify([Documents.state, Documents.waiting.length, Documents.waitingCount,
                Documents.latest.length, Documents.count, [...Documents.waiting, ...Documents.latest].filter(doc => doc.title && doc.url).length]));
            console.log("TEST layouts: " + JSON.stringify([WindowLayouts.layouts.map(layout => WindowLayouts.nameOf(layout)), WindowLayouts.line]));
            console.log("TEST load ok: true");
            Qt.quit();
        }
    }
}
'''


class FixtureSourcesHarness(ShellHarnessTest):
    SHELL = HARNESS
    SAMPLE = None
    CONFIG = {'bar': {'weather': {'enable': True, 'enableGPS': False, 'city': 'Paris'}}}

    def install_services(self):
        super().install_services()
        # Every real service but the two that can't run offscreen (the idle inhibitor's window, and UPower's battery,
        # which could suspend this machine), the keyring's own included: its stand-in is secret-tool's
        services = self.config / 'services'
        shutil.copytree(SOURCE / 'services', services, dirs_exist_ok=True,
                        ignore=shutil.ignore_patterns('IdleInhibit.qml', 'Battery.qml'))

    def run_once(self):
        self.server = JsonServer(lambda *_: (404, {}))
        self.addCleanup(self.server.close)
        url = self.server.url
        bin_dir = self.home / 'bin'
        bin_dir.mkdir()
        log = self.home / 'calls.log'
        log.touch()
        for name in SOURCES + DEVICES:
            (bin_dir / name).write_text(STAND_IN.replace('LOG', str(log)))
            (bin_dir / name).chmod(0o755)
        folder = self.home / 'config/illogical-impulse'
        fork = json.loads((folder / 'fork.json').read_text())
        fork['bar'].update({
            'agents': {'enable': True}, 'bitwarden': {'enable': True}, 'github': {'enable': True},
            'googleCalendar': {'enable': True, 'calendarId': 'someone@example.com'},
            'downloads': {'enable': True, 'sonarrUrl': url, 'radarrUrl': url, 'decypharrUrl': url},
            'jellyfin': {'enable': True, 'url': url, 'seerrUrl': url},
            'homeserver': {'enable': True, 'statusUrl': url, 'beszelUrl': url, 'ntfyUrl': url, 'ntfyTopics': ['home'],
                           'siteStatusUrl': url, 'backrestUrl': url},
            'homeAssistant': {'enable': True, 'url': url},
            'dj': {'enable': True, 'folder': str(self.home), 'setsFolder': str(self.home)},
        })
        fork['homeAssistant'] = {'sections': [{'title': 'Room', 'entities': ['light.desk', 'sensor.air_temperature']}]}
        fork['library'] = {'read': True, 'music': True, 'photos': True, 'documents': True, 'kavitaUrl': url, 'navidromeUrl': url,
                           'immichUrl': url, 'paperlessUrl': url}
        fork['todo'] = {'vikunja': {'enable': True, 'baseUrl': url}}
        (folder / 'fork.json').write_text(json.dumps(fork))
        environ = {'PATH': f'{bin_dir}:{os.environ["PATH"]}', 'http_proxy': url, 'https_proxy': url,
                   'HTTP_PROXY': url, 'HTTPS_PROXY': url, 'no_proxy': '', 'NO_PROXY': '',
                   'DBUS_SESSION_BUS_ADDRESS': 'unix:path=/nonexistent', 'QS_FIXTURE': self.SAMPLE or ''}
        with mock.patch.dict(os.environ, environ):
            self.values = self.run_harness()
        self.calls = log.read_text().splitlines()
        self.requests = [f'{method} {path}' for method, path, *_ in self.server.requests]

    def called(self):
        return sorted({line.split()[0] for line in self.calls} - set(DEVICES))


class FixtureReachesNothingTest(FixtureSourcesHarness):
    SAMPLE = 'demo'

    def test_no_service_calls_a_real_source(self):
        self.assertEqual([line for line in self.calls if line.split()[0] not in DEVICES], [])

    def test_no_request_reaches_the_network(self):
        self.assertEqual(self.requests, [])

    def test_the_fixture_names_its_own_user(self):
        self.assertFalse(self.values['user'].startswith(os.environ.get('USER', '-') + ' '), self.values['user'])


class DemoContentTest(FixtureSourcesHarness):
    SAMPLE = 'demo'

    def test_every_cover_the_demo_names_is_a_file(self):
        covers = json.loads(self.values['covers'])
        self.assertTrue(covers)
        # Each is a file of the shell's own, looked for in the source as the harness's copy is gone by now
        missing = [cover for cover in covers if not cover.startswith('file://') or '/quickshell/ii/' not in cover
                   or not (SOURCE / cover.split('/quickshell/ii/', 1)[1]).is_file()]
        self.assertEqual(missing, [])

    def test_documents_has_the_demos_inbox_and_latest(self):
        state, waiting, waiting_count, latest, count, whole = json.loads(self.values['documents'])
        self.assertEqual((state, waiting, waiting_count), ('ok', 3, 3))
        self.assertTrue(0 < latest < count, 'a page of more than it shows')
        self.assertEqual(whole, waiting + latest, 'each with a title and its page in Paperless')

    def test_super_o_has_the_demos_layouts(self):
        names, line = json.loads(self.values['layouts'])
        self.assertEqual(names, ['Work', 'Film', 'Halves', 'Monitor', 'garden'])
        self.assertEqual(line, 'Your editor will move here. Your browser and a terminal will open. The other 2 windows go to workspace 4.')

    def test_the_music_tab_has_the_demo_library(self):
        songs, playlists, favourites = json.loads(self.values['music'])
        self.assertGreater(songs, 0)
        self.assertGreater(playlists, 0)
        self.assertGreater(favourites, 0)

    def test_the_demo_albums_have_years_genres_and_some_liked_one_on_two_discs(self):
        albums, liked, tagged, two_discs, all_numbered, albumless, unknown = json.loads(self.values['albums'])
        self.assertEqual(tagged, albums, 'each with a year and a genre')
        self.assertTrue(0 < liked < albums, "some liked and not all, so Albums' Liked and All differ")
        self.assertEqual(two_discs, 1)
        self.assertTrue(all_numbered, 'every song has its track number')

    def test_the_demo_singles_with_no_album_are_songs_and_no_album(self):
        albums, *_, albumless, unknown = json.loads(self.values['albums'])
        self.assertEqual(albums, 6, "Navidrome's [Unknown Album] entries are left out of the albums")
        self.assertEqual([albumless, unknown], [4, 4], 'their songs stay in Songs, and All counts them')

    def test_adding_to_a_playlist_says_what_it_added(self):
        # song-0-0 is in Morning focus already, so one is added, one is skipped and Undo has the five it had
        text, detail, previous, no_cover = json.loads(self.values['change'])
        self.assertIn('Morning focus', text)
        self.assertNotIn('undefined', text + detail)
        self.assertIn('1', text)
        self.assertIn('1', detail)
        self.assertEqual(previous, 5)
        self.assertEqual(no_cover, '')  # A playlist with no cover of its own gets none, not an album's


class WithoutTheFixtureTest(FixtureSourcesHarness):
    # What each gate holds back, one per source, so an empty list above means the services were held back, not that
    # the stand-ins went unseen. (Not seen here, so not proven by this test: Homeserver's machine stream, Home
    # Assistant's history, Bitwarden's sync and Google Calendar, which need more than a fetch to start.)
    EXPECTED = ('secret-tool lookup', 'gh api user', 'gh api graphql', 'bw status', 'clipboard/clipboard.py', 'hyprlayout.py layouts', 'whoami',
                'checkupdates', 'yay -Qua', 'open-meteo.com', 'agents/pc-agents.py',
                'homeserver.py alerts', 'homeserver.py backrest', 'homeserver.py downloads', 'homeserver.py ha ',
                'homeserver.py ha-still', 'homeserver.py ha-stream', 'homeserver.py jellyfin', 'homeserver.py site',
                'homeserver.py status', 'library.py photos', 'library.py read', 'library.py search', 'library.py sets', 'library.py shelves',
                'library.py watch', 'music/dj.py', 'djpull.py status', 'music/navidrome.py', 'vikunja.py serve')

    def test_each_service_does_call_its_source(self):
        missing = [source for source in self.EXPECTED if not any(source in line for line in self.calls)]
        self.assertEqual(missing, [], '\n'.join(self.calls))


if __name__ == '__main__':
    unittest.main()
