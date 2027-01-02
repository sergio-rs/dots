#!/usr/bin/env python3
"""The player on show holds steady (MprisController, the island and the music card's CoverPlayer), in isolated,
offscreen Quickshell against fake MPRIS players on a bus of their own (tests/fake_mpris.py): a pause, a pause and
resume or the gap between two songs keeps the song's page, its player and its open card; the play button shows what
was clicked at once and goes back when the player doesn't follow; a click goes to the player on show. Skipped without
dbus-daemon or python-dbus.
Run with: python3 tests/run.py steady_player
"""
import json
import os
import shutil
import subprocess
import sys
import time
import unittest
from pathlib import Path
from unittest import mock

from bar_fakes import RESOURCE_USAGE, private_bus
from shell_harness import ShellHarnessTest, SOURCE
from test_live_island_qml import AGENDA

# STEPS: [name, wait (ms), what to do]. Each step's action runs, its state is logged at once as "<name> now", and
# again after the wait as "<name>", with every player, page and glyph shown on the way.
HARNESS = '''//@ pragma UseQApplication
//@ pragma Env QT_QUICK_CONTROLS_STYLE=Basic
import qs
import qs.services
import qs.modules.common
import qs.modules.ii.bar.island
import qs.modules.ii.bar.music
import qs.modules.ii.sidebarLeft.music
import QtQuick
import QtTest
import Quickshell
import Quickshell.Services.Mpris

ShellRoot {
    id: harness
    FloatingWindow {
        implicitWidth: 900
        implicitHeight: 400
        LiveIsland { id: island }
        CoverPlayer {
            id: card
            y: 60
            player: MprisController.activePlayer
        }
        SetsPage {
            id: sets
            x: 450
            width: 400
            height: 200
        }
        MusicBar { id: pill }
    }
    function find(item, name) {
        for (const child of item.children) {
            const found = child.objectName === name ? child : harness.find(child, name);
            if (found)
                return found;
        }
        return null;
    }
    TestCase {
        id: pointer
        when: false
    }
    function click() {
        pointer.mouseClick(harness.playButton);
    }
    readonly property Item playButton: harness.find(card, "playButton")
    readonly property Item setButton: harness.find(sets, "setSplit")
    readonly property Item musicCard: island.children.find(child => child.hoverTarget !== undefined && child.name === "music")
    function named(name) {
        return Mpris.players.values.find(player => player.dbusName === "org.mpris.MediaPlayer2." + name) ?? null;
    }
    readonly property string player: MprisController.activePlayer?.dbusName?.replace("org.mpris.MediaPlayer2.", "") ?? "none"
    readonly property string glyph: harness.playButton?.contentItem.text ?? ""
    readonly property string icon: harness.find(island, "island:paused")?.visible ? "pause" : harness.find(island, "island:icon")?.icon ?? "" // Its paused mark, over the icon
    readonly property bool open: card.open // The player, or else the row it is with nothing playing
    readonly property string title: (harness.open ? harness.find(card, "title")?.text : harness.find(card, "carryOn")?.label) ?? ""
    readonly property bool line: harness.find(island, "island:progress")?.visible ?? false
    property var seen: ({})
    function saw(what, value) {
        harness.seen[what] = (harness.seen[what] ?? []).concat([value]);
    }
    onPlayerChanged: harness.saw("players", harness.player)
    onGlyphChanged: harness.saw("glyphs", harness.glyph)
    onIconChanged: harness.saw("icons", harness.icon)
    onTitleChanged: harness.saw("titles", harness.title)
    onOpenChanged: harness.saw("opens", harness.open)
    onLineChanged: harness.saw("lines", harness.line)
    Connections {
        target: island
        function onShownKeyChanged() { harness.saw("pages", island.shownKey); }
    }
    function state() {
        return { player: harness.player, glyph: harness.glyph, icon: harness.icon, title: harness.title, line: harness.line,
            set: harness.setButton?.symbol ?? "", pill: harness.find(pill, "listenIcon").fill, page: island.shownKey,
            pinned: harness.musicCard.pinned, playing: Mpris.players.values.filter(player => player.isPlaying).map(player => player.dbusName.split(".").pop()).sort(),
            seen: harness.seen };
    }
    function hold(ms) { // How long a paused song is held, shortened
        if ("holdTime" in MprisController)
            MprisController["holdTime"] = ms;
    }
    readonly property var steps: [%(steps)s]
    property int step: -1
    StepTimer {
        interval: 700
        running: harness.step >= 0 || Config.ready && ForkConfig.ready && %(players)s.every(name => harness.named(name) !== null)
        onFired: {
            if (harness.step >= 0)
                console.log("TEST " + harness.steps[harness.step][0] + ": " + JSON.stringify(harness.state()));
            if (++harness.step === harness.steps.length) {
                console.log("TEST load ok: true");
                Qt.quit();
                return;
            }
            const [name, wait, act] = harness.steps[harness.step];
            harness.seen = {};
            act();
            console.log("TEST " + name + " now: " + JSON.stringify(harness.state()));
            interval = wait;
        }
    }
}
'''


@unittest.skipUnless(shutil.which('dbus-daemon'), 'dbus-daemon is required')
class SteadyPlayerHarness(ShellHarnessTest):
    PLAYERS = {}  # Bus name: (status, environment), in the order they come on the bus
    STEPS = ''

    @classmethod
    def setUpClass(cls):
        if not cls.PLAYERS:
            raise unittest.SkipTest('the harness alone')
        cls.SHELL = HARNESS % {'steps': cls.STEPS, 'players': json.dumps(list(cls.PLAYERS))}
        super().setUpClass()

    def install_services(self):
        super().install_services()
        services = self.config / 'services'
        shutil.copytree(SOURCE / 'services', services, dirs_exist_ok=True,
                        ignore=shutil.ignore_patterns('IdleInhibit.qml', 'KeyringStorage.qml', 'Translation.qml'))
        (services / 'Agenda.qml').write_text(AGENDA)
        (services / 'ResourceUsage.qml').write_text(RESOURCE_USAGE)

    def run_once(self):
        try:
            import dbus  # noqa: F401
            import gi  # noqa: F401
        except ImportError:
            self.skipTest('python-dbus and PyGObject are required for the fake players')
        # A stand-in card that opens while it's pinned and closes when told, as the real one (a window) does
        self.stub_bar_popups(up=False)
        stub = self.config / 'modules/ii/bar/PopupFrame.qml'
        text = stub.read_text()
        for old, new in (('property bool active: false', 'property bool active: root.pinned'),
                         ('function forceClose(now) {}', 'function forceClose(now) { root.pinned = false; }')):
            self.assertIn(old, text)
            text = text.replace(old, new)
        stub.write_text(text)
        tools = self.home / 'bin'  # Music's mpv, which plays a set, stood in for by one that plays nothing
        tools.mkdir()
        (tools / 'mpv').write_text(f'#!/bin/sh\nexec {sys.executable} {Path(__file__).parent / "fake_mpv.py"} "$@"\n')
        (tools / 'mpv').chmod(0o755)
        self.enterContext(mock.patch.dict(os.environ, {'PATH': f'{tools}:{os.environ["PATH"]}'}))
        bus, address = private_bus(self.scratch)
        self.addCleanup(bus.kill)
        self.enterContext(mock.patch.dict(os.environ, {'DBUS_SESSION_BUS_ADDRESS': address}))
        time.sleep(0.5)
        for name, (status, env) in self.PLAYERS.items():
            player = subprocess.Popen([sys.executable, str(Path(__file__).parent / 'fake_mpris.py'), '', status],
                                      env=dict(os.environ, FAKE_MPRIS_NAME=name, **env))
            self.addCleanup(player.kill)
            time.sleep(0.4)
        time.sleep(1)
        self.values = self.run_harness()

    def value(self, key):
        return json.loads(self.values[key])

    def assert_state(self, key, **expected):
        state = self.value(key)
        self.assertEqual({name: state[name] for name in expected}, expected, state)
        return state


class PausedSongTest(SteadyPlayerHarness):
    """One player, which stops for a moment, with no song, between two."""
    PLAYERS = {'music': ('Playing', {'FAKE_MPRIS_TITLE': 'Slow Tide', 'FAKE_MPRIS_SONG_GAP': '400'})}
    STEPS = '''
        ["start", 600, () => harness.musicCard.togglePin()],
        ["paused", 600, () => harness.named("music").pause()],
        ["resumed", 600, () => harness.named("music").play()],
        ["next song", 1600, () => harness.named("music").next()],
        ["unpinned", 100, () => harness.musicCard.togglePin()],
        ["paused, card shut", 600, () => harness.named("music").pause()],
        ["resumed, card shut", 600, () => harness.named("music").play()],
        ["pinned, short hold", 200, () => { harness.hold(300); harness.musicCard.togglePin(); }],
        ["paused past the hold", 1200, () => harness.named("music").pause()],
        ["card shut past the hold", 1200, () => harness.musicCard.togglePin()],
        ["back", 600, () => { harness.hold(30000); harness.named("music").play(); }],
        ["pinned again", 200, () => harness.musicCard.togglePin()],
        ["paused again", 400, () => harness.named("music").pause()],
        ["quit", 800, () => harness.named("music").quit()],
    '''

    def test_a_pause_keeps_the_page_and_the_open_card_and_shows_it(self):
        self.assert_state('start', page='music', pinned=True, glyph='pause', icon='music_note')
        paused = self.assert_state('paused', page='music', pinned=True, glyph='play_arrow', icon='pause', title='Slow Tide')
        self.assertNotIn('pages', paused['seen'])
        resumed = self.assert_state('resumed', page='music', pinned=True, glyph='pause', icon='music_note')
        self.assertNotIn('pages', resumed['seen'])

    def test_with_its_card_shut_a_pause_keeps_the_page_too(self):
        for key in ('paused, card shut', 'resumed, card shut'):
            with self.subTest(key):
                self.assertNotIn('pages', self.assert_state(key, page='music', pinned=False)['seen'])

    def test_the_gap_between_two_songs_changes_only_the_song(self):
        after = self.assert_state('next song', page='music', pinned=True, title='Wait', glyph='pause', line=True)
        # Never folded to its row ("Nothing playing"), nor a paused look, nor the progress line going and coming back with the length
        self.assertEqual(after['seen'], {'titles': ['Wait']})

    def test_a_paused_song_is_held_while_its_card_is_open_and_let_go_after(self):
        self.assert_state('paused past the hold', page='music', pinned=True)
        self.assert_state('card shut past the hold', page='today')

    def test_a_player_that_quits_lets_go_at_once(self):
        self.assert_state('paused again', page='music', pinned=True)
        self.assert_state('quit', page='today', pinned=False, player='none')


class TwoPlayersTest(SteadyPlayerHarness):
    """The music, on show, and a video playing beside it."""
    PLAYERS = {'video': ('Playing', {'FAKE_MPRIS_TITLE': 'Harbour Walk'}), 'music': ('Playing', {'FAKE_MPRIS_TITLE': 'Slow Tide'})}
    STEPS = '''
        ["music off", 500, () => harness.named("music").pause()],
        ["start", 500, () => harness.named("music").play()],
        ["clicked", 700, () => harness.click()],
        ["clicked again", 700, () => harness.click()],
        ["pressed", 600, () => { pointer.mousePress(harness.playButton); harness.named("video").pause(); }],
        ["video starts", 600, () => harness.named("video").play()],
        ["let go", 700, () => pointer.mouseRelease(harness.playButton)],
        ["music starts", 600, () => harness.named("music").play()],
        ["held", 500, () => { harness.hold(1000); harness.named("music").pause(); }],
        ["hold over", 1200, () => {}],
    '''

    def test_pausing_shows_it_and_keeps_the_player_with_another_still_playing(self):
        self.assert_state('start', player='music', glyph='pause')
        self.assert_state('clicked now', player='music', glyph='play_arrow')
        clicked = self.assert_state('clicked', player='music', glyph='play_arrow', title='Slow Tide', page='music', playing=['video'])
        self.assertEqual(clicked['seen'], {'glyphs': ['play_arrow'], 'icons': ['pause']})

    def test_the_second_click_goes_to_the_same_player(self):
        self.assert_state('clicked again', player='music', glyph='pause', playing=['music', 'video'])

    def test_another_player_takes_over_when_it_starts(self):
        self.assert_state('video starts', player='video', title='Harbour Walk')

    def test_a_click_goes_to_the_player_on_show_as_the_press_began(self):
        self.assert_state('let go', player='video', glyph='pause', playing=['video'])

    def test_one_still_playing_takes_over_once_the_hold_ends(self):
        self.assert_state('held', player='music')
        self.assert_state('hold over', player='video', glyph='pause', page='music')


class LateAnswerTest(SteadyPlayerHarness):
    """A player that takes 600 ms to do what it's asked."""
    PLAYERS = {'music': ('Playing', {'FAKE_MPRIS_TITLE': 'Slow Tide', 'FAKE_MPRIS_ANSWER_AFTER': '600'})}
    STEPS = '''
        ["start", 300, () => {}],
        ["clicked", 1200, () => harness.click()],
        ["resumed", 1200, () => harness.click()],
        ["double click", 2500, () => { harness.click(); harness.click(); }],
        ["triple click", 2500, () => { harness.click(); harness.click(); harness.click(); }],
    '''

    def test_a_click_shows_at_once_and_once(self):
        self.assert_state('clicked now', glyph='play_arrow', playing=['music'])
        self.assertEqual(self.assert_state('clicked', glyph='play_arrow', icon='pause', playing=[])['seen']['glyphs'], ['play_arrow'])
        self.assert_state('resumed now', glyph='pause', playing=[])
        self.assertEqual(self.assert_state('resumed', glyph='pause', icon='music_note', playing=['music'])['seen']['glyphs'], ['pause'])

    def test_a_quick_second_click_undoes_the_first(self):
        self.assert_state('double click now', glyph='pause')
        twice = self.assert_state('double click', glyph='pause', playing=['music'])
        self.assertEqual(twice['seen']['glyphs'], ['play_arrow', 'pause'])

    def test_the_last_of_several_clicks_holds(self):
        self.assertEqual(self.assert_state('triple click', glyph='play_arrow', playing=[])['seen']['glyphs'],
                         ['play_arrow', 'pause', 'play_arrow'])


class NoAnswerTest(SteadyPlayerHarness):
    """A player that never does what it's asked."""
    PLAYERS = {'music': ('Playing', {'FAKE_MPRIS_TITLE': 'Slow Tide', 'FAKE_MPRIS_ANSWER_AFTER': '-1'})}
    STEPS = '''
        ["start", 300, () => {}],
        ["clicked", 2500, () => harness.click()],
    '''

    def test_the_button_goes_back_to_what_the_player_does(self):
        self.assert_state('clicked now', glyph='play_arrow')
        self.assertEqual(self.assert_state('clicked', glyph='pause', icon='music_note', playing=['music'])['seen']['glyphs'],
                         ['play_arrow', 'pause'])


class NotShownTest(SteadyPlayerHarness):
    """Two that are never on show, whatever they do: one on a file under media.hiddenPaths, and playerctld's copy of
    another player."""
    CONFIG = {'media': {'hiddenPaths': ['/data/private']}}
    PLAYERS = {'hidden': ('Playing', {'FAKE_MPRIS_TITLE': 'Hidden film', 'FAKE_MPRIS_URL': 'file:///data/private/film.mkv'}),
               'playerctld': ('Playing', {'FAKE_MPRIS_TITLE': 'Slow Tide'}), 'music': ('Paused', {'FAKE_MPRIS_TITLE': 'Slow Tide'})}
    STEPS = '''
        ["start", 500, () => {}],
        ["paused", 500, () => { harness.named("hidden").pause(); harness.named("playerctld").pause(); }],
        ["played", 500, () => { harness.named("hidden").play(); harness.named("playerctld").play(); }],
        ["music plays", 500, () => harness.named("music").play()],
        ["music quits", 500, () => harness.named("music").quit()],
    '''

    def test_neither_takes_the_place(self):
        for key in ('start', 'paused', 'played'):  # The one left is there, paused: on the card, not on the island
            with self.subTest(key):
                self.assertNotIn('players', self.assert_state(key, player='music', page='today', glyph='play_arrow')['seen'])
        self.assert_state('music plays', player='music', page='music')

    def test_neither_takes_the_place_of_one_that_quits(self):
        quits = self.assert_state('music quits', player='none', page='today', title='Nothing playing')
        self.assertEqual(quits['seen']['opens'], [False])


class SetBesideAVideoTest(SteadyPlayerHarness):
    """A recorded set the shell plays, and a video that takes the place on show: the set's own button is the set's."""
    PLAYERS = {'mpv': ('Playing', {'FAKE_MPRIS_TITLE': 'Evening set', 'FAKE_MPRIS_URL': 'file:///sets/evening.wav'}),
               'video': ('Paused', {'FAKE_MPRIS_TITLE': 'Harbour Walk'})}
    STEPS = '''
        ["set", 1200, () => {
            Music.sets = [{ name: "Evening set", path: "/sets/evening.wav", recorded: 0, seconds: 3600, tracks: [] }];
            Music.playSet(Music.sets[0], 0);
        }],
        ["video starts", 500, () => harness.named("video").play()],
        ["set paused", 500, () => harness.named("mpv").pause()],
        ["set clicked", 500, () => harness.setButton.clicked()],
        ["set on show", 500, () => MprisController.pick(harness.named("mpv"))],
        ["set clicked again", 500, () => harness.setButton.clicked()],
        ["both paused", 500, () => harness.named("video").pause()],
    '''

    def test_the_sets_button_is_about_the_set_not_the_player_on_show(self):
        self.assert_state('set', set='pause')
        self.assert_state('video starts', player='video', set='pause')
        self.assert_state('set paused', player='video', set='play_arrow', glyph='pause')

    def test_the_sets_button_plays_and_pauses_the_set(self):
        self.assertIn('mpv', self.assert_state('set clicked', set='pause')['playing'])
        self.assert_state('set clicked again now', set='play_arrow', glyph='play_arrow')  # On show: at once, as the card
        self.assert_state('set clicked again', set='play_arrow', playing=['video'])

    def test_the_pill_is_filled_while_any_plays(self):
        self.assert_state('set clicked again', pill=1)
        self.assert_state('both paused', pill=0)


if __name__ == '__main__':
    unittest.main()
