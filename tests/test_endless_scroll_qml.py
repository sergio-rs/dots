#!/usr/bin/env python3
"""Long lists that grow as they're read and keep their rows (EndlessScroll, Paging, and ScriptModels keyed by each
item's own id), in isolated, offscreen Quickshell: the next page is asked for once the end is within one view of
sight, once per page, never while one is on its way or when there's no more; a page is added without what the list
already holds; and on the left sidebar's Read and Watch tabs a refresh or a new page leaves every row already drawn
as it is (the same delegates, updated in place), rather than drawing the list again. Read's grid builds only the rows
near the view and moves the same cells to the rows scrolled to; its covers get their pictures in order from the top,
and the rows scrolled to find their pictures decoded already.

The scrolling itself can't be watched offscreen (no frame pass, so nothing is laid out): the scroll position is set
by hand on a plain Flickable, and the tabs' pages are asked for as EndlessScroll would.

Run with: python3 tests/run.py endless
"""
import json
import random
import tempfile
import struct
import unittest
import zlib
from pathlib import Path

from shell_harness import ShellHarnessTest

PAGING = '''//@ pragma UseQApplication
//@ pragma Env QT_QUICK_CONTROLS_STYLE=Basic

import qs.modules.common.functions
import qs.modules.common.widgets
import QtQuick
import Quickshell

ShellRoot {
    id: harnessRoot
    property int asked: 0
    property int sideways: 0
    property int step: 0
    property var seen: ({})
    function log(name, value) {
        console.log("TEST " + name + ": " + JSON.stringify(value));
    }

    Item {
        width: 100
        height: 100
        Flickable {
            id: flick
            width: 100
            height: 100
            contentHeight: 1000
        }
        EndlessScroll {
            id: endless
            flickable: flick
            hasMore: true
            onMore: harnessRoot.asked++
        }
        Flickable { // A row that scrolls sideways, tall enough that only its width can be near its end
            id: row
            width: 100
            height: 100
            contentWidth: 1000
            contentHeight: 1000
        }
        EndlessScroll {
            flickable: row
            horizontal: true
            hasMore: true
            onMore: harnessRoot.sideways++
        }
    }

    // Each step changes one thing, the next reads what EndlessScroll did about it (it decides once the change settles).
    StepTimer {
        interval: 100
        running: true
        onFired: {
            const s = harnessRoot.seen;
            switch (harnessRoot.step++) {
            case 0: s.top = harnessRoot.asked; flick.contentY = 850; break;
            case 1: s.nearEnd = harnessRoot.asked; endless.loading = true; flick.contentY = 880; row.contentY = 850; break;
            case 2: s.whileLoading = harnessRoot.asked; endless.loading = false; s.rowDown = harnessRoot.sideways; row.contentX = 850; break;
            case 3: s.rowNearEnd = harnessRoot.sideways;
                s.pageCame = harnessRoot.asked; flick.contentY = 0; endless.loading = true; endless.loading = false; break;
            case 4: s.pageCameFarAway = harnessRoot.asked; endless.hasMore = false; flick.contentY = 900; break;
            case 5: s.noMore = harnessRoot.asked; flick.contentY = 0; flick.contentHeight = 40; endless.hasMore = true; break;
            case 6: s.shortList = harnessRoot.asked; endless.failed = true; endless.loading = true; endless.loading = false; break;
            case 7: s.failedNoRetry = harnessRoot.asked; flick.contentHeight = 60; break; // What says it failed takes more room
            case 8: s.failedResized = harnessRoot.asked; flick.contentY = -5; break; // Or less: the view is pulled back
            case 9: s.failedPulledBack = harnessRoot.asked; flick.contentY = 10; break;
            case 10: s.failedScrollRetries = harnessRoot.asked;
                const a = {id: 1, t: "a"}, b = {id: 2, t: "b"}, c = {id: 3, t: "c"};
                const loaded = [a, b];
                const next = Paging.appended(loaded, [{id: 2, t: "b moved"}, c, {id: 3, t: "c again"}], "id");
                s.appended = next.map(item => item.t);
                s.keptObjects = next[0] === a && next[1] === b && next[2] === c;
                s.untouched = loaded.length;
                s.nothingNew = Paging.appended(loaded, [{id: 1, t: "a"}], "id") === loaded;
                harnessRoot.log("seen", s);
                console.log("TEST load ok: true");
                Qt.quit();
            }
        }
    }
}
'''

TABS = '''//@ pragma UseQApplication
//@ pragma Env QT_QUICK_CONTROLS_STYLE=Basic

import qs
import qs.modules.common
import qs.modules.common.functions
import qs.modules.common.widgets
import qs.services
import qs.modules.ii.sidebarLeft
import QtQuick
import Quickshell

ShellRoot {
    id: harnessRoot
    property var seen: ({})
    property var covers: []
    property var rows: []

    function all(item, name, found) {
        if (item.objectName === name)
            found.push(item);
        for (const child of item.children)
            harnessRoot.all(child, name, found);
        return found;
    }
    function find(item, name) {
        return harnessRoot.all(item, name, [])[0] ?? null;
    }
    function endlessOf(tab) {
        for (let i = 0; i < tab.data.length; i++)
            if (tab.data[i] instanceof EndlessScroll)
                return tab.data[i];
        return null;
    }
    function series(n, title) {
        const list = [];
        for (let i = 0; i < n; i++)
            list.push({seriesId: i + 1, libraryId: 1, title: (i === 0 && title) ? title : "Series " + String(i + 1).padStart(2, "0"),
                       subtitle: "Manga", cover: "", progress: 0, url: "https://kavita.example/s/" + (i + 1)});
        return list;
    }
    // The harness runs no frame pass, so a row's layouts are laid out by hand before its height is read.
    function laidOut(item) {
        for (const child of item?.children ?? [])
            harnessRoot.laidOut(child);
        item?.forceLayout?.();
        return item;
    }
    function same(before, after) {
        return before.length <= after.length && before.every((item, i) => item === after[i]);
    }

    Item {
        width: 460
        height: 900
        HomeSidebarContent {
            id: content
            scopeRoot: harnessRoot
        }
    }

    Timer {
        interval: 200
        running: Config.ready
        onTriggered: {
            Fixture.active = true;
            Library.read.succeed(true);
            Library.libraries = [{id: 1, name: "Manga"}];
            Library.series = harnessRoot.series(200);
            Library.watch.succeed(true);
            Library.resume = [{itemId: "ep7", title: "Mindhunter", subtitle: "S2E7", cover: "", progress: 0.3, kind: "Episode", url: "https://jellyfin.example/ep7"},
                              {itemId: "film", title: "Night Train", subtitle: "1977", cover: "", progress: 0.5, kind: "Movie", url: "https://jellyfin.example/film"}];
            LeftSidebar.open("read");
            readStep.start();
        }
    }
    Timer {
        id: readStep
        interval: 300
        onTriggered: {
            const read = harnessRoot.find(content, "readTab");
            const s = harnessRoot.seen;
            harnessRoot.covers = harnessRoot.all(read, "libraryCover", []);
            const grid = harnessRoot.find(read, "libraryGrid");
            s.page = grid.page;
            s.firstPage = harnessRoot.covers.length;
            s.pool = grid.poolRows * grid.columns;
            s.columns = read.columns;
            s.endless = harnessRoot.endlessOf(read)?.hasMore ?? null;
            // A refresh: every series a new object from the server, one renamed.
            Library.series = harnessRoot.series(200, "Series 01, renamed");
            const refreshed = harnessRoot.all(read, "libraryCover", []);
            s.refreshKeptCovers = harnessRoot.same(harnessRoot.covers, refreshed) && refreshed.length === harnessRoot.covers.length;
            s.renamedInPlace = refreshed[0].item.title;
            // Scrolled far down, by hand (no frame pass): the same cells, moved to the rows at the view.
            harnessRoot.find(read, "readFlick").smoothScroll = false; // Lands at once
            const pitch = refreshed.find(cover => cover.parent.at === read.columns).parent.y - refreshed.find(cover => cover.parent.at === 0).parent.y; // A row and the gap below it
            harnessRoot.find(read, "readFlick").contentY = grid.gridTop + 30 * pitch;
            const scrolled = harnessRoot.all(read, "libraryCover", []);
            s.scrolledKeptCells = harnessRoot.same(harnessRoot.covers, scrolled) && scrolled.length === harnessRoot.covers.length;
            s.scrolledFirstRow = grid.firstRow;
            s.scrolledIds = scrolled.map(cover => cover.item.seriesId).sort((a, b) => a - b);
            harnessRoot.find(read, "readFlick").contentY = 0;
            moreStep.start();
        }
    }
    Timer {
        id: moreStep
        interval: 300
        onTriggered: {
            const read = harnessRoot.find(content, "readTab");
            const s = harnessRoot.seen;
            s.backAtTop = harnessRoot.all(read, "libraryCover", []).map(cover => cover.item.seriesId).sort((a, b) => a - b);
            harnessRoot.find(read, "readSearch").text = "Series";
            foundStep.start();
        }
    }
    Timer {
        id: foundStep
        interval: 500 // Past the fade through from the shelves to what the search found
        onTriggered: {
            const read = harnessRoot.find(content, "readTab");
            harnessRoot.seen.readRowHeights = [read.posterRowHeight, harnessRoot.laidOut(harnessRoot.find(read, "bookRow"))?.implicitHeight ?? null];
            harnessRoot.find(read, "readSearch").text = "";
            allStep.start();
        }
    }
    Timer {
        id: allStep
        interval: 1000
        onTriggered: {
            LeftSidebar.open("watch");
            watchStep.start();
        }
    }
    Timer {
        id: watchStep
        interval: 300
        onTriggered: {
            const watch = harnessRoot.find(content, "watchTab");
            const s = harnessRoot.seen;
            const covers = () => {
                const view = harnessRoot.find(watch, "resumeShelf").view;
                view.forceLayout();
                return [0, 1].map(at => view.itemAtIndex(at));
            };
            const before = covers();
            Library.resume = Library.resume.map(item => Object.assign({}, item, item.itemId === "ep7" ? {progress: 0.6} : {}));
            const after = covers();
            s.resumeKeptRows = before.every(cover => cover !== null) && harnessRoot.same(before, after);
            s.progressInPlace = after[0].item.progress;
            s.watchEndless = harnessRoot.endlessOf(watch)?.hasMore ?? null;
            // The media card's search, while the tab has words of its own: the tab doesn't page the card's.
            harnessRoot.find(watch, "watchSearch").text = "night";
            ownSearchStep.start();
        }
    }
    Timer {
        id: ownSearchStep
        interval: 1000 // Past the tab's wait before it searches, which (the fixture on) only sets the words
        onTriggered: {
            const watch = harnessRoot.find(content, "watchTab");
            const s = harnessRoot.seen;
            Library.searchWords = "dune";
            Library.searched.succeed([]); // Not what the fixture found
            s.videosBefore = harnessRoot.all(watch, "videoRow", []).length;
            Library.searched.succeed([{title: "Dune", subtitle: "2021", kind: "film", itemId: "dune", url: "https://jellyfin.example/dune"}]);
            s.firstPageAtOnce = harnessRoot.all(watch, "videoRow", []).length;
            Library.videoTotal = 30;
            Library.videoOffset = 1;
            Library.searched.succeed(Paging.appended(Library.found, [{title: "Dune: Part Two", subtitle: "2024", kind: "film", itemId: "dune2", url: "https://jellyfin.example/dune2"}], "url"));
            s.laterPageAtOnce = harnessRoot.all(watch, "videoRow", []).length;
            Library.videoOffset = 2;
            s.pagesOthersSearch = harnessRoot.endlessOf(watch).hasMore;
            Library.searchWords = "night";
            s.pagesOwnSearch = harnessRoot.endlessOf(watch).hasMore;
            s.foundBefore = Library.found.length;
            Library.search("night");
            s.sameWordsKeepFound = Library.found.length;
            videosStep.start();
        }
    }
    Timer {
        id: videosStep
        interval: 300
        onTriggered: {
            const s = harnessRoot.seen;
            const watch = harnessRoot.find(content, "watchTab");
            const videos = harnessRoot.all(watch, "videoRow", []);
            s.videosBuilt = videos.length;
            // A row being built holds a built poster row's height (the delegates' placeholder)
            s.watchRowHeights = [watch.posterRowHeight, harnessRoot.laidOut(videos[videos.length - 1]).implicitHeight];

            console.log("TEST seen: " + JSON.stringify(s));
            console.log("TEST load ok: true");
            Qt.quit();
        }
    }
}
'''


COVERS = '''//@ pragma UseQApplication
//@ pragma Env QT_QUICK_CONTROLS_STYLE=Basic

import qs
import qs.modules.common
import qs.services
import qs.modules.common.widgets
import qs.modules.ii.sidebarLeft
import QtQuick
import Quickshell

ShellRoot {
    id: harnessRoot
    property var seen: ({rowsFromTop: true, fromTop: true, partly: 0, laterAtOnce: true, laterCovers: 0, newRowsFromTop: true, newFromTop: true})
    property var read: null
    property string step: "first" // first, later, earlier, new
    property var shownIds: []
    property int ticks: 0

    function all(item, name, found) {
        if (item.objectName === name)
            found.push(item);
        for (const child of item.children)
            harnessRoot.all(child, name, found);
        return found;
    }
    // Settled: its picture in, or nothing more to come for it (no cover, or one that failed).
    function settled(cover) {
        const status = harnessRoot.all(cover, "coverPicture", [])[0]?.status;
        return !cover.hasCover || status === Image.Ready || status === Image.Error;
    }
    function series(from, missing) {
        const list = [];
        for (let i = 0; i < 64; i++)
            list.push({seriesId: from + i, libraryId: 1, title: "Series " + (from + i), subtitle: "Manga", progress: 0, url: "https://kavita.example/s/" + (from + i),
                       cover: i === missing ? "COVERS_DIR/missing.png" : i === missing + 4 ? "" : "COVERS_DIR/" + (from + i) + ".png"});
        return list;
    }
    function more() {
        for (let i = 0; i < harnessRoot.read.data.length; i++)
            if (harnessRoot.read.data[i] instanceof EndlessScroll)
                harnessRoot.read.data[i].more();
    }
    function finish() {
        watch.stop();
        console.log("TEST seen: " + JSON.stringify(harnessRoot.seen));
        console.log("TEST load ok: true");
        Qt.quit();
    }

    Item {
        width: 460
        height: 900
        HomeSidebarContent {
            id: content
            scopeRoot: harnessRoot
        }
    }

    Timer {
        interval: 200
        running: Config.ready
        onTriggered: {
            Fixture.active = true;
            Library.read.succeed(true);
            Library.libraries = [{id: 1, name: "Manga"}];
            Library.series = harnessRoot.series(0, 5);
            LeftSidebar.open("read");
            watch.start();
        }
    }
    // Every few milliseconds, what the grid shows. A row is never built before the rows above it, nor a picture in
    // before the ones above it; a page that comes later comes with its pictures; and a new list of the same length (a
    // refresh with other series) fills from the top again. It stops after a while whatever happens, so a failing case
    // fails its assertions.
    StepTimer {
        id: watch
        interval: 2
        onFired: {
            if (++harnessRoot.ticks > 2000)
                return harnessRoot.finish();
            const s = harnessRoot.seen;
            harnessRoot.read = harnessRoot.read ?? harnessRoot.all(content, "readTab", [])[0] ?? null;
            if (!harnessRoot.read)
                return;
            const grid = harnessRoot.all(harnessRoot.read, "libraryGrid", [])[0];
            const built = harnessRoot.all(harnessRoot.read, "libraryCover", []).filter(cover => cover.parent.item === cover);
            const slots = built.map(cover => cover.parent.index);
            const columns = Appearance.sizes.shelfColumns;
            const rows = !slots.some(i => slots.filter(j => j < i - i % columns).length < i - i % columns); // Cells built a row at a time
            const covers = built.filter(cover => cover.parent.visible).sort((a, b) => a.parent.at - b.parent.at); // In the list's order
            const settled = covers.map(harnessRoot.settled);
            // One with no cover has none to show, nor has one whose file isn't there, which is looked for again as its turn comes
            const pictures = settled.filter((done, i) => covers[i].hasCover && !covers[i].item.cover.endsWith("missing.png"));
            const order = !pictures.some((done, i) => done && pictures.slice(0, i).includes(false));
            const all = covers.length > 0 && !settled.includes(false);
            if (harnessRoot.step === "new") {
                s.newRowsFromTop = s.newRowsFromTop && rows;
                s.newFromTop = s.newFromTop && order;
                if (!all || covers.length < s.shown || covers.some(cover => cover.item.seriesId < 100))
                    return;
                s.newShown = covers.length;
                return harnessRoot.finish();
            }
            s.rowsFromTop = s.rowsFromTop && rows;
            s.fromTop = s.fromTop && order;
            if (settled.includes(true) && settled.includes(false))
                s.partly++;
            if (harnessRoot.step === "first") {
                // Scrolled down a few rows, once the tab has decoded a page past its cells (as a reader gets further a
                // while later): the cells moved to the rows coming into view come with their pictures.
                if (!all || grid.warmedTo < grid.windowStart + covers.length + grid.page)
                    return;
                s.firstPage = covers.length;
                harnessRoot.shownIds = covers.map(cover => cover.item.seriesId);
                harnessRoot.step = "later";
                const flick = harnessRoot.all(harnessRoot.read, "readFlick", [])[0];
                flick.smoothScroll = false; // Lands at once
                flick.contentY = grid.gridTop + 4 * covers[0].parent.height;
                const moved = harnessRoot.all(harnessRoot.read, "libraryCover", []).filter(cover => cover.parent.visible && !harnessRoot.shownIds.includes(cover.item.seriesId));
                s.laterCovers = moved.length;
                s.laterAtOnce = moved.every(harnessRoot.settled);
                return;
            }
            if (harnessRoot.step === "later") {
                // Scrolled back up two rows, once the rows around the view have their pictures decoded: the cells moved
                // to the rows above come with theirs, as they do going down.
                if (!all || grid.warmedTo < grid.windowStart + grid.near.length || grid.warmFrom > grid.windowStart)
                    return;
                harnessRoot.shownIds = covers.map(cover => cover.item.seriesId);
                harnessRoot.step = "earlier";
                harnessRoot.all(harnessRoot.read, "readFlick", [])[0].contentY = grid.gridTop + 2 * covers[0].parent.height;
                const moved = harnessRoot.all(harnessRoot.read, "libraryCover", []).filter(cover => cover.parent.visible && !harnessRoot.shownIds.includes(cover.item.seriesId)
                                                                                         && !cover.item.cover.endsWith("missing.png")); // A file that isn't there has no picture to keep
                s.earlierCovers = moved.length;
                s.earlierAtOnce = moved.every(harnessRoot.settled);
                s.earlierKept = harnessRoot.all(harnessRoot.read, "libraryCover", []).filter(cover => cover.parent.visible && harnessRoot.shownIds.includes(cover.item.seriesId)).every(harnessRoot.settled);
                return;
            }
            if (!all)
                return;
            s.shown = covers.length;
            harnessRoot.step = "new";
            Library.series = harnessRoot.series(100, 2);
        }
    }
}
'''

class PagingTest(ShellHarnessTest):
    SHELL = PAGING

    def run_once(self):
        self.seen = json.loads(self.run_harness()['seen'])

    def test_the_next_page_is_asked_for_once_the_end_is_near(self):
        self.assertEqual(self.seen['top'], 0, "far from the end, nothing is asked for")
        self.assertEqual(self.seen['nearEnd'], 1, "within one view of the end, the next page is asked for")

    def test_one_page_at_a_time(self):
        self.assertEqual(self.seen['whileLoading'], 1, "nothing more while a page is on its way")
        self.assertEqual(self.seen['pageCame'], 2, "still near the end once it came: the next")
        self.assertEqual(self.seen['pageCameFarAway'], 2, "a page that came with the end out of reach asks for none")

    def test_nothing_is_asked_for_past_the_last(self):
        self.assertEqual(self.seen['noMore'], 2)

    def test_a_list_shorter_than_its_view_fills_it(self):
        self.assertEqual(self.seen['shortList'], 3)

    def test_after_a_failed_page_only_a_scroll_asks_again(self):
        self.assertEqual(self.seen['failedNoRetry'], 3, "a source that's down isn't asked in a loop")
        self.assertEqual([self.seen['failedResized'], self.seen['failedPulledBack']], [3, 3], 'nor as what says so changes the length')
        self.assertEqual(self.seen['failedScrollRetries'], 4)

    def test_a_sideways_row_asks_as_its_own_end_comes_near(self):
        self.assertEqual(self.seen['rowDown'], 0, "scrolled down, a sideways row is no nearer its end")
        self.assertEqual(self.seen['rowNearEnd'], 1)

    def test_a_page_adds_only_what_the_list_lacks(self):
        self.assertEqual(self.seen['appended'], ['a', 'b', 'c'], "no duplicates, the first copy kept where it was")
        self.assertTrue(self.seen['keptObjects'], "the rows already there are the same objects")
        self.assertEqual(self.seen['untouched'], 2, "the list it was given isn't changed")
        self.assertTrue(self.seen['nothingNew'], "a page with nothing new leaves the list as it was")


class TabsTest(ShellHarnessTest):
    CONFIG = {'bar': {'jellyfin': {'enable': True}}}  # Watch's tab shows with Jellyfin; no address, nothing fetched
    SHELL = TABS
    KEPT_SERVICES = ShellHarnessTest.KEPT_SERVICES + ('LeftSidebar.qml', 'Library.qml', 'Jellyfin.qml', 'Downloads.qml', 'DjMusic.qml', 'Vikunja.qml',
                                                      'Music.qml', 'MprisController.qml')  # The Music page is made in the background too

    def run_once(self):
        self.seen = json.loads(self.run_harness()['seen'])

    def test_read_builds_only_the_rows_near_the_view(self):
        self.assertEqual(self.seen['firstPage'], self.seen['pool'], 'one cell for each place in the pool')
        self.assertGreaterEqual(self.seen['firstPage'], self.seen['page'])
        self.assertLess(self.seen['firstPage'], 100, 'never a cell for every series')
        self.assertFalse(self.seen['endless'], 'the grid holds every row already; it pages nothing')

    def test_a_refresh_keeps_the_covers_it_shows(self):
        self.assertTrue(self.seen['refreshKeptCovers'], "the same delegates, not a list drawn again")
        self.assertEqual(self.seen['renamedInPlace'], 'Series 01, renamed', "a changed series is updated in its row")

    def test_scrolling_moves_the_same_cells_to_the_rows_in_view(self):
        self.assertTrue(self.seen['scrolledKeptCells'], 'no cell made or dropped by a scroll')
        self.assertEqual(self.seen['scrolledFirstRow'], 29, 'one row built above the view')
        first = 29 * self.seen['columns'] + 1
        self.assertEqual(self.seen['scrolledIds'], list(range(first, first + self.seen['pool'])))
        self.assertEqual(self.seen['backAtTop'], list(range(1, self.seen['pool'] + 1)))

    def test_watch_pages_only_its_own_search(self):
        self.assertFalse(self.seen['pagesOthersSearch'], "the media card's search isn't the tab's to page")
        self.assertTrue(self.seen['pagesOwnSearch'])

    def test_a_search_shows_at_once_and_a_later_page_is_built_after_it_comes(self):
        self.assertEqual(self.seen['firstPageAtOnce'], self.seen['videosBefore'] + 1, "what the search found shows at once")
        self.assertEqual(self.seen['laterPageAtOnce'], self.seen['videosBefore'] + 1, "a later page isn't built in the call that adds it, so it doesn't stop the list")
        self.assertEqual(self.seen['videosBuilt'], self.seen['videosBefore'] + 2)

    def test_a_row_being_built_holds_a_built_rows_height(self):
        self.assertGreater(self.seen['watchRowHeights'][1], 0)
        self.assertEqual(self.seen['watchRowHeights'][0], self.seen['watchRowHeights'][1], 'Watch')
        self.assertEqual(self.seen['readRowHeights'][0], self.seen['readRowHeights'][1], 'Read')

    def test_the_same_words_again_keep_what_was_found(self):
        self.assertEqual(self.seen['sameWordsKeepFound'], self.seen['foundBefore'], "no blank list for a search that didn't change")

    def test_watch_keeps_its_rows_across_a_refresh(self):
        self.assertTrue(self.seen['resumeKeptRows'])
        self.assertAlmostEqual(self.seen['progressInPlace'], 0.6)
        self.assertFalse(self.seen['watchEndless'], "Jellyfin's rows don't page; only a search does")


RESIZED = '''//@ pragma UseQApplication
//@ pragma Env QT_QUICK_CONTROLS_STYLE=Basic

import qs
import qs.modules.common
import qs.services
import qs.modules.common.widgets
import qs.modules.ii.sidebarLeft
import QtQuick
import Quickshell

ShellRoot {
    id: harnessRoot
    property var shown: []
    property var widths: [0, 340, 480, 420, 460, 560, 700, 740, 560, 340]
    property int waited: 0
    function all(item, name, found) {
        if (item.objectName === name)
            found.push(item);
        for (const child of item.children)
            harnessRoot.all(child, name, found);
        return found;
    }
    Item {
        id: panel
        height: 1080 // At 340 and 480 wide, two columns and three over as many rows
        HomeSidebarContent {
            id: content
            scopeRoot: harnessRoot
        }
    }
    Timer {
        interval: 200
        running: Config.ready
        onTriggered: {
            Fixture.active = true;
            Library.read.succeed(true);
            Library.libraries = [{id: 1, name: "Books"}];
            Library.series = Array.from({length: 60}, (_, i) => ({seriesId: i, libraryId: 1, title: "Series " + i, subtitle: "Book", progress: 0, cover: "", url: "https://kavita.example/s/" + i}));
            LeftSidebar.open("watch"); // Read is made behind it, before it has a width
            resize.start();
        }
    }
    StepTimer {
        id: resize
        interval: 50
        onFired: {
            const read = harnessRoot.all(content, "readTab", [])[0];
            if (!read)
                return;
            if (panel.width > 0) {
                const pool = Math.min(60, harnessRoot.all(read, "libraryGrid", [])[0].poolRows * read.columns);
                const covers = harnessRoot.all(read, "libraryCover", []).filter(cover => cover.parent.entry !== null);
                if (covers.length !== pool && ++harnessRoot.waited < 30) // The rows past the first page are built over the next frames
                    return;
                harnessRoot.waited = 0;
                harnessRoot.shown.push([panel.width, read.columns, pool, covers.map(cover => cover.item.seriesId).sort((a, b) => a - b)]);
            }
            if (harnessRoot.widths.length === 0) {
                resize.stop();
                console.log("TEST shown: " + JSON.stringify(harnessRoot.shown));
                console.log("TEST load ok: true");
                return Qt.quit();
            }
            panel.width = harnessRoot.widths.shift();
        }
    }
}
'''


def cover_png(path, seed, width=320, height=455):
    # A cover the size of Kavita's, of noise, so that it takes a moment to decode.
    rnd = random.Random(seed)
    raw = b''.join(b'\x00' + rnd.randbytes(width * 3) for _ in range(height))

    def chunk(kind, data):
        return struct.pack('>I', len(data)) + kind + data + struct.pack('>I', zlib.crc32(kind + data))
    path.write_bytes(b'\x89PNG\r\n\x1a\n' + chunk(b'IHDR', struct.pack('>IIBBBBB', width, height, 8, 2, 0, 0, 0))
                     + chunk(b'IDAT', zlib.compress(raw, 1)) + chunk(b'IEND', b''))


class CoversTest(ShellHarnessTest):
    KEPT_SERVICES = TabsTest.KEPT_SERVICES

    @classmethod
    def setUpClass(cls):
        covers = tempfile.TemporaryDirectory(prefix='covers-')
        cls.addClassCleanup(covers.cleanup)
        for i in [*range(64), *range(100, 164)]:
            cover_png(Path(covers.name) / f'{i}.png', i)
        cls.SHELL = COVERS.replace('COVERS_DIR', covers.name)
        super().setUpClass()

    def run_once(self):
        self.seen = json.loads(self.run_harness()['seen'])

    def test_covers_fill_from_the_top(self):
        self.assertGreater(self.seen['partly'], 0, "the grid was seen part filled")
        self.assertTrue(self.seen['rowsFromTop'], "a row of covers is never built before the rows above it")
        self.assertTrue(self.seen['fromTop'], "a cover's picture never shows before the ones above it")

    def test_a_later_page_comes_with_its_pictures(self):
        self.assertIn('shown', self.seen, "every cover settled, a missing and an empty one too, and the next page came")
        self.assertGreater(self.seen['laterCovers'], 0)
        self.assertTrue(self.seen['laterAtOnce'], "decoded ahead, a page's covers come in with their pictures")

    def test_rows_scrolled_back_up_to_come_with_their_pictures(self):
        self.assertGreater(self.seen.get('earlierCovers', 0), 0)
        self.assertTrue(self.seen['earlierAtOnce'], "held decoded above the view, the rows scrolled back to come in with their pictures")
        self.assertTrue(self.seen['earlierKept'], "the covers that kept their series keep their pictures")

    def test_a_new_list_of_the_same_length_fills_from_the_top(self):
        self.assertEqual(self.seen.get('newShown'), self.seen.get('shown'), "every cover of the new list settled")
        self.assertTrue(self.seen['newRowsFromTop'], "its rows are built from the top")
        self.assertTrue(self.seen['newFromTop'], "its pictures show from the top")



class ResizedGridTest(ShellHarnessTest):
    SHELL = RESIZED
    KEPT_SERVICES = TabsTest.KEPT_SERVICES

    def run_once(self):
        self.shown = json.loads(self.run_harness()['shown'])

    def test_every_series_shows_whatever_the_width(self):
        self.assertGreater(len({columns for _, columns, *_ in self.shown}), 1, 'the grid changed its columns')
        self.assertGreater(max(pool for *_, pool, _ in self.shown), 16, 'more cells than the first page, which is built at once')
        for width, columns, pool, series in self.shown:
            with self.subTest(width=width, columns=columns):
                self.assertEqual(series, list(range(pool)))


if __name__ == '__main__':
    unittest.main()
