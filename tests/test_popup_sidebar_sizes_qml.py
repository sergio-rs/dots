#!/usr/bin/env python3
"""The same kind of item at the same size in the bar's Reading and Watching cards (ReadingPopup.qml, WatchingPopup.qml) and the left sidebar's Read and
Watch tabs (HomeSidebarContent.qml), in isolated, offscreen Quickshell on the library's fixture data: a shelf's
cover, its picture and its caption, and the section heading and search field over them, measured in the card and
in the sidebar at its wide and narrow (Ctrl+O) widths. The sidebar's grid and shelves take as many of the card's
covers as fit, the first on the panel's left edge and the last on its right one.

Run with: python3 tests/run.py popup_sidebar_sizes
"""
import json
import unittest

from shell_harness import ShellHarnessTest

HARNESS = '''//@ pragma UseQApplication
//@ pragma Env QT_QUICK_CONTROLS_STYLE=Basic

import qs
import qs.modules.common
import qs.services
import qs.modules.ii.bar.homeserver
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
    function settle(item) {
        if (typeof item.forceLayout === "function")
            item.forceLayout();
        for (const child of item.children)
            harnessRoot.settle(child);
    }
    function shelfCovers(shelf) {
        return harnessRoot.findAll(shelf, "", []).filter(item => item.item !== undefined && item.coverSourceSize !== undefined).sort((a, b) => a.x - b.x);
    }
    // A cover as it shows: its cell, its picture's place in it, its caption's size and the height it keeps for it
    function cover(item) {
        const picture = harnessRoot.find(item, "coverPicture").parent;
        const title = harnessRoot.textItem(item, item.item.title);
        const meta = harnessRoot.textItem(item, item.item.subtitle);
        const top = it => Math.round(it.mapToItem(item, 0, 0).y);
        const bottom = it => Math.round(it.mapToItem(item, 0, it.height).y);
        return {cell: [Math.round(item.width), Math.round(item.height)], picture: [Math.round(picture.width), Math.round(picture.height)],
                caption: title.font.pixelSize, captionHeight: Math.round(title.height), captionBaseline: Math.round(title.baselineOffset),
                gaps: [top(title) - bottom(picture), top(meta) - bottom(title), Math.round(item.height) - bottom(meta)],
                // The plate's room round what it holds: beside the caption, above the picture, under the meta line's letters
                room: [Math.round(title.mapToItem(item, 0, 0).x), Math.round(item.width - title.mapToItem(item, title.width, 0).x),
                       top(picture), Math.round(item.height - meta.mapToItem(item, 0, meta.baselineOffset).y)]};
    }
    function control(item) {
        return {width: Math.round(item.width), height: Math.round(item.height)};
    }
    function heading(item) {
        return {height: Math.round(item.height), text: item.font.pixelSize, weight: item.font.weight};
    }
    // A section heading's look, wherever it is
    function headingStyle(item) {
        return item ? {family: item.font.family, size: item.font.pixelSize, weight: item.font.weight, color: String(item.color)} : null;
    }
    // From a grid cover's meta line to the cover under it, and from its picture to the picture beside it
    function rowGap(item) {
        const cells = harnessRoot.findAll(item.parent.parent, "libraryCover", []);
        const below = cells.find(other => other.parent.visible && Math.abs(other.parent.x - item.parent.x) < 1 && other.parent.y > item.parent.y);
        const beside = cells.filter(other => other.parent.visible && other.parent.y === item.parent.y && other.parent.x > item.parent.x).sort((a, b) => a.parent.x - b.parent.x)[0];
        const picture = cover => harnessRoot.find(cover, "coverPicture").parent;
        return {down: Math.round(picture(below).mapToItem(null, 0, 0).y - picture(item).mapToItem(null, 0, picture(item).height).y),
                across: Math.round(picture(beside).mapToItem(null, 0, 0).x - picture(item).mapToItem(null, picture(item).width, 0).x)};
    }
    function gap(upper, lower) {
        return Math.round(lower.mapToItem(null, 0, 0).y - upper.mapToItem(null, 0, upper.height).y);
    }
    function coverEdges(page, covers) {
        const pad = Tokens.space.inset.medium;
        const first = covers[0];
        const last = covers[covers.length - 1];
        return [Math.round(first.mapToItem(page, pad, 0).x), Math.round(page.width - last.mapToItem(page, last.width - pad, 0).x)];
    }
    function log(name, value) {
        console.log("TEST " + name + ": " + JSON.stringify(value));
    }

    FloatingWindow { // The cards' stubs (ShellHarnessTest.stub_bar_popups) in windows, so their layouts run
        implicitWidth: popup.implicitWidth
        implicitHeight: popup.implicitHeight
        ReadingPopup {
            id: popup
            hoverTarget: Item {}
        }
    }
    FloatingWindow {
        implicitWidth: watchPopup.implicitWidth
        implicitHeight: watchPopup.implicitHeight
        WatchingPopup {
            id: watchPopup
            hoverTarget: Item {}
        }
    }
    FloatingWindow {
        implicitWidth: Appearance.sizes.sidebarWidthExtended - Appearance.sizes.hyprlandGapsOut - Appearance.sizes.elevationMargin
        implicitHeight: 1000
        HomeSidebarContent {
            id: wide
            anchors.fill: parent
            scopeRoot: harnessRoot
        }
    }
    FloatingWindow {
        implicitWidth: Appearance.sizes.sidebarWidth - Appearance.sizes.hyprlandGapsOut - Appearance.sizes.elevationMargin
        implicitHeight: 1000
        HomeSidebarContent {
            id: narrow
            anchors.fill: parent
            scopeRoot: harnessRoot
        }
    }

    function sidebar(content) {
        const read = harnessRoot.find(content, "readTab");
        const grid = harnessRoot.findAll(read, "libraryCover", []).filter(item => item.parent.visible && item.parent.y === 0).sort((a, b) => a.parent.x - b.parent.x);
        const shelf = harnessRoot.shelfCovers(harnessRoot.find(read, "continueShelf"));
        const visibleShelf = shelf.filter(item => item.x + item.width <= harnessRoot.find(read, "continueShelf").width + 2 * Tokens.space.inset.medium + 1);
        const allHeading = harnessRoot.textItem(read, "Library");
        const chips = harnessRoot.find(read, "filterAll").parent;
        return {
            headings: ["Continue reading", "Read later", "Library"].map(text => harnessRoot.headingStyle(harnessRoot.textItem(read, text))),
            chipGaps: [harnessRoot.gap(allHeading, chips), harnessRoot.gap(chips, grid[0])],
            shelfGap: harnessRoot.gap(harnessRoot.textItem(read, "Continue reading"), harnessRoot.find(shelf[0], "coverPicture").parent),
            rowGap: grid.length > 0 ? harnessRoot.rowGap(grid[0]) : null,
            grid: harnessRoot.cover(grid[0]),
            shelf: harnessRoot.cover(shelf[0]),
            heading: harnessRoot.heading(harnessRoot.textItem(read, "Continue reading")),
            search: harnessRoot.control(harnessRoot.find(read, "readSearch")),
            columns: read.columns,
            gridRow: grid.length,
            gridEdges: harnessRoot.coverEdges(content, grid),
            shelfEdges: harnessRoot.coverEdges(content, visibleShelf)
        };
    }

    Timer {
        interval: 300
        running: Config.ready
        onTriggered: {
            Fixture.active = true;
            Library.read.succeed(true);
            Library.libraries = [{id: 1, name: "Manga"}];
            const series = [];
            for (let i = 0; i < 16; i++)
                series.push({seriesId: i + 1, libraryId: 1, title: "Series with a long title " + i, subtitle: "Vol. 3", cover: "", progress: 0, url: "https://kavita.example/s/" + i});
            Library.series = series;
            Library.continueReading = series.slice(0, 12);
            Library.watch.succeed(true);
            Library.resume = [];
            Library.nextUp = series.slice(0, 12).map(item => ({itemId: "n" + item.seriesId, title: item.title, subtitle: "S1E2", cover: "", progress: 0, kind: "Episode", url: item.url}));
            Fixture.videos = [];
            WatchLibrary.refresh();
            Jellyfin.load.succeed(true);
            Jellyfin.continuing = series.slice(0, 4).map(item => ({itemId: "c" + item.seriesId, name: item.title, episode: "S1E2", progress: 0, image: "", url: item.url}));
            popup.pinned = true;
            watchPopup.pinned = true;
            LeftSidebar.open("read");
            step.start();
        }
    }
    Timer {
        id: step
        interval: 1500
        onTriggered: {
            try {
                harnessRoot.measure();
                LeftSidebar.open("watch");
                watchStep.start();
            } catch (error) {
                harnessRoot.fail(error);
            }
        }
    }
    Timer {
        id: watchStep
        interval: 1000
        onTriggered: {
            try {
                harnessRoot.settle(wide);
                harnessRoot.settle(narrow);
                harnessRoot.log("next up", [wide, narrow].map(content => harnessRoot.cover(harnessRoot.shelfCovers(harnessRoot.find(harnessRoot.find(content, "watchTab"), "nextUpShelf"))[0])));
                harnessRoot.log("watch headings", [harnessRoot.headingStyle(harnessRoot.textItem(harnessRoot.find(wide, "watchTab"), "Next up"))]);
                Music.state = "ok";
                Music.songs = [{id: "s1", title: "Orla", artist: "Orla", album: "A", albumId: "al1", artistId: "Orla", duration: 60, cover: ""}];
                Music.albums = [{id: "al1", name: "A", artist: "Orla", songCount: 1, cover: ""}];
                Music.artists = [{id: "Orla", name: "Orla", songCount: 1}];
                Music.section = "songs";
                LeftSidebar.open("music");
                musicStep.start();
            } catch (error) {
                harnessRoot.fail(error);
            }
        }
    }
    Timer {
        id: musicStep
        interval: 1000
        onTriggered: {
            try {
                const library = harnessRoot.find(wide, "page-songs");
                const tabChips = harnessRoot.find(wide, "section-songs").parent;
                let chipRow = harnessRoot.textItem(library, "Lossless");
                while (chipRow.parent !== library)
                    chipRow = chipRow.parent;
                const list = library.children.filter(item => item.visible && item.y > chipRow.y).sort((a, b) => a.y - b.y)[0];
                harnessRoot.log("music chip gaps", [harnessRoot.gap(tabChips, chipRow), harnessRoot.gap(chipRow, list)]);
                harnessRoot.log("tokens", {sectionTitleGap: Appearance.sizes.sectionTitleGap, panelBlockSpacing: Appearance.sizes.panelBlockSpacing,
                    coverGap: Appearance.sizes.coverGap, imageLabelGap: Tokens.space.imageLabelGap, captionMetaGap: Appearance.sizes.captionMetaGap});
                harnessRoot.find(wide, "musicSearch").text = "orla";
                searchStep.start();
            } catch (error) {
                harnessRoot.fail(error);
            }
        }
    }
    Timer {
        id: searchStep
        interval: 1000
        onTriggered: {
            try {
                const search = harnessRoot.find(wide, "page-search");
                Music.searched.succeed({words: "orla", songs: Music.songs, albums: Music.albums, artists: Music.artists}); // What the typed words found
                harnessRoot.settle(search);
                harnessRoot.log("music headings", ["Songs", "Albums", "Artists"].map(text => harnessRoot.headingStyle(harnessRoot.textItem(search, text))));
            } catch (error) {
                harnessRoot.fail(error);
            }
            console.log("TEST load ok: true");
            Qt.quit();
        }
    }
    function fail(error) {
        console.log("TEST error: " + JSON.stringify(String(error) + " " + error.stack));
        console.log("TEST load ok: true");
        Qt.quit();
    }
    function measure() {
        harnessRoot.settle(popup.contentItem);
        harnessRoot.settle(watchPopup.contentItem);
        harnessRoot.settle(wide);
        harnessRoot.settle(narrow);
        const card = popup.contentItem;
        const readShelf = harnessRoot.shelfCovers(harnessRoot.find(card, "readShelf"));
        const watchCard = watchPopup.contentItem;
        const watchShelf = harnessRoot.shelfCovers(harnessRoot.find(watchCard, "watchShelf"));
        harnessRoot.log("card", {
            read: harnessRoot.cover(readShelf[0]),
            watch: harnessRoot.cover(watchShelf[0]),
            heading: harnessRoot.heading(harnessRoot.textItem(card, "Continue reading")),
            shelfGap: harnessRoot.gap(harnessRoot.textItem(card, "Continue reading"), harnessRoot.find(readShelf[0], "coverPicture").parent),
            headings: [harnessRoot.textItem(watchCard, "Continue watching"), harnessRoot.textItem(card, "Continue reading")].map(item => harnessRoot.headingStyle(item)),
            search: harnessRoot.control(harnessRoot.find(card, "mediaSearch"))
        });
        harnessRoot.log("wide", harnessRoot.sidebar(wide));
        harnessRoot.log("narrow", harnessRoot.sidebar(narrow));
    }
}
'''


class PopupSidebarSizesTest(ShellHarnessTest):
    CONFIG = {'bar': {'jellyfin': {'enable': True}}}  # Watch's tab shows with Jellyfin; no address, nothing fetched
    SHELL = HARNESS
    KEPT_SERVICES = ShellHarnessTest.KEPT_SERVICES + ('LeftSidebar.qml', 'Library.qml', 'Jellyfin.qml', 'Downloads.qml', 'DjMusic.qml', 'Vikunja.qml', 'Music.qml', 'MprisController.qml')

    def run_once(self):
        self.stub_bar_popups()
        self.values = {key: json.loads(value) for key, value in self.run_harness().items() if key != 'load ok'}
        self.assertNotIn('error', self.values)

    def test_covers_are_the_cards_size_in_the_sidebar(self):
        card = self.values['card']
        self.assertEqual(card['read'], card['watch'])
        room = card['read']['room']
        self.assertEqual(room[:3], [12] * 3, 'a labelled plate 12 beside its text and over its picture')
        self.assertGreater(room[3], 12, 'under its meta line\'s baseline more, so a lowercase line with no descender reads as the top')
        self.assertEqual(card['read']['picture'][0], 113, 'four covers across the card\'s 524 column, each plate padded 12 round a label, plates meeting: (524 - 3 × 24) / 4')
        for width in ('wide', 'narrow'):
            for place in ('grid', 'shelf'):
                with self.subTest(width=width, place=place):
                    self.assertEqual(self.values[width][place], card['read'], 'cell, picture and caption as the Reading card\'s')
        for next_up in self.values['next up']:
            self.assertEqual(next_up, card['watch'])

    def test_headings_and_search_are_the_cards_size_in_the_sidebar(self):
        card = self.values['card']
        for width in ('wide', 'narrow'):
            with self.subTest(width=width):
                self.assertEqual(self.values[width]['heading'], card['heading'])
                self.assertEqual(self.values[width]['search']['height'], card['search']['height'])

    def test_the_sidebar_takes_as_many_of_those_covers_as_fit_edge_to_edge(self):
        wide, narrow = self.values['wide'], self.values['narrow']
        self.assertEqual([wide['columns'], narrow['columns']], [5, 3], 'as many of the card\'s covers as fit')
        for values in (wide, narrow):
            with self.subTest(columns=values['columns']):
                self.assertEqual(values['gridRow'], values['columns'])
                self.assertEqual(values['gridEdges'], [24, 24], 'the first column\'s cover on the left edge, the last column\'s on the right')
                self.assertEqual(values['shelfEdges'], [24, 24], 'the shelf\'s covers in view as the grid\'s')

    def test_every_section_heading_has_one_look(self):
        headings = (self.values['card']['headings'] + self.values['wide']['headings'] + self.values['narrow']['headings']
                    + self.values['watch headings'] + self.values['music headings'])
        self.assertNotIn(None, headings, 'every heading found')
        for heading in headings:
            self.assertEqual(heading, headings[0], 'family, size, weight and colour as the card\'s')

    def test_a_chip_row_is_as_far_from_what_follows_as_from_what_precedes_it(self):
        tokens = self.values['tokens']
        for width in ('wide', 'narrow'):
            with self.subTest(width=width):
                above, below = self.values[width]['chipGaps']
                self.assertEqual(above, tokens['sectionTitleGap'], 'sectionTitleGap from the heading')
                self.assertGreater(below, 0)
                self.assertEqual(below, above, 'a cover\'s plate, what shows under the pointer, as far below the chips as the heading above them')
        for width in ('wide', 'narrow'):
            with self.subTest(width=width):
                self.assertEqual(self.values[width]['shelfGap'], tokens['sectionTitleGap'], 'a shelf\'s covers sectionTitleGap below its heading')
        self.assertEqual(self.values['card']['shelfGap'], tokens['sectionTitleGap'], 'as the card\'s')
        above, below = self.values['music chip gaps']
        self.assertGreater(below, 0)
        self.assertEqual(below, above, 'Songs\' line as far below its chips as the tab\'s chips above them')

    def test_the_grids_rows_are_as_far_apart_as_its_columns(self):
        tokens = self.values['tokens']
        self.assertEqual(self.values['card']['read']['gaps'][:2], [tokens['imageLabelGap'], tokens['captionMetaGap']], 'picture to title, title to its line')
        for width in ('wide', 'narrow'):
            with self.subTest(width=width):
                gaps = self.values[width]['rowGap']
                self.assertGreaterEqual(gaps['across'], tokens['coverGap'], 'covers at least coverGap apart')
                grid = self.values[width]['grid']
                # From the meta line's baseline, where its letters stand: the plate's bottom is measured from there. The
                # plates meet down as across: one plate's room under its letters, then the next one's 12 over its cover.
                below = gaps['down'] - sum(grid['gaps'][:2]) - grid['captionHeight'] - grid['captionBaseline']
                plates = grid['room'][3] + grid['room'][2]
                self.assertAlmostEqual(below, plates + gaps['across'] - 2 * grid['room'][0], delta=1, msg='from a meta line\'s letters to the cover under it, plate meeting plate, as across')


if __name__ == '__main__':
    unittest.main()
