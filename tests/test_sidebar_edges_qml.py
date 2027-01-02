#!/usr/bin/env python3
"""The left sidebar's content edges and type (HomeSidebarContent.qml) at the width it opens at, in isolated, offscreen
Quickshell on the library's fixture data: in Read, Watch and Music, the search field, the filter chips, the section
headings and the covers start panelMargin in from the panel's left edge and end panelMargin in from its right one;
nothing written in the sidebar is under 13 px; and it opens at its wide (Ctrl+O) width each time, however it opens.

Run with: python3 tests/run.py sidebar_edges
"""
import json
import unittest

from shell_harness import ShellHarnessTest

HARNESS = '''//@ pragma UseQApplication
//@ pragma Env QT_QUICK_CONTROLS_STYLE=Basic

import qs
import qs.modules.common
import qs.services
import qs.modules.ii.sidebarLeft
import QtQuick
import Quickshell

ShellRoot {
    id: harnessRoot

    function find(item, name) {
        if (item.objectName === name)
            return item;
        for (const child of item.children) {
            const found = harnessRoot.find(child, name);
            if (found)
                return found;
        }
        return null;
    }
    function findAll(item, name, out) {
        if (item.objectName === name)
            out.push(item);
        for (const child of item.children)
            harnessRoot.findAll(child, name, out);
        return out;
    }
    function textItem(item, text) {
        if (item.text === text && item.iconSize === undefined)
            return item;
        for (const child of item.children) {
            const found = harnessRoot.textItem(child, text);
            if (found)
                return found;
        }
        return null;
    }
    function smallestText(item) {
        if (!item.visible)
            return Infinity;
        let smallest = typeof item.text === "string" && item.text.trim().length > 0 && item.iconSize === undefined && item.font ? item.font.pixelSize : Infinity;
        for (const child of item.children)
            smallest = Math.min(smallest, harnessRoot.smallestText(child));
        return smallest;
    }
    function edges(item) {
        return [Math.round(item.mapToItem(content, 0, 0).x), Math.round(content.width - item.mapToItem(content, item.width, 0).x)];
    }
    function coverEdges(covers) {
        const pad = Tokens.space.inset.medium;
        const first = covers[0];
        const last = covers[covers.length - 1];
        return [Math.round(first.mapToItem(content, pad, 0).x), Math.round(content.width - last.mapToItem(content, last.width - pad, 0).x)];
    }
    // A row's container edges, where its label starts, and its top and bottom corners
    function rowShape(row) {
        return {edges: harnessRoot.edges(row), label: harnessRoot.edges(harnessRoot.textItem(row, row.label))[0],
                corners: [row.segmentTopRadius, row.segmentBottomRadius]};
    }
    // Every list that scrolls up and down in a page, shown or not, and whether it fades at its edges
    function scrollers(item, out) {
        if (item.flickableDirection !== undefined && item.contentHeight !== undefined
                && !(item.orientation === ListView.Horizontal || item.flickableDirection === Flickable.HorizontalFlick))
            out.push({name: item.objectName || String(item), fades: item.layer.enabled && item.layer.effect !== null});
        for (const child of item.children)
            harnessRoot.scrollers(child, out);
        return out;
    }
    function log(name, value) {
        console.log("TEST " + name + ": " + JSON.stringify(value));
    }

    FloatingWindow {
        // The panel's background, as SidebarLeft.qml sizes it at the wide width
        implicitWidth: Appearance.sizes.sidebarWidthExtended - Appearance.sizes.hyprlandGapsOut - Appearance.sizes.elevationMargin
        implicitHeight: 1000
        HomeSidebarContent {
            id: content
            scopeRoot: harnessRoot
        }
    }

    Timer {
        interval: 300
        running: Config.ready
        onTriggered: {
            Fixture.active = true;
            Library.read.succeed(true);
            Library.libraries = [{id: 1, name: "Manga"}, {id: 2, name: "Novelas"}];
            const series = [];
            for (let i = 0; i < 16; i++)
                series.push({seriesId: i + 1, libraryId: 1 + i % 2, title: "Series with a long title " + i, subtitle: "Manga", cover: "", progress: 0, url: "https://kavita.example/s/" + i});
            Library.series = series;
            Library.continueReading = series.slice(0, 12);
            Library.collections = [{id: 1, title: "Cosmere", cover: "", seriesIds: [2]}];
            Library.later = [4];
            Library.watch.succeed(true);
            Library.resume = [];
            Library.nextUp = series.slice(0, 12).map(item => ({itemId: "n" + item.seriesId, title: item.title, subtitle: "S1E2", cover: "", progress: 0, kind: "Episode", url: item.url}));
            Fixture.videos = [];
            WatchLibrary.refresh();
            GlobalStates.sidebarLeftOpen = false;
            LeftSidebar.wide = false;
            GlobalStates.sidebarLeftOpen = true;
            const reopened = LeftSidebar.wide;
            LeftSidebar.wide = false;
            GlobalStates.sidebarLeftOpen = false;
            LeftSidebar.open("read");
            harnessRoot.log("wide on open", [reopened, LeftSidebar.wide]);
            readStep.start();
        }
    }
    Timer {
        id: readStep
        interval: 1500
        onTriggered: {
            const read = harnessRoot.find(content, "readTab");
            const grid = harnessRoot.findAll(read, "libraryCover", []);
            const shelf = harnessRoot.find(read, "continueShelf");
            const shelfCovers = harnessRoot.findAll(shelf, "", []).filter(item => item.item !== undefined && item.coverSourceSize !== undefined && item.index === 0);
            const columns = read.columns;
            const firstRow = grid.filter(cover => cover.parent.visible && cover.parent.y === 0).sort((a, b) => a.parent.x - b.parent.x);
            harnessRoot.log("read", {
                search: harnessRoot.edges(harnessRoot.find(read, "readSearch")),
                heading: harnessRoot.edges(harnessRoot.textItem(read, "Continue reading"))[0],
                chips: harnessRoot.edges(harnessRoot.find(read, "filterAll").parent)[0],
                grid: firstRow.length === columns ? harnessRoot.coverEdges(firstRow) : firstRow.length,
                shelf: harnessRoot.coverEdges([shelfCovers[0]])[0],
                columns: columns
            });
            harnessRoot.log("read later row", harnessRoot.rowShape(harnessRoot.find(read, "bookRow")));
            harnessRoot.find(read, "readSearch").text = "long title 1"; // Built by Loaders: 1 and 10 to 15
            searchStep.start();
        }
    }
    Timer {
        id: searchStep
        interval: 500
        onTriggered: {
            const read = harnessRoot.find(content, "readTab");
            const found = harnessRoot.findAll(read, "bookRow", []).filter(row => row.visible);
            harnessRoot.log("found rows", found.map(row => harnessRoot.rowShape(row)));
            harnessRoot.find(read, "readSearch").text = "";
            LeftSidebar.open("watch");
            watchStep.start();
        }
    }
    Timer {
        id: watchStep
        interval: 1000
        onTriggered: {
            const watch = harnessRoot.find(content, "watchTab");
            const shelf = harnessRoot.find(watch, "nextUpShelf");
            const covers = harnessRoot.findAll(shelf, "", []).filter(item => item.item !== undefined && item.coverSourceSize !== undefined && item.index === 0);
            harnessRoot.log("watch", {
                search: harnessRoot.edges(harnessRoot.find(watch, "watchSearch")),
                heading: harnessRoot.edges(harnessRoot.textItem(watch, "Next up"))[0],
                shelf: harnessRoot.coverEdges([covers[0]])[0]
            });
            Music.state = "ok"; // Its lists show
            LeftSidebar.open("music");
            musicStep.start();
        }
    }
    Timer {
        id: musicStep
        interval: 1000
        onTriggered: {
            const music = harnessRoot.find(content, "musicTab") ?? harnessRoot.find(content, "page-music");
            harnessRoot.log("music", {search: harnessRoot.edges(harnessRoot.find(music, "musicSearch"))});
            const pages = ["page-read", "page-watch", "page-music"].map(name => harnessRoot.find(content, name));
            harnessRoot.log("smallest text", pages.map(page => { page.visible = true; page.item.visible = true; return harnessRoot.smallestText(page.item); }));
            harnessRoot.log("scrollers", pages.map(page => harnessRoot.scrollers(page.item, [])));
            console.log("TEST load ok: true");
            Qt.quit();
        }
    }
}
'''


class SidebarEdgesTest(ShellHarnessTest):
    CONFIG = {'bar': {'jellyfin': {'enable': True}}}  # Watch's tab shows with Jellyfin; no address, nothing fetched
    SHELL = HARNESS
    KEPT_SERVICES = ShellHarnessTest.KEPT_SERVICES + ('LeftSidebar.qml', 'Library.qml', 'Jellyfin.qml', 'Downloads.qml', 'DjMusic.qml', 'Vikunja.qml', 'Music.qml', 'MprisController.qml')

    def run_once(self):
        self.values = {key: json.loads(value) for key, value in self.run_harness().items() if key != 'load ok'}

    def test_it_opens_wide_each_time(self):
        self.assertEqual(self.values['wide on open'], [True, True])

    def test_read_starts_and_ends_on_the_panels_edge(self):
        read = self.values['read']
        self.assertEqual(read['search'], [24, 24])
        self.assertEqual(read['heading'], 24)
        self.assertEqual(read['chips'], 24)
        self.assertEqual(read['shelf'], 24)
        self.assertEqual(read['grid'], [24, 24], 'the first column\'s cover on the left edge, the last column\'s on the right')
        self.assertGreater(read['columns'], 4, 'the wide sidebar takes more columns')

    def test_watch_starts_and_ends_on_the_panels_edge(self):
        watch = self.values['watch']
        self.assertEqual(watch['search'], [24, 24])
        self.assertEqual(watch['heading'], 24)
        self.assertEqual(watch['shelf'], 24)

    def test_music_starts_and_ends_on_the_panels_edge(self):
        self.assertEqual(self.values['music']['search'], [24, 24])

    def test_a_search_row_a_loader_builds_sits_as_the_sections_own_rows_do(self):
        later = self.values['read later row']
        self.assertEqual(later['edges'], [24, 24], 'Read later\'s row sits on the content edge (panelMargin)')
        found = self.values['found rows']
        self.assertEqual(len(found), 7, found)
        for row in found:
            self.assertEqual(row['edges'], later['edges'], 'on the edge as a row of the section\'s own')
            self.assertEqual(row['label'], later['label'], 'its text in line with theirs')
        self.assertEqual([row['corners'] for row in found], [[20, 4]] + [[4, 4]] * 5 + [[4, 20]],
                         'one group, round at its two ends only')

    def test_every_list_that_scrolls_fades_at_its_edges(self):
        read, watch, music = self.values['scrollers']
        for page in (read, watch, music):
            self.assertTrue(page, 'a page with a list that scrolls')
            for scroller in page:
                self.assertTrue(scroller['fades'], scroller)

    def test_nothing_written_is_under_13_px(self):
        for smallest in self.values['smallest text']:
            self.assertGreaterEqual(smallest, 13)


if __name__ == '__main__':
    unittest.main()
