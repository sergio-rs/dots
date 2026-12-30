#!/usr/bin/env python3
"""The way from a tab's Requests row into its page and back, the same in Read, Watch and Music (RequestsFrame, SharedAxisPages),
in isolated, offscreen Quickshell on the demo's data: the page is made before the tap; the tap slides it in from the right
over all the tab's own page, search included, and back runs it the other way; turned mid-way it goes on from where it is;
from the keys it is there at once. In Music, also what opens over the requests (a playlist, Up next), which leaves as it was,
and the player, which stays where it is. How smooth it is, offscreen can't say.

Run with: python3 tests/run.py requests_motion
"""
import json
import os
import unittest
from unittest import mock

from shell_harness import ShellHarnessTest
from test_watch_requests_qml import WALK

SHELL = WALK + '''
    Component.onCompleted: Fixture.start()
    FloatingWindow {
        implicitWidth: Appearance.sizes.sidebarWidth - Appearance.sizes.hyprlandGapsOut - Appearance.sizes.elevationMargin
        implicitHeight: 1000
        HomeSidebarContent {
            id: content
            scopeRoot: harness
        }
    }
    function here(name) { return harness.find(content, name); }
    property string tab
    readonly property var requests: harness.findPage(content, "page-" + harness.tab)
    readonly property var axis: harness.requests?.parent.parent ?? null // SharedAxisPages, whose holder has the pages
    readonly property bool still: harness.axis !== null && !harness.axis.sliding
    function findPage(item, name) { // Shown or not
        if (item.objectName === (name || "requestsPage"))
            return name ? harness.findPage(item, "") : item;
        for (const child of item.children) {
            const found = harness.findPage(child, name);
            if (found)
                return found;
        }
        return null;
    }
    function pages() { return harness.axis.pages.filter(page => page.visible).map(page => [page === harness.requests ? "requests" : harness.axis.pages.indexOf(page), Math.round(page.x), page.opacity]); }
    function lists(name) { return harness.find(harness.axis.pages[0], name) !== null; }
    function row() { return harness.find(harness.axis.pages[0], "requestsRow"); }
    function note(key, value) { harness.say(harness.tab + " " + key, value); }
    function playerAt() { return harness.here("musicTabPlayer").mapToItem(content, 0, 0).y; }
    function turn(act) { // What it shows as it turns, before and after
        const before = harness.pages();
        act();
        return [before.length, JSON.stringify(harness.pages().sort()) === JSON.stringify(before.sort()), harness.axis.sliding];
    }
    function back() { harness.find(harness.requests, "requestsHeading").back(); }
    function ways(tab) {
        return [
            [() => true, () => { harness.tab = tab; LeftSidebar.open(tab); }],
            [() => harness.still && harness.row() && harness.requests.made && harness.requests.focusStop, () => {
                harness.note("before", [harness.requests.open, harness.pages()]);
                harness.row().tapped();
                harness.note("in", [harness.pages(), harness.lists(tab + "Search"), harness.lists("requestsRow")]);
            }],
            [() => harness.still, () => {
                harness.note("there", harness.pages());
                harness.back();
                harness.note("out", [harness.pages(), harness.lists(tab + "Search"), harness.lists("requestsRow")]);
                const arrow = harness.requests.focusStop, lists = harness.axis.pages[0];
                let clicks = 0;
                const count = () => clicks++;
                arrow.clicked.connect(count);
                lists.enabled = false; // Nothing of the page that comes takes it
                keys.mouseClick(arrow, arrow.width / 2, arrow.height / 2);
                lists.enabled = true;
                arrow.clicked.disconnect(count);
                harness.note("clicked", clicks);
            }],
            [() => harness.still, () => {
                harness.note("back", harness.pages());
                harness.row().tapped();
            }],
            [() => true, () => harness.note("turned", [harness.turn(harness.back), harness.turn(() => harness.row().tapped())])],
            [() => harness.still, () => {
                harness.note("turned and there", harness.pages());
                harness.back();
            }],
            [() => harness.still, () => {
                KeyNav.focus(harness.row().plate);
                keys.keyClick(Qt.Key_Return);
                harness.note("keys in", [harness.pages(), harness.still]);
                keys.keyClick(Qt.Key_Escape);
                harness.note("keys out", [harness.pages(), harness.still]);
                KeyNav.shown = false;
            }]
        ];
    }
    property real playerY
    readonly property var over: [
        [() => harness.still, () => {
            Music.playlists = [{id: "drive", name: "Night Drive", songCount: 2, duration: 0, readonly: false, cover: "", changed: "", smart: false, comment: ""}];
            harness.playerY = harness.playerAt();
            harness.row().tapped();
        }],
        [() => harness.still, () => {
            harness.note("sections", [harness.lists("sections"), harness.playerAt() === harness.playerY]);
            harness.requests.openedPlaylist(Music.playlists[0].id);
            harness.note("a playlist in", [harness.pages(), harness.lists("playlistName"), harness.lists("sections"), harness.lists("requestsRow")]);
        }],
        [() => harness.still, () => {
            harness.note("a playlist there", [harness.pages(), harness.playerAt() === harness.playerY]);
            content.pageTrail.back();
            harness.note("a playlist out", [Music.playlist === null, harness.pages(), harness.lists("playlistName"), harness.lists("sections"), harness.lists("requestsRow")]);
        }],
        [() => harness.still, () => {
            harness.note("the requests again", harness.pages());
            harness.here("musicTabPlayer").queueRequested();
            harness.note("up next in", [harness.pages(), harness.lists("page-upNext"), harness.lists("sections")]);
        }],
        [() => harness.still, () => {
            harness.find(harness.axis.pages[0], "upNextHeading").back();
            harness.note("up next out", [harness.pages(), harness.lists("page-upNext"), harness.lists("sections")]);
        }],
        [() => harness.still, () => {
            harness.back();
            harness.note("the lists again", [harness.pages(), harness.lists("page-playlists"), harness.lists("sections"), harness.lists("requestsRow"), harness.lists("playlistName")]);
        }],
        [() => harness.still, () => {
            harness.note("the last", [harness.pages(), harness.playerAt() === harness.playerY]);
            harness.row().tapped();
            GlobalStates.sidebarLeftOpen = false;
        }],
        [() => harness.requests.made === false, () => harness.note("let go", harness.requests.focusStop === null)]
    ]
    readonly property var steps: [].concat(harness.ways("read"), harness.ways("watch"), harness.ways("music"), harness.over)
}
'''


class RequestsMotionTest(ShellHarnessTest):
    SHELL = SHELL
    TIMEOUT = 90
    KEPT_SERVICES = ShellHarnessTest.KEPT_SERVICES + ('Library.qml', 'Jellyfin.qml', 'Downloads.qml', 'DjMusic.qml', 'Vikunja.qml', 'Music.qml', 'MprisController.qml')
    CONFIG = {'library': {'read': True, 'music': True, 'navidromeUrl': 'http://music.invalid', 'kavitaUrl': 'http://read.invalid', 'requestsUrl': 'http://library.invalid', 'musicRequestsUrl': 'http://lists.invalid'},
              'bar': {'jellyfin': {'enable': True, 'url': 'http://watch.invalid', 'seerrUrl': 'http://requests.invalid'}}}

    def run_once(self):
        with mock.patch.dict(os.environ, {'QS_FIXTURE': 'demo'}):
            self.values = {key: json.loads(value) for key, value in self.run_harness().items() if key != 'load ok'}

    def each(self, key):
        return {tab: self.values[f'{tab} {key}'] for tab in ('read', 'watch', 'music')}

    def same(self, key, value, why=None):
        self.assertEqual(self.each(key), {tab: value for tab in ('read', 'watch', 'music')}, why)

    LISTS, REQUESTS = [[0, 0, 1]], [['requests', 0, 1]]

    def test_no_step_waited_in_vain(self):
        self.assertEqual([key for key in self.values if key.startswith('late')], [], self.values)

    def test_the_page_is_made_before_the_tap(self):
        self.same('before', [False, self.LISTS])

    def test_it_comes_in_from_the_right_over_the_whole_page_and_back_runs_it_the_other_way(self):
        self.same('in', [[[0, 0, 1], ['requests', 30, 0]], True, True], 'the search and the row go with the page, as it was')
        self.same('there', self.REQUESTS)
        self.same('out', [[[0, -30, 0], ['requests', 0, 1]], True, True])
        self.same('back', self.LISTS)

    def test_the_page_that_leaves_takes_no_click(self):
        self.same('clicked', 0)

    def test_turned_mid_way_it_goes_on_from_where_it_is(self):
        self.same('turned', [[2, True, True]] * 2)
        self.same('turned and there', self.REQUESTS)

    def test_from_the_keys_it_is_there_at_once(self):
        self.same('keys in', [self.REQUESTS, True])
        self.same('keys out', [self.LISTS, True])

    def test_a_playlist_opens_over_the_requests_and_leaves_as_it_was(self):
        self.assertEqual(self.values['music a playlist in'], [[[0, 30, 0], ['requests', 0, 1]], True, False, False], 'on from the requests')
        self.assertEqual(self.values['music a playlist there'], [self.LISTS, True])
        self.assertEqual(self.values['music a playlist out'], [True, [[0, 0, 1], ['requests', -30, 0]], True, False, False], 'still the playlist while it slides away')
        self.assertEqual(self.values['music the requests again'], self.REQUESTS)

    def test_up_next_too(self):
        self.assertEqual(self.values['music up next in'], [[[0, 30, 0], ['requests', 0, 1]], True, False])
        self.assertEqual(self.values['music up next out'], [[[0, 0, 1], ['requests', -30, 0]], True, False])

    def test_the_lists_are_back_as_they_were_and_the_player_never_moves(self):
        self.assertEqual(self.values['music the lists again'], [[[0, -30, 0], ['requests', 0, 1]], True, True, True, False])
        self.assertEqual(self.values['music the last'], [self.LISTS, True])
        self.assertEqual(self.values['music sections'], [False, True])

    def test_it_is_let_go_with_the_sidebar(self):
        self.assertTrue(self.values['music let go'])


if __name__ == '__main__':
    unittest.main()
