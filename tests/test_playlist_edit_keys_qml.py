#!/usr/bin/env python3
"""Editing a playlist in the Music tab from the keys (sidebarLeft/music/PlaylistsPage) in isolated, offscreen Quickshell,
over a made-up playlist with no helper: the arrows go from song to song, Ctrl with one moves the song, which keeps the
focus and its ring, and each says its place to a screen reader; behind another page the keys change nothing. Real keys throughout. And, over a
stand-in helper, a save answered once another playlist is being edited, which leaves that editor as it is.

Run with: python3 tests/run.py playlist_edit_keys
"""
import json
import shutil
import unittest

from shell_harness import ShellHarnessTest, SOURCE

HARNESS = '''//@ pragma UseQApplication
//@ pragma Env QT_QUICK_CONTROLS_STYLE=Basic
import qs
import qs.services
import qs.modules.common
import qs.modules.common.functions
import qs.modules.ii.sidebarLeft.music
import QtQuick
import QtTest
import Quickshell

ShellRoot {
    id: harness
    property var seen: ({})
    readonly property int songs: 30 // More than the list shows at once
    TestCase { id: keys; when: false }
    FloatingWindow {
        implicitWidth: 440
        implicitHeight: 700
        Loader {
            id: page
            anchors.fill: parent
            active: false
            sourceComponent: MusicTab {}
        }
    }
    function named(name) {
        const find = item => item.objectName === name ? item : item.children.map(find).find(found => found) ?? null;
        return find(page.item);
    }
    function focused() { return page.Window.activeFocusItem; }
    // The song with the focus, whether its ring shows and all of it is in view, what a screen reader is told, and the first songs in order
    function note(key) {
        const row = KeyNav.listOf(harness.focused())?.row ?? null;
        const list = row?.ListView.view ?? null;
        const top = row ? row.mapToItem(list, 0, 0).y : 0;
        harness.seen[key] = { song: row?.label ?? "", onRow: !!row && harness.focused() === row.plate, ring: !!harness.focused()?.focusRing?.shown,
            inView: !!row && top >= 0 && top + row.height <= list.height, said: harness.focused()?.Accessible.name ?? "",
            order: harness.named("page-playlists").draftIds().slice(0, 4), last: harness.named("page-playlists").draftIds().slice(-4),
            places: list ? [0, 1, 2, 3].map(at => list.itemAtIndex(at)).filter(row => row).map(row => [row.label, Math.round(row.y - list.originY)]) : [] };
    }
    function press(key, modifiers, times) {
        for (let n = 0; n < (times ?? 1); n++)
            keys.keyClick(key, modifiers ?? Qt.NoModifier);
    }
    function onSecondSong() {
        KeyNav.focus(harness.named("editPlaylist"));
        for (let n = 0; n < 12 && !KeyNav.listOf(harness.focused()); n++)
            harness.press(Qt.Key_Tab);
        harness.press(Qt.Key_Down);
    }
    // The keys that move a song and take it out, one at a time, on a page in the editor's place
    function pressHidden(key) {
        const page = harness.named("page-playlists"), songs = () => page.draftIds().join();
        const changed = [];
        const shown = page.visible;
        for (const [name, code, modifiers] of [["Ctrl+Down", Qt.Key_Down, Qt.ControlModifier], ["Space", Qt.Key_Space], ["Enter", Qt.Key_Return]]) {
            const was = songs();
            harness.press(code, modifiers);
            if (songs() !== was)
                changed.push(name);
        }
        harness.seen["hidden, " + key] = { shown: shown, editing: page.editing, changed: changed };
    }
    readonly property var steps: [
        () => {
            Music.state = "ok";
            Music.playlists = [{ id: "mine", name: "Warm-up", songCount: harness.songs, duration: 900, readonly: false }];
            Music.section = "playlists";
            LeftSidebar.open("music");
            page.active = true;
        },
        () => Music.playlist = { id: "mine", name: "Warm-up", readonly: false, songs: Array.from({ length: harness.songs }, (_, n) =>
            ({ id: "s" + (n + 1), title: "Track " + (n + 1), artist: "Orla", artistId: "Orla", album: "A", albumId: "al1", duration: 300, bpm: 0, cover: "" })) },
        () => {
            KeyNav.focus(harness.named("editPlaylist"));
            harness.press(Qt.Key_Return);
        },
        () => {
            for (let n = 0; n < 12 && !KeyNav.listOf(harness.focused()); n++)
                harness.press(Qt.Key_Tab);
        },
        () => { harness.note("tab"); harness.press(Qt.Key_Down); harness.note("down"); },
        () => { harness.press(Qt.Key_Down, Qt.ControlModifier); harness.note("moved down"); },
        () => { harness.press(Qt.Key_Up, Qt.ControlModifier, 5); harness.note("moved to the top and on"); },
        () => { harness.press(Qt.Key_Down); harness.note("the arrows go on"); },
        () => { harness.press(Qt.Key_Return); harness.press(Qt.Key_Space); harness.note("enter"); },
        () => { harness.press(Qt.Key_Down, Qt.ControlModifier, harness.songs + 5); harness.note("moved to the end and on"); },
        () => { harness.press(Qt.Key_Up, Qt.ControlModifier); harness.note("back one"); },
        () => { harness.press(Qt.Key_Right); harness.press(Qt.Key_Up, Qt.ControlModifier); harness.note("from its button"); },
        () => { harness.press(Qt.Key_Home); harness.note("home"); harness.press(Qt.Key_Right); harness.press(Qt.Key_Return); },
        () => {
            harness.note("taken out");
            harness.press(Qt.Key_Right);
        },
        () => page.item.upNextOpen = true, // As the mouse's Forward button does: nothing else takes the focus
        () => harness.pressHidden("on its button"),
        () => page.item.upNextOpen = false,
        () => harness.onSecondSong(),
        () => page.item.upNextOpen = true,
        () => harness.pressHidden("on a song"),
        () => page.item.upNextOpen = false,
        () => { harness.onSecondSong(); harness.press(Qt.Key_Right); },
        () => page.visible = false, // As when the sidebar goes to another tab
        () => harness.pressHidden("in another tab"),
        () => {
            console.log("TEST seen: " + JSON.stringify(harness.seen));
            console.log("TEST load ok: true");
            Qt.quit();
        }
    ]
    StepTimer {
        property int step: 0
        interval: 400
        running: Config.ready
        onFired: harness.steps[step++]()
    }
}
'''


class PlaylistEditKeysTest(ShellHarnessTest):
    SHELL = HARNESS

    def install_services(self):
        super().install_services()
        shutil.copytree(SOURCE / 'services', self.config / 'services', dirs_exist_ok=True,
                        ignore=shutil.ignore_patterns('IdleInhibit.qml', 'KeyringStorage.qml', 'Translation.qml'))

    def run_once(self):
        self.seen = json.loads(self.run_harness()['seen'])

    def assert_on(self, key, song):
        seen = self.seen[key]
        self.assertEqual((seen['song'], seen['onRow'], seen['ring'], seen['inView']), (song, True, True, True), (key, seen))

    def test_tab_stops_at_the_first_song_and_the_arrows_go_from_one_to_the_next(self):
        self.assert_on('tab', 'Track 1')
        self.assert_on('down', 'Track 2')
        self.assertEqual(self.seen['down']['order'], ['s1', 's2', 's3', 's4'])

    def test_ctrl_and_an_arrow_move_the_song_and_the_focus_stays_on_it(self):
        self.assert_on('moved down', 'Track 2')
        self.assertEqual(self.seen['moved down']['order'], ['s1', 's3', 's2', 's4'])
        self.assert_on('moved to the top and on', 'Track 2')
        self.assertEqual(self.seen['moved to the top and on']['order'], ['s2', 's1', 's3', 's4'])
        self.assert_on('the arrows go on', 'Track 1')

    def test_a_move_from_the_keys_is_there_at_once(self):
        labels, at = zip(*self.seen['moved down']['places'])
        self.assertEqual(labels, ('Track 1', 'Track 3', 'Track 2', 'Track 4'))
        self.assertEqual(len({below - above for above, below in zip(at, at[1:])}), 1, f'as the key is pressed, each in its place: {at}')

    def test_a_song_moved_past_what_shows_is_followed_to_the_end(self):
        self.assert_on('moved to the end and on', 'Track 1')
        self.assertEqual(self.seen['moved to the end and on']['said'], 'Track 1, Orla, 30 of 30')
        self.assert_on('back one', 'Track 1')
        self.assertEqual(self.seen['back one']['said'], 'Track 1, Orla, 29 of 30')

    def test_a_screen_reader_is_told_each_songs_place(self):
        self.assertEqual([self.seen[key]['said'] for key in ('tab', 'down', 'moved down')],
                         ['Track 1, Orla, 1 of 30', 'Track 2, Orla, 2 of 30', 'Track 2, Orla, 3 of 30'])

    def test_enter_does_nothing_to_a_song(self):
        self.assertEqual(self.seen['enter'], self.seen['the arrows go on'])

    def test_its_button_moves_it_too_and_keeps_the_focus(self):
        seen = self.seen['from its button']
        self.assertEqual((seen['song'], seen['onRow'], seen['ring']), ('Track 1', False, True), seen)
        self.assertEqual(seen['last'], ['s28', 's1', 's29', 's30'], 'one up from the place before the last')

    def test_a_song_taken_out_leaves_the_focus_on_the_next(self):
        self.assert_on('home', 'Track 2')
        self.assert_on('taken out', 'Track 3')

    def test_the_keys_change_nothing_in_an_editor_behind_another_page(self):
        for key in ('hidden, on its button', 'hidden, on a song', 'hidden, in another tab'):
            self.assertEqual(self.seen[key], {'shown': False, 'editing': True, 'changed': []}, key)


SAVE_HARNESS = '''//@ pragma UseQApplication
//@ pragma Env QT_QUICK_CONTROLS_STYLE=Basic
import qs.services
import qs.modules.common
import qs.modules.ii.sidebarLeft.music
import QtQuick
import Quickshell

ShellRoot {
    id: harness
    property var seen: ({})
    property int step: 0
    FloatingWindow {
        implicitWidth: 440
        implicitHeight: 700
        PlaylistsPage { id: page; anchors.fill: parent }
    }
    function note(key) { harness.seen[key] = [Music.playlist?.id ?? "", page.editing, page.draftIds()]; }
    // Its answer has come: the list, read again then, has the name the server gives it (SAVE_HELPER)
    function saved(id) { return Music.playlists.find(found => found.id === id).name === "As saved"; }
    // What each step waits for, and does. A save is answered 1 s later, so the next steps come before its answer
    readonly property var steps: [
        [() => true, () => Music.load()],
        [() => Music.playlists.length === 2, () => Music.openPlaylist("a")],
        [() => !!Music.playlist?.songs, () => { page.startEditing(); page.finishEditing(); Music.openPlaylist("b"); }],
        [() => !!Music.playlist?.songs, () => { page.startEditing(); harness.note("editing"); }],
        [() => harness.saved("a"), () => { harness.note("answered"); Music.openPlaylist("b"); }],
        [() => !!Music.playlist?.songs, () => { page.startEditing(); page.finishEditing(); }],
        [() => harness.saved("b"), () => { harness.note("its own answer"); harness.seen.name = Music.playlist.name; Music.createPlaylist("New one"); }],
        [() => Music.playlist?.id === "c", () => {
            harness.note("created");
            console.log("TEST seen: " + JSON.stringify(harness.seen));
            console.log("TEST load ok: true");
            Qt.quit();
        }]
    ]
    StepTimer {
        interval: 50
        running: Config.ready
        onFired: {
            const [until, then] = harness.steps[harness.step];
            if (until()) {
                harness.step++;
                then();
            }
        }
    }
}
'''

SAVE_HELPER = '''#!/usr/bin/env python3
import json, sys, threading
if __name__ != '__main__':  # djpull.py reads it too
    raise ImportError
names = {'a': 'First', 'b': 'Second'}
def playlist(id):
    return {'id': id, 'name': names[id], 'songCount': 2, 'duration': 600, 'readonly': False}
def whole(id):
    return playlist(id) | {'songs': [{'id': f'{id}{n}', 'title': f'Track {n}', 'artist': 'Orla', 'duration': 300, 'format': 'mp3'} for n in (1, 2)]}
print(json.dumps({'id': 0, 'state': 'ok', 'error': '', 'proxy': ''}), flush=True)
for line in sys.stdin:
    ask = json.loads(line)
    answer = {'id': ask['id'], 'state': 'ok', 'error': ''}
    if ask['command'] == 'playlists':
        answer.update(playlists=[playlist(id) for id in names])
    elif ask['command'] == 'playlist':
        answer.update(playlist=whole(ask['playlistId']))
    elif ask['command'] == 'create':
        names['c'] = ask['name']
        answer.update(playlist=whole('c'))
    elif ask['command'] == 'save':
        def saved(answer=answer, id=ask['playlistId']):
            names[id] = 'As saved'
            print(json.dumps(answer | {'playlist': whole(id)}), flush=True)
        threading.Timer(1, saved).start()
        continue
    elif ask['command'] == 'starred':
        answer.update(songs=[])
    print(json.dumps(answer), flush=True)
'''


class LateSaveTest(ShellHarnessTest):
    """The answer to a save, which can come once another playlist is open: it takes the place of the one saved, and of no other."""
    SHELL = SAVE_HARNESS
    CONFIG = {'library': {'navidromeUrl': 'http://navidrome.invalid'}}
    TIMEOUT = 60

    def install_services(self):
        super().install_services()
        shutil.copytree(SOURCE / 'services', self.config / 'services', dirs_exist_ok=True,
                        ignore=shutil.ignore_patterns('IdleInhibit.qml', 'KeyringStorage.qml', 'Translation.qml'))

    def run_once(self):
        (self.config / 'scripts/music/navidrome.py').write_text(SAVE_HELPER)
        self.seen = json.loads(self.run_harness()['seen'])

    def test_the_answer_to_one_left_meanwhile_leaves_the_editor_open_as_it_is(self):
        self.assertEqual(self.seen['editing'], ['b', True, ['b1', 'b2']])
        self.assertEqual(self.seen['answered'], self.seen['editing'])

    def test_the_open_ones_own_answer_takes_its_place(self):
        self.assertEqual((self.seen['its own answer'][0], self.seen['name']), ('b', 'As saved'))

    def test_a_new_one_opens(self):
        self.assertEqual(self.seen['created'][0], 'c')


if __name__ == '__main__':
    unittest.main()
