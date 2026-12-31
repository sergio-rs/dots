#!/usr/bin/env python3
"""The Music tab's playlist groups and marks (sidebarLeft/music/PlaylistGroups.qml, PlaylistsPage.qml, Music's
playlistsSeen) in isolated, offscreen Quickshell. Groups, over made-up playlists set on the service (no helper): a
name's last word is a draft mark when it is one or two characters with a letter in it; three or more playlists that
share what comes before it fold into one row, one named as that prefix leading them; digits alone, two playlists or a
longer last word never fold. The groups take their place in the list's three orders, their members by name; on the
page a group's row says how many playlists and songs it holds and when the latest changed, a tap unfolds it and another
folds it, and a tap on a member opens that playlist. Every row says how long ago its playlist changed, up to 13 days.
Marks, over a stand-in helper whose playlists another app changes: the first run marks nothing; one that came says New,
one with two songs more "2 new", one changed with as many Changed, and a group Changed while a member is; opening one
takes its mark away; what the shell itself writes is no news; a playlist gone is forgotten; what was seen is in the
isolated states.json and a second shell in the same home marks the same. The demo (QS_FIXTURE) shows a group and each
mark and never writes the state file. The look is for the renders.

Run with: python3 tests/run.py playlist_groups
"""
import json
import os
import shutil
import unittest
from unittest import mock

from shell_harness import ShellHarnessTest, SOURCE

HARNESS = '''//@ pragma UseQApplication
//@ pragma Env QT_QUICK_CONTROLS_STYLE=Basic
import qs
import qs.services
import qs.modules.common
import qs.modules.ii.sidebarLeft.music
import QtQuick
import QtTest
import Quickshell

ShellRoot {
    id: h
    function named(item, name) {
        const result = item.objectName === name ? [item] : [];
        for (const child of item.children)
            result.push(...h.named(child, name));
        return result;
    }
    function settle(item) {
        if (typeof item.forceLayout === "function")
            item.forceLayout();
        for (const child of item.children)
            h.settle(child);
    }
    // The playlists' rows top to bottom, each as [label, subtitle, the glyph at its end]; one going out is at index -1
    function listRows() {
        h.settle(page.item);
        const found = [];
        const walk = item => {
            if (item.modelData !== undefined && item.popupSegment === true && item.visible && item.index >= 0)
                found.push(item);
            for (const child of item.children)
                walk(child);
        };
        walk(h.named(page.item, "playlistList")[0]);
        return found.sort((a, b) => a.index - b.index);
    }
    function rows() {
        return h.listRows().map(row => [row.label, row.subtitle, row.chevron || "chevron_right"]);
    }
    function tags() { // Each row's label and the tag it shows, as a map (the shell's JavaScript has no Object.fromEntries)
        const tags = {};
        for (const row of h.listRows())
            tags[row.label] = row.tag;
        return tags;
    }
    function marked() { // Each row as [label, tag, when it changed]
        return h.listRows().map(row => [row.label, row.tag, row.subtitle.split(" · ").find(part => part.startsWith("changed")) ?? ""]);
    }
    function click(label) {
        const row = h.listRows().find(found => found.label === label);
        pointer.mouseClick(row, row.width / 2, row.height / 2, Qt.LeftButton);
    }
    function say(key, value) {
        console.log("TEST " + key + ": " + JSON.stringify(value));
    }
    // Noon, `days` calendar days ago here
    function daysAgo(days) {
        const now = new Date();
        return new Date(now.getFullYear(), now.getMonth(), now.getDate() - days, 12).toISOString();
    }
    function playlist(id, name, songs, days) {
        return { id, name, songCount: songs, duration: songs * 60, readonly: false, cover: "", changed: days === null ? "" : h.daysAgo(days) };
    }
    // A list of names as the list's rows below Liked songs by name, a group as [its name, its members' names]
    function grouped(names) {
        return PlaylistGroups.rows(names.map((name, i) => h.playlist("p" + i, name, 1, 0)), "name", {})
            .map(row => row.group ? [row.name, row.members.map(member => member.name)] : row.name);
    }
    function shown(order, open) {
        return PlaylistGroups.rows(h.listed, order, open).map(row => row.name);
    }
    readonly property var listed: [h.playlist("p-peak", "Peak", 40, 5), h.playlist("p-c", "Set 143 C", 9, 8), h.playlist("p-closing", "Closing", 5, 0),
        h.playlist("p-mix10", "Mix 10", 35, 14), h.playlist("p-b", "Set 143 B", 12, 3), h.playlist("p-mix2", "Mix 2", 20, 13),
        h.playlist("p-a", "Set 143 A", 10, 1), h.playlist("p-undated", "Undated", 1, null)]

    TestCase { id: pointer; when: false }
    FloatingWindow {
        implicitWidth: 640
        implicitHeight: 1100
        Loader {
            id: page
            anchors.fill: parent
            active: false
            sourceComponent: MusicTab {}
        }
    }

    property int step: 0
    readonly property var steps: [
STEPS
    ]
    StepTimer {
        interval: 500
        running: Config.ready
        onFired: if (h.steps[h.step]() !== false) h.step++ // A step that returns false waits for the helper's answer
    }
}
'''

GROUP_STEPS = '''
        () => {
            h.say("marks", ["Set 143 A", "Set 143 - A", "Set 143 – b", "Set 143: v2", "Set 143 B2", "Warm up", "Set 143", "Set 143 10",
                "Set 143 (2)", "Set 143 mix", "Mix", "- A", "A"].map(name => [name, PlaylistGroups.prefix(name)]));
            h.say("groups", [
                ["Set 141", "Set 142", "Set 143"],
                ["Mix 1", "Mix 2", "Mix 3"],
                ["Live A", "Live B"],
                ["Live A", "Live C", "Live B"],
                ["Edit v2", "Edit v1", "edit V3"],
                ["Set 143 - A", "set 143 c", "Set 143 – B"],
                ["Set 143 A", "Set 143", "Set 143 B"],
                ["Set 143", "Set 143 A"],
                ["Tour A", "Tour B x", "Tour B", "Tour C", "Tour B y"],
                ["Day one", "Day two", "Day six"],
                ["Warm up", "Closing", "Peak time"]
            ].map(names => h.grouped(names)));
            h.say("orders", [h.shown("recent", {}), h.shown("name", {}), h.shown("size", {}), h.shown("size", { "set 143": true })]);
            Music.state = "ok";
            Music.starred.succeed([]); // Read, and none
            Music.playlists = h.listed;
            Music.section = "playlists";
            LeftSidebar.open("music");
            page.active = true;
        },
        () => {
            h.say("at rest", h.rows());
            h.click("Set 143");
        },
        () => {
            h.say("unfolded", h.rows());
            h.named(page.item, "order-size")[0].clicked();
        },
        () => {
            h.say("unfolded by size", h.rows().map(row => row[0]));
            h.click("Set 143");
        },
        () => {
            h.say("folded", h.rows().map(row => [row[0], row[2]]));
            h.click("Set 143");
        },
        () => {
            h.click("Set 143 B");
        },
        () => {
            h.say("member opened", Music.playlist?.id ?? null);
            console.log("TEST load ok: true");
            Qt.quit();
        }
'''


MARK_STEPS = """
        () => {
            Music.section = "playlists";
            LeftSidebar.open("music");
            page.active = true;
        },
        () => {
            if (!Music.seenSome)
                return false;
            h.say("first run", [Music.state, h.tags(), Object.keys(Music.playlistsSeen).sort()]);
            // Another app changes the server: Bravo gains two songs, Charlie and Set 9 B change with as many, Delta comes
            Music.ask("test-set", { playlists: CHANGED }, () => Music.refreshPlaylists());
        },
        () => {
            if (!Music.playlists.some(playlist => playlist.id === "p7"))
                return false;
            h.say("changed elsewhere", h.tags());
            h.click("Set 9");
        },
        () => {
            h.say("group open", h.tags());
            h.click("Bravo");
            h.say("opened", [Music.playlist?.id ?? null, Music.playlistMark(Music.playlists.find(found => found.id === "p2"))]);
            Music.closePlaylist();
        },
        () => {
            h.click("Set 9 B");
            Music.closePlaylist();
        },
        () => {
            h.say("both opened", h.tags());
            Music.addToPlaylist("p1", ["a9"]); // Alpha, not open
        },
        () => {
            if (Music.playlists.find(playlist => playlist.id === "p1").songCount !== 4)
                return false;
            h.say("added here", [h.listRows().find(row => row.label === "Alpha").subtitle, h.tags()["Alpha"]]);
            Music.undo();
        },
        () => {
            if (Music.playlists.find(playlist => playlist.id === "p1").songCount !== 3)
                return false;
            h.say("undone here", [h.listRows().find(row => row.label === "Alpha").subtitle, h.tags()["Alpha"]]);
            Music.addToPlaylist("p3", ["c9"]); // Charlie, changed elsewhere and never opened
        },
        () => {
            if (Music.playlists.find(playlist => playlist.id === "p3").songCount !== 3)
                return false;
            h.say("added to unseen", h.tags()["Charlie"]);
            Music.createPlaylist("Echo", []);
        },
        () => {
            if (!Music.playlists.some(playlist => playlist.id === "made"))
                return false;
            Music.closePlaylist();
            h.say("made here", h.tags()["Echo"] ?? null);
            Music.ask("test-drop", { playlistId: "p3" }, () => Music.refreshPlaylists()); // Charlie deleted elsewhere
        },
        () => {
            if (Music.playlists.some(playlist => playlist.id === "p3"))
                return false;
            h.say("seen", Object.keys(Music.playlistsSeen).sort());
        },
        () => {
            console.log("TEST load ok: true");
            Qt.quit();
        }
"""

AGAIN_STEPS = """
        () => {
            Music.section = "playlists";
            LeftSidebar.open("music");
            page.active = true;
        },
        () => {
            if (!Music.seenSome || Music.playlists.length === 0)
                return false;
            h.say("after a restart", h.tags());
            console.log("TEST load ok: true");
            Qt.quit();
        }
"""

DEMO_STEPS = """
        () => {
            Fixture.start();
            Music.section = "playlists";
            LeftSidebar.open("music");
            page.active = true;
        },
        () => {
            if (Music.playlists.length === 0 || !Persistent.ready)
                return false;
            h.say("demo", h.marked());
            h.click("Set 143");
        },
        () => {
            h.say("demo open", h.marked());
            h.click("Late night techno");
            h.say("demo opened", Music.playlistMark(Music.playlists.find(playlist => playlist.id === "late")));
            Music.closePlaylist();
        },
        () => {
        },
        () => {
            console.log("TEST load ok: true");
            Qt.quit();
        }
"""

FIRST = '2026-12-01T10:00:00Z'
LATER = '2026-12-10T10:00:00Z'


def playlist(pid, name, songs, changed=FIRST):
    return {'id': pid, 'name': name, 'songs': songs, 'changed': changed}


SERVER = [playlist('p1', 'Alpha', ['a1', 'a2', 'a3']), playlist('p2', 'Bravo', ['b1', 'b2', 'b3', 'b4']),
          playlist('p3', 'Charlie', ['c1', 'c2']), playlist('p4', 'Set 9 A', ['d1']), playlist('p5', 'Set 9 B', ['e1', 'e2']),
          playlist('p6', 'Set 9 C', ['f1'])]
CHANGED = [SERVER[0], playlist('p2', 'Bravo', ['b1', 'b2', 'b3', 'b4', 'b5', 'b6'], LATER), playlist('p3', 'Charlie', ['c1', 'x1'], LATER),
           SERVER[3], playlist('p5', 'Set 9 B', ['e1', 'x2'], LATER), SERVER[5], playlist('p7', 'Delta', ['g1'], LATER)]

# The helper's protocol (scripts/music/navidrome.py) over playlists kept in a file, so a second shell finds the server
# as the first left it; a write changes the playlist's date, as Navidrome's does. `test-set` and `test-drop` are the
# harness's own: the server as another app left it.
HELPER = """#!/usr/bin/env python3
import json, sys
from datetime import datetime, timezone
from pathlib import Path
store = Path(%r)
def listed(p):
    return {'id': p['id'], 'name': p['name'], 'songCount': len(p['songs']), 'duration': 60 * len(p['songs']), 'readonly': False,
            'cover': '', 'changed': p['changed']}
def whole(p):
    return dict(listed(p), songs=[{'id': song, 'title': song} for song in p['songs']])
print(json.dumps({'id': 0, 'state': 'ok', 'error': '', 'proxy': 'http://127.0.0.1:9'}), flush=True)
for line in sys.stdin:
    ask = json.loads(line)
    lists = json.loads(store.read_text())
    found = next((p for p in lists if p['id'] == ask.get('playlistId')), None)
    written = datetime.now(timezone.utc).isoformat(timespec='milliseconds').replace('+00:00', 'Z')
    answer = {'id': ask['id'], 'state': 'ok', 'error': ''}
    command = ask['command']
    if command == 'library':
        answer.update(songs=[], albums=[], artists=[])
    elif command == 'starred':
        answer['songs'] = []
    elif command == 'playlists':
        answer['playlists'] = [listed(p) for p in lists]
    elif command == 'playlist':
        answer['playlist'] = whole(found)
    elif command == 'test-set':
        lists = ask['playlists']
    elif command == 'test-drop':
        lists = [p for p in lists if p['id'] != ask['playlistId']]
    elif command == 'create':
        made = {'id': 'made', 'name': ask['name'], 'songs': ask['songs'], 'changed': written}
        lists.append(made)
        answer['playlist'] = whole(made)
    elif command == 'add':
        previous = list(found['songs'])
        found['songs'] = previous + [song for song in ask['songs'] if song not in previous]
        found['changed'] = written
        answer.update(playlist=whole(found), added=len(found['songs']) - len(previous), skipped=0, previous=previous)
    elif command == 'save':
        found['songs'] = ask['songs']
        found['changed'] = written
        answer['playlist'] = whole(found)
    store.write_text(json.dumps(lists))
    print(json.dumps(answer), flush=True)
"""


class PlaylistHarness(ShellHarnessTest):
    def install_services(self):
        super().install_services()
        shutil.copytree(SOURCE / 'services', self.config / 'services', dirs_exist_ok=True,
                        ignore=shutil.ignore_patterns('IdleInhibit.qml', 'KeyringStorage.qml', 'Translation.qml'))

    def seen(self, key):
        return json.loads(self.values[key])


class PlaylistGroupsTest(PlaylistHarness):
    SHELL = HARNESS.replace('STEPS', GROUP_STEPS)

    def run_once(self):
        self.values = self.run_harness()

    def test_a_last_word_of_one_or_two_characters_with_a_letter_is_a_draft_mark(self):
        self.assertEqual(dict(self.seen('marks')), {
            'Set 143 A': 'Set 143', 'Set 143 - A': 'Set 143', 'Set 143 – b': 'Set 143', 'Set 143: v2': 'Set 143',
            'Set 143 B2': 'Set 143', 'Warm up': 'Warm',
            'Set 143': '', 'Set 143 10': '', 'Set 143 (2)': '', 'Set 143 mix': '', 'Mix': '', '- A': '', 'A': ''})

    def test_three_drafts_of_one_fold_and_nothing_else_does(self):
        self.assertEqual(self.seen('groups'), [
            ['Set 141', 'Set 142', 'Set 143'],  # Digits alone are finished sets, not drafts
            ['Mix 1', 'Mix 2', 'Mix 3'],
            ['Live A', 'Live B'],  # Two stay apart
            [['Live', ['Live A', 'Live B', 'Live C']]],
            [['Edit', ['Edit v1', 'Edit v2', 'edit V3']]],  # Case aside
            [['Set 143', ['Set 143 - A', 'Set 143 – B', 'set 143 c']]],  # Separators before the mark
            [['Set 143', ['Set 143', 'Set 143 A', 'Set 143 B']]],  # The one named as the prefix leads and counts
            ['Set 143', 'Set 143 A'],
            ['Tour A', ['Tour B', ['Tour B', 'Tour B x', 'Tour B y']], 'Tour C'],  # A head leaves its own prefix's group
            ['Day one', 'Day six', 'Day two'],  # A three-letter last word
            ['Closing', 'Peak time', 'Warm up'],  # A real two-letter word, alone
        ])

    def test_a_group_takes_its_place_in_each_order_and_its_members_go_by_name(self):
        recent, name, size, size_open = self.seen('orders')
        self.assertEqual(recent, ['Closing', 'Set 143', 'Peak', 'Mix 2', 'Mix 10', 'Undated'], 'by its latest member')
        self.assertEqual(name, ['Closing', 'Mix 2', 'Mix 10', 'Peak', 'Set 143', 'Undated'])
        self.assertEqual(size, ['Peak', 'Mix 10', 'Set 143', 'Mix 2', 'Closing', 'Undated'], 'by its songs together, 31')
        self.assertEqual(size_open, ['Peak', 'Mix 10', 'Set 143', 'Set 143 A', 'Set 143 B', 'Set 143 C', 'Mix 2', 'Closing', 'Undated'])

    def test_the_list_shows_a_group_as_one_row_and_how_long_ago_each_changed(self):
        self.assertEqual(self.seen('at rest'), [
            ['Liked songs', '0 songs · 0:00', 'chevron_right'],
            ['Closing', '5 songs · 5:00 · changed today', 'chevron_right'],
            ['Set 143', '3 playlists · 31 songs · changed yesterday', 'expand_more'],
            ['Peak', '40 songs · 40:00 · changed 5 days ago', 'chevron_right'],
            ['Mix 2', '20 songs · 20:00 · changed 13 days ago', 'chevron_right'],
            ['Mix 10', '35 songs · 35:00', 'chevron_right'],  # Two weeks ago is no news
            ['Undated', '1 song · 1:00', 'chevron_right']])

    def test_a_tap_unfolds_a_group_with_its_members_by_name_after_it(self):
        self.assertEqual(self.seen('unfolded'), [
            ['Liked songs', '0 songs · 0:00', 'chevron_right'],
            ['Closing', '5 songs · 5:00 · changed today', 'chevron_right'],
            ['Set 143', '3 playlists · 31 songs · changed yesterday', 'expand_less'],
            ['Set 143 A', '10 songs · 10:00 · changed yesterday', 'chevron_right'],
            ['Set 143 B', '12 songs · 12:00 · changed 3 days ago', 'chevron_right'],
            ['Set 143 C', '9 songs · 9:00 · changed 8 days ago', 'chevron_right'],
            ['Peak', '40 songs · 40:00 · changed 5 days ago', 'chevron_right'],
            ['Mix 2', '20 songs · 20:00 · changed 13 days ago', 'chevron_right'],
            ['Mix 10', '35 songs · 35:00', 'chevron_right'],
            ['Undated', '1 song · 1:00', 'chevron_right']])
        self.assertEqual(self.seen('unfolded by size'), ['Liked songs', 'Peak', 'Mix 10', 'Set 143', 'Set 143 A', 'Set 143 B',
                                                         'Set 143 C', 'Mix 2', 'Closing', 'Undated'])

    def test_another_tap_folds_it(self):
        self.assertEqual(self.seen('folded'), [['Liked songs', 'chevron_right'], ['Peak', 'chevron_right'], ['Mix 10', 'chevron_right'],
                                               ['Set 143', 'expand_more'], ['Mix 2', 'chevron_right'], ['Closing', 'chevron_right'],
                                               ['Undated', 'chevron_right']])

    def test_a_tap_on_a_member_opens_that_playlist(self):
        self.assertEqual(self.seen('member opened'), 'p-b')


class PlaylistMarksTest(PlaylistHarness):
    """New and changed marks over a stand-in helper, what was seen kept in the isolated states.json, then a second shell
    in the same home."""
    SHELL = None
    CONFIG = {'library': {'music': True, 'navidromeUrl': 'http://navidrome.invalid'}}

    def run_once(self):
        store = self.scratch / 'server.json'
        store.write_text(json.dumps(SERVER))
        (self.config / 'scripts/music/navidrome.py').write_text(HELPER % str(store))
        steps = MARK_STEPS.replace('CHANGED', json.dumps(CHANGED))
        with mock.patch.dict(os.environ, {'QS_FIXTURE': ''}):
            (self.config / 'shell.qml').write_text(HARNESS.replace('STEPS', steps))
            self.values = self.run_harness()
            self.states = json.loads((self.home / 'state/quickshell/states.json').read_text())
            (self.config / 'shell.qml').write_text(HARNESS.replace('STEPS', AGAIN_STEPS))
            self.again = self.run_harness()

    def test_the_first_run_marks_nothing_and_sees_every_playlist(self):
        state, tags, seen = self.seen('first run')
        self.assertEqual(state, 'ok')
        self.assertEqual(tags, {'Liked songs': '', 'Alpha': '', 'Bravo': '', 'Charlie': '', 'Set 9': ''})
        self.assertEqual(seen, ['p1', 'p2', 'p3', 'p4', 'p5', 'p6'])

    def test_what_came_or_changed_elsewhere_says_so(self):
        self.assertEqual(self.seen('changed elsewhere'), {'Liked songs': '', 'Alpha': '', 'Bravo': '2 new', 'Charlie': 'Changed',
                                                          'Set 9': 'Changed', 'Delta': 'New'})
        self.assertEqual(self.seen('group open'), {'Liked songs': '', 'Alpha': '', 'Bravo': '2 new', 'Charlie': 'Changed',
                                                   'Set 9': 'Changed', 'Set 9 A': '', 'Set 9 B': 'Changed', 'Set 9 C': '', 'Delta': 'New'})

    def test_opening_one_takes_its_mark_away_with_the_tap(self):
        self.assertEqual(self.seen('opened'), ['p2', None])
        self.assertEqual(self.seen('both opened'), {'Liked songs': '', 'Alpha': '', 'Bravo': '', 'Charlie': 'Changed',
                                                    'Set 9': '', 'Set 9 A': '', 'Set 9 B': '', 'Set 9 C': '', 'Delta': 'New'})

    def test_what_the_shell_itself_writes_is_no_news(self):
        self.assertEqual(self.seen('added here'), ['4 songs · 4:00 · changed today', ''])
        self.assertEqual(self.seen('undone here'), ['3 songs · 3:00 · changed today', ''])
        self.assertEqual(self.seen('made here'), '')

    def test_a_write_from_the_shell_keeps_news_he_has_not_opened(self):
        self.assertEqual(self.seen('added to unseen'), '1 new', 'three songs where they saw two')

    def test_a_playlist_gone_is_forgotten(self):
        self.assertEqual(self.seen('seen'), ['made', 'p1', 'p2', 'p4', 'p5', 'p6'], 'Delta was never opened, Charlie is gone')

    def test_what_was_seen_is_kept_in_the_state_file(self):
        seen = self.states['music']['playlistsSeen']
        self.assertEqual(sorted(seen), ['made', 'p1', 'p2', 'p4', 'p5', 'p6'])
        self.assertEqual(seen['p2'], {'changed': LATER, 'songCount': 6})

    def test_marks_survive_a_restart(self):
        self.assertEqual(json.loads(self.again['after a restart']), {'Liked songs': '', 'Alpha': '', 'Bravo': '', 'Set 9': '',
                                                                     'Delta': 'New', 'Echo': ''})


class PlaylistDemoTest(PlaylistHarness):
    """The fixture's playlists show a group, its news and every mark, and what is seen under it stays in memory: the
    state file is never written with it."""

    def run_once(self):
        with mock.patch.dict(os.environ, {'QS_FIXTURE': 'demo'}):
            (self.config / 'shell.qml').write_text(HARNESS.replace('STEPS', DEMO_STEPS))
            self.values = self.run_harness()
        self.states = json.loads((self.home / 'state/quickshell/states.json').read_text())

    def test_the_demo_shows_a_group_and_each_mark(self):
        self.assertEqual(self.seen('demo'), [
            ['Liked songs', '', ''],
            ['Late night techno', '3 new', 'changed today'],
            ['Peak time', 'New', 'changed today'],
            ['Set 143', 'Changed', 'changed yesterday'],
            ['Warm-up', '', 'changed 3 days ago'],
            ['Morning focus', '', 'changed 9 days ago'],
            ['New here', '', ''],
            ['In no playlist', '', '']])
        self.assertEqual(self.seen('demo open')[3:9], [
            ['Set 143', 'Changed', 'changed yesterday'],
            ['Set 143 A', '', 'changed 6 days ago'],
            ['Set 143 B', '', 'changed 5 days ago'],
            ['Set 143 C', 'Changed', 'changed yesterday'],
            ['Set 143 D', '', 'changed 4 days ago'],
            ['Set 143 E', '', 'changed 2 days ago']])

    def test_the_demo_sees_in_memory_and_never_writes_the_state_file(self):
        self.assertIsNone(self.seen('demo opened'))
        self.assertEqual(self.states['music']['playlistsSeen'], {})


if __name__ == '__main__':
    unittest.main()
