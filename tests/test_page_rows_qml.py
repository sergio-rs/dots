#!/usr/bin/env python3
"""What the left sidebar builds as a page opens or its width changes (RowTurns, TurnLoader, SharedAxisPages), in isolated,
offscreen Quickshell over the demo's data: an album, a playlist, a photo album and a pull request get their first rows
with the answer and the rest over the frames after, top first; All documents makes only the rows near the view, of 3,000,
in the same place at any width, and the keys still reach both its ends; and at another width the hidden pages wait for
their turn. The keys (KeyNav) count the rows not built yet, and a list keeps the row they are on as it is scrolled and as
its rows change. How long a frame takes isn't seen here: it's measured by hand.

Run with: python3 tests/run.py page_rows
"""
import json
import os
import unittest
from pathlib import Path
from unittest import mock

from shell_harness import ShellHarnessTest
from test_worst_case_qml import install_fake_services

HARNESS = r'''//@ pragma UseQApplication
//@ pragma Env QT_QUICK_CONTROLS_STYLE=Basic
import qs
import qs.modules.common
import qs.modules.common.functions
import qs.modules.common.widgets
import qs.services
import qs.modules.ii.sidebarLeft
import QtQuick
import QtTest
import Quickshell

ShellRoot {
    id: h
    property int size: 700
    property bool waits: true
    Connections { // The frame of the answer, which the steps wait past
        target: GithubPull.page
        function onHasChanged() {
            if (GithubPull.page.has)
                Qt.callLater(() => h.say("description at once", h.all(h.find(content, "pullDescription"), item => String(item.text ?? "").startsWith("A backup nobody")).length > 0));
        }
    }
    function find(item, name) {
        if (!item)
            return null;
        if (item.objectName === name)
            return item;
        for (const child of item.children) {
            const found = h.find(child, name);
            if (found)
                return found;
        }
        return null;
    }
    function tab(name) { return h.find(content, "page-" + name)?.item ?? null; }
    function all(item, test, found = []) {
        if (!item || !item.visible)
            return found;
        if (test(item))
            found.push(item);
        for (const child of item.children)
            h.all(child, test, found);
        return found;
    }
    function under(item, name) {
        for (let node = item; node; node = node.parent)
            if (node.objectName === name)
                return true;
        return false;
    }
    readonly property var kinds: ({
        song: item => item.song !== undefined && typeof item.played === "function" && item.place >= 0,
        photo: item => item.coverSourceSize !== undefined && h.under(item, "albumGrid") && String(item.item?.id ?? "").startsWith("photo-"),
        row: item => item.popupSegment === true && /^(check|said|file)-/.test(item.objectName),
        document: item => item.objectName.startsWith("document-")
    })
    // Those built, top to bottom, each by its place
    function built(kind, place) {
        return h.all(content, h.kinds[kind]).map(place).sort((a, b) => a - b);
    }
    property var seen: null
    function inView() { // The first document in the list's view, and where
        const list = h.find(content, "documentsFlick");
        const rows = h.all(list, h.kinds.document).map(row => [row.label, Math.round(row.mapToItem(list, 0, 0).y)]);
        return rows.filter(row => row[1] >= 0).sort((a, b) => a[1] - b[1])[0];
    }
    function lay() { h.all(content, item => typeof item.positionViewAtIndex === "function").forEach(list => list.forceLayout()); }
    function say(name, value) { console.log("TEST " + name + ": " + JSON.stringify(value)); }
    function key(code) { test.keyClick(code); return h.focused(); }
    function focused() {
        let item = content.Window.activeFocusItem;
        while (item && item.label === undefined)
            item = item.parent;
        return item?.label ?? "";
    }

    FloatingWindow {
        implicitWidth: 760
        implicitHeight: 1000
        Item {
            width: h.size
            height: parent.height
            HomeSidebarContent { id: content; scopeRoot: h }
        }
        SharedAxisPages {
            id: pages
            width: 300
            Item { height: 10 }
            Item { height: 10 }
            Item { height: 10 }
        }
        TestCase { id: test; when: false }
    }
    function widths() { return pages.pages.map(page => page.width); }

STEPS
    property int at: 0
    property int waited: 0
    StepTimer {
        interval: 150
        waitsForRows: h.waits
        running: Config.ready && ForkConfig.ready
        onFired: {
            if (h.at >= h.steps.length)
                return;
            const [until, then] = h.steps[h.at];
            if (!until()) {
                if (++h.waited < 60)
                    return;
                h.say("stuck at step", [h.at, String(until)]);
                Qt.exit(1);
                return;
            }
            h.waited = 0;
            h.at++;
            try {
                then();
            } catch (e) {
                console.log(`step ${h.at}: ${e}\n${e.stack}`);
                return Qt.exit(1);
            }
            if (h.at === h.steps.length) {
                console.log("TEST load ok: true");
                Qt.quit();
            }
        }
    }
}
'''

PAGES = r'''    property var steps: [
        [() => true, () => Fixture.start()],
        [() => ["music", "photos", "documents", "github"].every(name => h.tab(name) !== null) && Github.own.has, () => {
            LeftSidebar.open("music");
            Music.section = "albums";
        }],
        [() => h.find(content, "page-album") !== null && Music.songs.length > 0, () => {
            h.find(content, "page-album").parent.opened = "album-0";
            h.lay();
            h.say("album at once", h.built("song", row => row.place));
        }],
        [() => true, () => {
            h.lay();
            h.say("album", h.built("song", row => row.place));
            h.find(content, "page-album").parent.opened = "";
            Music.section = "playlists";
            Music.playlist = {id: "long", name: "Long", songCount: 1000, songs: null, readonly: false, cover: "", duration: 0};
            Music.opened.begin();
        }],
        [() => h.find(content, "playPlaylist") !== null, () => {
            const songs = Array.from({length: 1000}, (_, i) => Object.assign({}, Music.songs[i % Music.songs.length], {id: "long-" + i, title: "Song " + i}));
            Music.playlist = Object.assign({}, Music.playlist, {songs: songs});
            Music.opened.succeed(songs);
            h.lay();
            h.say("playlist at once", h.built("song", row => row.place));
        }],
        [() => true, () => {
            h.lay();
            h.say("playlist", h.built("song", row => row.place));
            KeyNav.focus(h.all(content, item => h.kinds.song(item) && item.place === 3)[0]);
            h.say("playlist keys", [h.focused(), h.key(Qt.Key_Down), h.key(Qt.Key_End), h.key(Qt.Key_Home)]);
            Music.playlist = null;
            LeftSidebar.open("photos");
        }],
        [() => true, () => {
            Immich.recent = Array.from({length: 1000}, (_, i) => Object.assign({}, Immich.recent[0], {id: "photo-" + i})); // What the demo's albums hold
            h.tab("photos").openAlbum(Immich.albums[0]);
            h.say("photos at once", h.built("photo", tile => Number(tile.item.id.slice(6))));
        }],
        [() => !h.find(content, "recentGrid").visible, () => { // The page left has slid away
            h.say("photos", h.built("photo", tile => Number(tile.item.id.slice(6))));
            KeyNav.focus(h.all(content, item => h.kinds.photo(item) && item.item.id === "photo-1")[0]);
            const columns = h.find(h.tab("photos"), "albumGrid").columns;
            const at = () => content.Window.activeFocusItem.item.id;
            test.keyClick(Qt.Key_Right);
            const right = at();
            test.keyClick(Qt.Key_Down);
            h.say("photo keys", [right, Number(at().slice(6)) === 2 + columns]);
            LeftSidebar.open("github");
            GithubPull.open(Github.ownPrs[0]);
            h.say("pull at once", h.built("row", row => row.objectName).length);
        }],
        [() => true, () => {
            h.say("pull", h.built("row", row => row.objectName).length);
            h.say("parts", ["pullChecks", "pullTalk", "pullFiles"].map(name => h.find(content, name)).every((part, i, parts) => part.visible
                && (i === 0 || part.mapToItem(content, 0, 0).y > parts[i - 1].mapToItem(content, 0, 0).y)));
            LeftSidebar.open("documents");
            Documents.allCount = 3000;
            Documents.all.succeed(Array.from({length: 3000}, (_, i) => Object.assign({}, Documents.latest[0], {id: 10000 - i, title: "Document " + i})));
        }],
        [() => true, () => {
            h.say("documents", h.built("document", row => row.y).length);
            h.size = 440;
        }],
        [() => h.tab("documents").width < 500, () => {
            const list = h.find(content, "documentsFlick");
            const lefts = () => [...new Set(h.all(list, h.kinds.document).map(row => Math.round(row.mapToItem(list, 0, 0).x)))];
            h.find(content, "documentsSearch").forceActiveFocus();
            const narrow = lefts();
            list.smoothScroll = false;
            list.contentY += 900;
            list.forceLayout?.();
            h.say("lefts", [narrow, lefts(), Math.round(h.find(content, "allDocuments").mapToItem(list, 0, 0).x)]);
        }],
        [() => true, () => { // A file being added is a section more over the documents
            h.seen = h.inView();
            Documents.adding = [{key: 1, name: "scan.pdf", step: "reading", reason: "", id: 0}];
        }],
        [() => true, () => {
            const list = h.find(content, "documentsFlick");
            h.say("under a section more", [h.seen, h.inView()]);
            list.contentY = list.originY;
        }],
        [() => true, () => { Documents.adding = Documents.adding.concat([{key: 2, name: "photo.jpg", step: "reading", reason: "", id: 0}]); }],
        [() => true, () => {
            h.say("at the top", h.find(content, "documentsSearch").mapToItem(h.find(content, "documentsFlick"), 0, 0).y > 0);
            KeyNav.focus(h.all(content, item => h.kinds.document(item) && item.label === "Document 3")[0]);
            h.say("keys", [h.focused(), h.key(Qt.Key_Down), h.key(Qt.Key_End), h.key(Qt.Key_Up)]);
        }],
        [() => true, () => {
            h.say("widths before", h.widths());
            pages.width = 200;
            h.say("widths at once", h.widths());
            pages.show(1, true);
            h.say("widths shown", h.widths());
        }],
        [() => h.widths().every(width => width === 200), () => h.say("widths after", h.widths())]
    ]'''

PENDING = r'''    // Rows are built only while `most` is over 0, so those the page hasn't made yet stay so for as long as a step looks
    function stop() { RowTurns.most = 0; }
    function few() { // The next few, of one turn
        RowTurns.most = 1;
        RowTurns.turns.spent = 0;
        RowTurns.build();
    }
    function go() {
        RowTurns.most = 6;
        h.lay();
        while (RowTurns.turns.waiting.length > 0) {
            RowTurns.turns.spent = 0;
            RowTurns.build();
            h.lay(); // Which may make more
        }
    }
    function pending() { return RowTurns.turns.waiting.length > 0; }
    function row(kind, test) { return h.all(content, h.kinds[kind]).find(test); }
    function photoAt() { return Number((content.Window.activeFocusItem.item?.id ?? "photo--1").slice(6)); }
    function song(i) { return Object.assign({}, Music.songs[i % Music.songs.length], {id: "long-" + i, title: "Song " + i}); }
    function documents(from, count) { return Array.from({length: count}, (_, i) => Object.assign({}, Documents.latest[0], {id: 10000 - from - i, title: "Document " + (from + i)})); }
    function scrollTo(y) {
        const list = h.find(content, "documentsFlick");
        list.smoothScroll = false;
        list.contentY = y;
        list.forceLayout();
        h.go();
    }
    function albumSongs() { return h.all(content, item => item.entries !== undefined && item.album !== undefined)[0].songs; }
    function inSight() { // Whether what has the focus shows whole in the list's view
        const list = h.find(content, "documentsFlick"), item = content.Window.activeFocusItem, y = item.mapToItem(list, 0, 0).y;
        return item !== list && y >= 0 && y + item.height <= list.height;
    }
    property var kept: null
    function left() { return Documents.all.value.filter(item => item.title !== "Document " + h.kept); } // Without the one that had the focus
    function past(key) { return Number((key === undefined ? h.focused() : h.key(key)).slice(9)) - h.kept; } // How many after that one
    property var steps: [
        [() => true, () => Fixture.start()],
        [() => ["music", "photos", "documents", "github"].every(name => h.tab(name) !== null) && Github.own.has, () => {
            LeftSidebar.open("music");
            Music.section = "playlists";
            Music.playlist = {id: "long", name: "Long", songCount: 1000, songs: null, readonly: false, cover: "", duration: 0};
            Music.opened.begin();
        }],
        [() => h.find(content, "playPlaylist") !== null, () => {
            h.waits = false;
            const songs = Array.from({length: 1000}, (_, i) => h.song(i));
            Music.playlist = Object.assign({}, Music.playlist, {songs: songs});
            h.few();
            Music.opened.succeed(songs);
            h.lay();
            h.stop();
            const last = h.built("song", row => row.place).pop();
            KeyNav.focus(h.row("song", row => row.place === last).plate);
            h.say("playlist, past the last made", [h.pending(), h.key(Qt.Key_Down) === "Song " + (last + 1), h.key(Qt.Key_End), h.key(Qt.Key_Home)]);
            h.go();
            KeyNav.focus(h.row("song", row => row.place === 3).plate);
        }],
        [() => true, () => {
            h.stop();
            Music.playlist = Object.assign({}, Music.playlist, {songs: Music.playlist.songs.slice().reverse()});
        }],
        [() => true, () => {
            h.say("playlist in another order", [h.focused(), h.key(Qt.Key_Down)]);
            h.go();
            Music.playlist = null;
            Music.section = "albums";
        }],
        [() => h.find(content, "page-album") !== null && Music.songs.length > 0, () => {
            h.few();
            h.find(content, "page-album").parent.opened = "album-0";
            h.lay();
            h.stop();
            KeyNav.focus(h.row("song", row => row.place === 0).plate);
            h.say("album, past the last made", [h.pending(), h.key(Qt.Key_Down) === h.albumSongs()[1].title, h.key(Qt.Key_End) === h.albumSongs().pop().title]);
            h.key(Qt.Key_Home);
            h.go();
            KeyNav.focus(h.row("song", row => row.place === 3).plate);
        }],
        [() => true, () => {
            const songs = h.albumSongs();
            h.kept = [songs[4].title, songs[5].title];
            h.stop();
            Music.songs = Music.songs.filter(song => song.id !== songs[3].id);
        }],
        [() => true, () => {
            h.say("album, its song gone", [[h.focused(), h.key(Qt.Key_Down)], h.kept]);
            h.go();
            h.find(content, "page-album").parent.opened = "";
            LeftSidebar.open("photos");
            Immich.recent = Array.from({length: 1000}, (_, i) => Object.assign({}, Immich.recent[0], {id: "photo-" + i})); // What the demo's albums hold
            h.few();
            h.tab("photos").openAlbum(Immich.albums[0]);
            h.stop();
            const first = h.row("photo", tile => tile.item.id === "photo-0");
            const grid = h.find(h.tab("photos"), "albumGrid");
            KeyNav.focus(first);
            test.keyClick(Qt.Key_Down);
            const down = h.photoAt();
            KeyNav.focus(first);
            test.keyClick(Qt.Key_End);
            h.say("photos", [h.pending(), down === grid.columns, h.photoAt() === grid.pool - 1]);
            h.go();
            LeftSidebar.open("documents");
            Documents.allCount = 100;
            Documents.all.succeed(h.documents(0, 100));
        }],
        [() => h.row("document", row => row.label === "Document 3") !== undefined, () => {
            h.go();
            h.scrollTo(3000);
            const list = h.find(content, "documentsFlick"); // A click on a row half out of the view
            const half = h.all(list, h.kinds.document).find(row => {
                const y = row.mapToItem(list, 0, 0).y;
                return y < list.height && y + row.height > list.height;
            });
            half.plate.forceActiveFocus();
            h.kept = [half.label, list.contentY];
        }],
        [() => true, () => {
            const list = h.find(content, "documentsFlick");
            h.say("documents, half out of the view", [h.focused() === h.kept[0], list.contentY - h.kept[1]]);
            h.kept = Number(h.inView()[0].slice(9)) + 3; // One whole in the view
            KeyNav.focus(h.row("document", row => row.label === "Document " + h.kept).plate);
        }],
        [() => true, () => {
            h.stop();
            Documents.all.succeed(h.left());
        }],
        [() => true, () => {
            h.say("documents, its own gone", [h.past(), h.past(Qt.Key_Down)]);
            h.go();
            h.scrollTo(h.find(content, "documentsFlick").originY);
            h.stop();
            h.say("documents, scrolled far away", h.past(Qt.Key_Down));
            h.go();
            h.scrollTo(h.find(content, "documentsFlick").originY);
            h.stop();
            Documents.all.succeed([Object.assign({}, Documents.latest[0], {id: 20000, title: "New"})].concat(h.left()));
        }],
        [() => true, () => {
            const list = h.find(content, "documentsFlick");
            h.say("documents, one more while away", [Math.round(list.contentY - list.originY), h.past(Qt.Key_Up)]);
            h.go();
            const label = h.focused(); // It goes while the list is scrolled away from it
            h.scrollTo(list.originY);
            h.kept = [Number(label.slice(9)), list.contentY];
            Documents.all.succeed(Documents.all.value.filter(item => item.title !== label));
        }],
        [() => true, () => {
            const list = h.find(content, "documentsFlick");
            h.say("documents, gone while away", [Number(h.focused().slice(9)) - h.kept[0], list.contentY - h.kept[1]]);
            const label = h.focused();
            Documents.all.succeed(Documents.all.value.filter(item => item.title !== label));
        }],
        [() => true, () => {
            const list = h.find(content, "documentsFlick");
            h.say("documents, the next gone too", [Number(h.focused().slice(9)) - h.kept[0], list.contentY - h.kept[1]]);
            h.key(Qt.Key_Home); // The first of To review, over the documents: a row of the list's header
            h.kept = [Documents.waiting.map(item => item.title), h.focused()];
            Documents.waiting = Documents.waiting.slice(1);
        }],
        [() => true, () => {
            h.say("to review, its first gone", [h.kept, h.focused(), h.inSight()]);
            KeyNav.focus(h.all(content, item => h.kinds.document(item) && item.label === h.kept[0][h.kept[0].length - 1])[0].plate);
        }],
        [() => true, () => { Documents.waiting = Documents.waiting.slice(0, -1); }],
        [() => true, () => {
            h.say("to review, its last gone", [h.focused(), h.inSight()]);
            Documents.waiting = [];
        }],
        [() => true, () => {
            h.say("to review, none left", [h.focused(), h.inSight()]);
            LeftSidebar.open("music");
            Music.section = "songs"; // A list whose rows are no loader's
        }],
        [() => h.built("song", row => row.place).length > 5, () => KeyNav.focus(h.row("song", row => row.place === 2).plate)],
        [() => true, () => {
            const at = () => { const row = h.row("song", row => row.plate === content.Window.activeFocusItem); return row ? row.place : -1; };
            const first = at();
            test.keyClick(Qt.Key_Down);
            h.say("songs", [first, at()]);
            LeftSidebar.open("github");
            GithubPull.open(Github.ownPrs[0]);
            h.stop();
        }],
        [() => h.find(content, "page-github") !== null && GithubPull.page.has, () => {
            h.say("pull, nothing made", [h.pending(), h.built("row", row => row.objectName).length]);
            h.few();
            h.stop();
            const from = h.all(content, item => KeyNav.isRow(item) && h.under(item, "page-github"))[0] ?? h.find(content, "pullWeb");
            KeyNav.focus(KeyNav.toward(from, Qt.Key_Down));
            const first = h.focused();
            const files = GithubPull.current.files.map(file => file.path.split("/").pop());
            h.say("pull", [first, h.key(Qt.Key_Down), h.key(Qt.Key_End), files]);
            const last = content.Window.activeFocusItem;
            h.kept = last.mapToItem(content, 0, 0).y + last.height;
        }],
        [() => true, () => {
            const last = content.Window.activeFocusItem;
            h.say("pull, its last in view", [Math.round(h.kept) <= content.height, Math.round(last.mapToItem(content, 0, 0).y + last.height) <= content.height]);
            h.go();
            const pull = GithubPull.current;
            GithubPull.close();
            h.go();
            GithubPull.open(pull);
            GithubPull.close();
            GithubPull.open(Github.ownPrs[1]);
        }],
        [() => GithubPull.page.has, () => h.say("pull, opened again", GithubPull.depth)] // What the first left behind has run
    ]'''


class SidebarPagesTest(ShellHarnessTest):
    CONFIG = json.loads((Path(__file__).resolve().parents[1] / 'demo/fork.json').read_text())  # Every tab

    def install_services(self):
        super().install_services()
        install_fake_services(self.config)  # The whole shell's, as the fixture fills every service
        fixture = self.config / 'modules/common/Fixture.qml'  # Its first album, a long one
        text = fixture.read_text()
        first = '[["Low Tide Signals", "Harbour Lights", ['
        self.assertIn(first, text)
        fixture.write_text(text.replace(first, first + ''.join(f'"Long song {n}", ' for n in range(60))))

    def run_once(self):
        tools = self.home / 'bin'
        tools.mkdir()
        for name in ('gh', 'xdg-open'):  # Never the real ones
            (tools / name).write_text('#!/bin/sh\nexit 1\n')
            (tools / name).chmod(0o755)
        turns = self.config / 'modules/common/RowTurns.qml'  # Its building can be stopped
        text = turns.read_text()
        self.assertIn('readonly property int most:', text)
        turns.write_text(text.replace('readonly property int most:', 'property int most:'))
        self.stub_bar_popups()
        with mock.patch.dict(os.environ, {'PATH': f'{tools}:{os.environ["PATH"]}', 'QS_FIXTURE': 'demo'}):
            self.values = {key: json.loads(value) for key, value in self.run_harness().items() if key != 'load ok'}


class PageRowsTest(SidebarPagesTest):
    SHELL = HARNESS.replace('STEPS', PAGES)

    def assert_first_then_rest(self, name, least):
        at_once, after = self.values[f'{name} at once'], self.values[name]
        self.assertGreater(len(after), least, 'the view is full once its rows are built')
        self.assertGreater(len(at_once), 0, 'the first are there with the answer')
        self.assertLessEqual(len(at_once), 6, 'a frame has 6 ms for them, each counted as 1 or more')
        self.assertEqual(at_once, after[:len(at_once)], 'from the top')

    def test_an_albums_first_songs_come_at_once_and_the_rest_after(self):
        self.assert_first_then_rest('album', 10)

    def test_a_playlists_first_songs_come_at_once_and_the_rest_after(self):
        self.assert_first_then_rest('playlist', 8)
        self.assertLess(len(self.values['playlist']), 60)

    def test_a_photo_albums_first_photos_come_at_once_and_the_rest_after(self):
        self.assert_first_then_rest('photos', 15)

    def test_a_pull_requests_rows_come_over_some_frames_part_by_part(self):
        self.assertTrue(self.values['description at once'], 'or it pushes down the checks, once they show')
        self.assertLess(self.values['pull at once'], self.values['pull'])
        self.assertTrue(self.values['parts'])

    def test_of_3000_documents_only_those_near_the_view_are_made(self):
        self.assertGreater(self.values['documents'], 5)
        self.assertLess(self.values['documents'], 60)

    def test_the_documents_stand_under_their_heading_at_another_width_and_scrolled(self):
        narrow, scrolled, section = self.values['lefts']
        self.assertEqual((narrow, scrolled), ([section], [section]))

    def test_a_section_more_over_them_moves_no_document_in_view_nor_the_top(self):
        before, after = self.values['under a section more']
        self.assertEqual(before, after)
        self.assertTrue(self.values['at the top'], 'the search still shows')

    def test_the_keys_reach_the_next_row_and_both_ends(self):
        self.assertEqual(self.values['playlist keys'], ['Song 3', 'Song 4', 'Song 999', 'Song 0'])
        self.assertEqual(self.values['photo keys'], ['photo-2', True])
        self.assertEqual(self.values['keys'], ['Document 3', 'Document 4', 'Document 2999', 'Document 2998'])

    def test_at_another_width_the_page_shown_goes_first_and_the_hidden_ones_after(self):
        self.assertEqual(self.values['widths before'], [300, 300, 300])
        self.assertEqual(self.values['widths at once'], [200, 300, 300])
        self.assertEqual(self.values['widths shown'][1], 200, 'one that comes to show has it at once')
        self.assertEqual(self.values['widths after'], [200, 200, 200])


class PendingRowsKeysTest(SidebarPagesTest):
    """The keys before a page's rows are all there, and after its rows change: each step looks with the building stopped."""
    SHELL = HARNESS.replace('STEPS', PENDING)

    def test_from_the_last_song_made_down_goes_to_the_next_and_the_ends_are_the_playlists(self):
        self.assertEqual(self.values['playlist, past the last made'], [True, True, 'Song 999', 'Song 0'])

    def test_a_playlist_in_another_order_keeps_the_focus_at_its_place(self):
        self.assertEqual(self.values['playlist in another order'], ['Song 996', 'Song 995'])

    def test_an_albums_keys_reach_songs_not_made_yet(self):
        self.assertEqual(self.values['album, past the last made'], [True, True, True])

    def test_a_song_gone_from_an_album_leaves_the_focus_to_the_next(self):
        focused, songs = self.values['album, its song gone']
        self.assertEqual(focused, songs)

    def test_a_photo_albums_keys_count_the_photos_not_made_yet(self):
        self.assertEqual(self.values['photos'], [True, True, True])

    def test_a_document_gone_from_the_list_leaves_the_focus_to_the_next(self):
        self.assertEqual(self.values['documents, its own gone'], [1, 2])

    def test_a_click_on_a_document_half_out_of_the_view_scrolls_nothing(self):
        self.assertEqual(self.values['documents, half out of the view'], [True, 0])

    def test_a_document_scrolled_far_away_is_where_the_next_key_goes_on_from(self):
        self.assertEqual(self.values['documents, scrolled far away'], 3)
        self.assertEqual(self.values['documents, one more while away'], [0, 2], 'the list stays where it was')

    def test_a_document_that_goes_while_scrolled_away_leaves_the_focus_to_the_next_and_the_list_where_it_is(self):
        self.assertEqual(self.values['documents, gone while away'], [1, 0])
        self.assertEqual(self.values['documents, the next gone too'], [2, 0])

    def test_a_document_gone_from_to_review_leaves_the_focus_to_the_row_in_its_place(self):
        (titles, first), focused, in_sight = self.values['to review, its first gone']
        self.assertEqual(first, titles[0])
        self.assertEqual((focused, in_sight), (titles[1], True))

    def test_the_last_document_of_to_review_gone_leaves_the_focus_on_a_row_in_sight(self):
        for step in ('to review, its last gone', 'to review, none left'):
            focused, in_sight = self.values[step]
            self.assertTrue(focused, step)
            self.assertTrue(in_sight, (step, focused))

    def test_a_rows_control_keeps_the_focus_as_its_list_takes_note_of_it(self):
        self.assertEqual(self.values['songs'], [2, 3])

    def test_a_pull_requests_keys_reach_the_parts_not_made_yet(self):
        first, second, last, files = self.values['pull']
        self.assertEqual(self.values['pull, nothing made'], [True, 0])
        self.assertTrue(first and second and first != second)
        self.assertEqual(last, files[-1])
        self.assertEqual(self.values['pull, its last in view'], [True, True])

    def test_pull_requests_opened_and_closed_in_one_turn_leave_nothing_running(self):
        self.assertEqual(self.values['pull, opened again'], 1)  # A late error fails the run (assert_no_qml_errors)


if __name__ == '__main__':
    unittest.main()
