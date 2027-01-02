#!/usr/bin/env python3
"""The left sidebar's Read and Watch tabs (sidebarLeft/read/ReadTab.qml, watch/WatchTab.qml) in isolated, offscreen
Quickshell on the library's fixture data: what each tab shows, Read's search, Read later and filters by library and
collection, its collections' See all page, a series' and a video's page opened in the tab and closed again, the media
card's words taken into the tab's search, a page kept until the sidebar has slid away and there still if it opens
again before that, a waiting request
answered from its row with its buttons inside it, and the tab whole again once a chip or the search has faded it
through. With the
fixture on, nothing is fetched or written (library.py's own tests cover that).

Run with: python3 tests/run.py sidebar_read_watch
"""
import json
import unittest

from shell_harness import ShellHarnessTest

HARNESS = '''//@ pragma UseQApplication
//@ pragma Env QT_QUICK_CONTROLS_STYLE=Basic

import qs
import qs.modules.common
import qs.services
import qs.modules.common.functions
import qs.modules.ii.sidebarLeft
import QtQuick
import QtTest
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
    function visibleText(item) {
        if (!item.visible)
            return [];
        const text = typeof item.text === "string" && item.text.length > 0 && item.iconSize === undefined ? [item.text] : [];
        for (const child of item.children)
            text.push(...harnessRoot.visibleText(child));
        return text;
    }
    function log(name, value) {
        console.log("TEST " + name + ": " + JSON.stringify(value));
    }
    function menuOf(tab) {
        for (let i = 0; i < tab.data.length; i++)
            if (tab.data[i].objectName === "itemMenu")
                return tab.data[i];
        return null;
    }

    TestCase { id: keys; when: false }
    function coverOf(tab, name) {
        const shelf = harnessRoot.find(tab, name);
        shelf.view.forceLayout();
        return shelf.view.itemAtIndex(0);
    }
    function menuAt(tab, name) { // As a right click on its first cover
        harnessRoot.coverOf(tab, name).menuRequested();
    }
    function pageOf(tab, name) {
        harnessRoot.menuAt(tab, name);
        harnessRoot.menuOf(tab).choose(harnessRoot.menuOf(tab).entries.find(entry => entry.text === "Open its page"));
    }
    property int plays: 0
    Connections {
        target: Library
        function onPlaying() { harnessRoot.plays++; }
    }
    // Enter on its first cover: how often something played, and whether the sidebar and a page are open after it
    function enter(tab, name, pageOpen) {
        LeftSidebar.open(tab.objectName === "readTab" ? "read" : "watch");
        harnessRoot.plays = 0;
        KeyNav.focus(harnessRoot.coverOf(tab, name));
        keys.keyClick(Qt.Key_Return);
        KeyNav.shown = false;
        return [harnessRoot.plays, GlobalStates.sidebarLeftOpen, pageOpen()];
    }
    // A window, as the sidebar has: a layout lays a change out again only in a frame's polish pass, which a bare Item
    // never gets. At the narrow sidebar's width, the least room a row has.
    FloatingWindow {
        implicitWidth: Appearance.sizes.sidebarWidth - Appearance.sizes.hyprlandGapsOut - Appearance.sizes.elevationMargin
        implicitHeight: 900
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
            Library.libraries = [{id: 1, name: "Manga"}, {id: 2, name: "Libros"}];
            Library.series = [{seriesId: 7, libraryId: 1, title: "Bleach", subtitle: "Manga", cover: "", progress: 0.5, url: "https://kavita.example/s/7"},
                              {seriesId: 9, libraryId: 2, title: "Dune", subtitle: "Libros", cover: "", progress: 0.2, url: "https://kavita.example/s/9"},
                              {seriesId: 11, libraryId: 1, title: "Berserk", subtitle: "Manga", cover: "", progress: 0, url: "https://kavita.example/s/11"}];
            Library.continueReading = [{seriesId: 7, libraryId: 1, title: "Bleach", subtitle: "Vol. 3", cover: "", progress: 0.5, url: "https://kavita.example/r/7"}];
            Library.collections = [{id: 1, title: "Cosmere", cover: "", seriesIds: [9]}];
            Library.later = [11];
            Library.watch.succeed(true);
            Library.resume = [{itemId: "ep7", title: "Mindhunter", subtitle: "S2E7", cover: "", progress: 0.3, kind: "Episode", url: "https://jellyfin.example/ep7"}];
            Library.nextUp = [{itemId: "ep8", title: "Arcane", subtitle: "S1E2", cover: "", progress: 0, kind: "Episode", url: "https://jellyfin.example/ep8"}];
            Fixture.videos = [];
            WatchLibrary.refresh();
            Library.calendar = {state: "ok", error: "", items: [{title: "La bola negra", subtitle: "Film", date: "2026-12-02T00:00:00Z", source: "radarr"}]};
            Library.requests = {state: "ok", error: "", items: [{id: 4, title: "Frieren", subtitle: "Pending", status: "pending", year: "2023", kind: "tv"},
                                                              {id: 5, title: "Night Train", subtitle: "Available", status: "available", year: "1977", kind: "movie"}]};
            WatchRequests.load.succeed(true);
            WatchRequests.items = [FixtureRequests.item({request: 4, title: "Frieren", state: "pending"}), FixtureRequests.item({request: 6, title: "Low Water", state: "missing"})];
            LeftSidebar.open("read");
            step.start();
        }
    }
    // Each step reads what the last one changed once it has faded through (FadeThrough: out, then in).
    property int at: 0
    property var steps: [
        () => {
            const read = harnessRoot.find(content, "readTab");
            harnessRoot.log("read", harnessRoot.visibleText(read));
            harnessRoot.log("continue shelf", harnessRoot.find(read, "continueShelf").items.map(item => item.title));
            harnessRoot.log("later", read.laterSeries.map(item => item.title));
            read.setFilter({kind: "library", id: 1, title: "Manga"});
        },
        () => {
            const read = harnessRoot.find(content, "readTab");
            harnessRoot.log("manga", read.filteredSeries.map(item => item.title));
            KeyNav.focus(harnessRoot.find(read, "filterAll"));
            keys.keyClick(Qt.Key_Right);
            keys.keyClick(Qt.Key_Right);
            harnessRoot.log("keyed", [harnessRoot.find(read, "readLibrary").view.listing.split("\\n").slice(2), harnessRoot.find(read, "libraryResults").opacity]);
            KeyNav.shown = false;
            harnessRoot.find(read, "collectionRow").tapped();
        },
        () => {
            const read = harnessRoot.find(content, "readTab");
            harnessRoot.log("collection", [read.filter.title, read.filteredSeries.map(item => item.title)]);
            harnessRoot.find(read, "readSearch").text = "ber";
            harnessRoot.log("typed", [read.searching, harnessRoot.find(read, "readViews").transform.length]);
        },
        () => {
            const read = harnessRoot.find(content, "readTab");
            harnessRoot.log("search", harnessRoot.visibleText(read));
            const clear = harnessRoot.find(read, "searchClear");
            harnessRoot.clearShown = clear.visible;
            clear.clicked();
        },
        () => {
            const read = harnessRoot.find(content, "readTab");
            const clear = harnessRoot.find(read, "searchClear");
            harnessRoot.log("clear", [harnessRoot.clearShown, harnessRoot.find(read, "readSearch").text, read.words, clear.visible]);
            harnessRoot.log("at rest", ["readViews", "libraryResults"].map(name => harnessRoot.find(read, name)).map(item => [item.opacity, item.transform.length]));
            // Past the first few collections, See all opens a page of them all
            Library.collections = [Library.collections[0], ...["Amber Shore", "Brass Hollow", "Cinder Vale", "Dust Lantern", "Ember Reach", "Frost Mile"]
                .map((title, n) => ({id: 20 + n, title: title, cover: "", seriesIds: []}))];
            const seeAll = harnessRoot.find(read, "seeAll");
            harnessRoot.log("see all row", [seeAll.visible, seeAll.label, harnessRoot.visibleText(read).filter(text => ["Cosmere", "Ember Reach", "Frost Mile"].includes(text))]);
            seeAll.tapped();
        },
        () => {
            const read = harnessRoot.find(content, "readTab");
            const page = harnessRoot.find(read, "collectionsPage");
            harnessRoot.log("collections page", [page.visible, harnessRoot.find(read, "readFlick").visible, harnessRoot.visibleText(page)]);
            harnessRoot.find(page, "back").clicked();
        },
        () => {
            const read = harnessRoot.find(content, "readTab");
            harnessRoot.log("back from collections", [harnessRoot.find(read, "collectionsPage").visible, harnessRoot.find(read, "readFlick").visible]);
            read.collectionsOpen = true;
        },
        () => {
            const read = harnessRoot.find(content, "readTab");
            const page = harnessRoot.find(read, "collectionsPage");
            const pageRows = [];
            const walk = item => { if (item.objectName === "collectionRow" && item.label === "Frost Mile") pageRows.push(item); for (const child of item.children) walk(child); };
            walk(page);
            pageRows[0].tapped();
            harnessRoot.log("collection from its page", [read.filter.title, read.collectionsOpen]);
            read.setFilter(null);
            read.collectionsOpen = true;
        },
        () => {
            const read = harnessRoot.find(content, "readTab");
            GlobalStates.sidebarLeftOpen = false; // Mid-page: the page stays as the sidebar slides away
            harnessRoot.log("closing on its page", [harnessRoot.find(read, "collectionsPage").visible, harnessRoot.find(read, "readFlick").visible]);
        },
        () => {
            const read = harnessRoot.find(content, "readTab");
            harnessRoot.log("closed on its page", [harnessRoot.find(read, "collectionsPage").visible, harnessRoot.find(read, "readFlick").visible]);
            LeftSidebar.open("read");
            harnessRoot.find(read, "bookRow").tapped();
        },
        () => { // Closed on a book and opened again before it's gone: the book, until the Reading card's words ask for the results
            const read = harnessRoot.find(content, "readTab");
            const bookPage = harnessRoot.find(read, "bookPage");
            GlobalStates.sidebarLeftOpen = false;
            const closing = bookPage.visible;
            LeftSidebar.open("read");
            const turnedBack = bookPage.visible;
            GlobalStates.sidebarLeftOpen = false;
            Library.query = "ber";
            LeftSidebar.open("read");
            harnessRoot.log("book as it closes", [closing, turnedBack, bookPage.visible, Library.bookAsked, harnessRoot.find(read, "readSearch").text]);
            harnessRoot.find(read, "readSearch").text = "";
        },
        () => {
            const read = harnessRoot.find(content, "readTab");
            const readMenu = harnessRoot.menuOf(read);
            read.bookMenu(harnessRoot.find(read, "more"), Library.series[0], false);
            const readOpened = readMenu.shown;
            const known = LeftSidebar.openMenu === readMenu;
            GlobalStates.sidebarLeftOpen = false;
            harnessRoot.log("read menu", [readOpened, readMenu.shown]);
            harnessRoot.log("open menu known", [known, LeftSidebar.openMenu]);
            LeftSidebar.open("read");
            const row = harnessRoot.find(read, "bookRow");
            row.tapped();
            const bookPage = harnessRoot.find(read, "bookPage");
            harnessRoot.log("row opens", [GlobalStates.sidebarLeftOpen, read.bookOpen, Library.bookAsked === row.modelData.seriesId,
                bookPage.title === row.modelData.title, Library.bookPage.state]);
            harnessRoot.find(bookPage, "backButton").clicked();
            harnessRoot.log("book back", [read.bookOpen, Library.bookAsked]);
            // The Reading card takes the page over while the tab's shows, and lets it go as it closes: the tab's own again
            row.tapped();
            Library.openBook(9);
            Library.closeBook();
            harnessRoot.log("tab page asked again", [read.bookOpen, Library.bookAsked === row.modelData.seriesId]);
            read.closeBook(true);
            // The card's page of the series the tab once had open isn't the tab's to close as the tab goes
            Library.openBook(row.modelData.seriesId);
            read.closeBook(true);
            harnessRoot.log("card page kept", Library.bookAsked === row.modelData.seriesId);
            Library.closeBook();

            LeftSidebar.open("watch");
            Library.query = "frieren";
        },
        () => {
            const watch = harnessRoot.find(content, "watchTab");
            harnessRoot.log("query", [harnessRoot.find(watch, "watchSearch").text, Library.query]);
            harnessRoot.find(watch, "watchSearch").text = "";
        },
        () => {
            const watch = harnessRoot.find(content, "watchTab");
            harnessRoot.log("watch", harnessRoot.visibleText(watch));
            harnessRoot.log("next up shelf", harnessRoot.find(watch, "nextUpShelf").items.map(item => item.title));
            const request = harnessRoot.find(watch, "waitingRequest");
            const approve = harnessRoot.find(request, "approve");
            harnessRoot.log("request row", [request.width, Math.round(approve.mapToItem(request, approve.width, 0).x)]);
            harnessRoot.find(watch, "approve").clicked();
            harnessRoot.log("answered", [Library.requests.items[0].status, harnessRoot.find(watch, "waiting").open.length, harnessRoot.find(watch, "waitingRequest") === request,
                harnessRoot.find(request, "answer").visible && harnessRoot.find(request, "answer").text]);
            ForkConfig.options.bar.jellyfin.seerrUrl = "https://seerr.example";
            harnessRoot.find(watch, "watchSearch").text = "arrival";
        },
        () => {
            const watch = harnessRoot.find(content, "watchTab");
            Library.searched.succeed([{title: "Arrival", subtitle: "2016", kind: "film", itemId: "arrival", url: "https://jellyfin.example/arrival"}]);
            Library.answeredWords = ""; // Other words typed: their answer is on its way
            Library.searched.begin();
            harnessRoot.log("search on its way", harnessRoot.visibleText(watch).filter(text => ["Arrival", "Searching…", "Search needs the server"].includes(text) || text.startsWith("Nothing called")));
            Library.searched.succeed([]); // What Jellyfin answered for the words, as the search's wait ends: nothing
            Library.answeredWords = "arrival";
            harnessRoot.find(watch, "watchSearch").accepted();
            Library.seerrState = "ok";
            Library.seerrFound = [{tmdbId: 7, kind: "tv", title: "Arrival", year: "2016", status: ""}];
            harnessRoot.find(harnessRoot.find(watch, "asking"), "ask").clicked();
            harnessRoot.log("seerr", [Library.seerrWords, harnessRoot.visibleText(watch).filter(text => ["Arrival", "Series · 2016", "Already asked for"].includes(text))]);
            harnessRoot.find(watch, "watchSearch").text = "";
        },
        () => {
            const watch = harnessRoot.find(content, "watchTab");
            Jellyfin.continuing = [{itemId: "ep7", name: "Mindhunter", progress: 0.3, image: "", url: "https://jellyfin.example/ep7"}]; // What the fixture's page reads
            harnessRoot.pageOf(watch, "resumeShelf");
            const itemPage = harnessRoot.find(watch, "itemPage");
            harnessRoot.log("video opens", [GlobalStates.sidebarLeftOpen, watch.itemOpen, Library.itemAsked?.itemId, itemPage.title, Library.itemPage.state, itemPage.visible]);
            watch.closeItem(true); // As Escape does
            harnessRoot.log("video back", [watch.itemOpen, Library.itemAsked]);
            const watchMenu = harnessRoot.menuOf(watch);
            harnessRoot.menuAt(watch, "resumeShelf");
            const watchOpened = watchMenu.shown;
            LeftSidebar.open("read");
            harnessRoot.log("watch menu", [watchOpened, watchMenu.shown]);
            LeftSidebar.open("watch");
            for (const shelf of ["resumeShelf", "nextUpShelf"])
                harnessRoot.log(shelf + " enter", harnessRoot.enter(watch, shelf, () => watch.itemOpen));
            harnessRoot.log("continueShelf enter", harnessRoot.enter(harnessRoot.find(content, "readTab"), "continueShelf", () => harnessRoot.find(content, "readTab").bookOpen));
            LeftSidebar.open("watch");
            Fixture.videos = [{itemId: "ep7", genres: [], played: false, title: "Mindhunter", subtitle: "2017", cover: "", progress: 0, kind: "Series", url: "https://jellyfin.example/ep7"}];
            WatchLibrary.refresh();
        },
        () => { // A cover that carries on with nothing opens its page
            const watch = harnessRoot.find(content, "watchTab");
            harnessRoot.find(watch, "libraryCover").activated();
            harnessRoot.log("library click", [watch.itemOpen, GlobalStates.sidebarLeftOpen]);
            watch.closeItem(true);
            harnessRoot.pageOf(watch, "resumeShelf");
        },
        () => {
            GlobalStates.sidebarLeftOpen = false;
            harnessRoot.log("video as it closes", [harnessRoot.find(content, "itemPage").visible, Library.itemAsked?.itemId]);
        },
        () => {
            harnessRoot.log("video once closed", [harnessRoot.find(content, "itemPage").visible, Library.itemAsked]);
            LeftSidebar.open("read");
        },
        () => { // A book whose answer is on its way: let go as the sidebar closes, asked for again as it opens before it's gone
            Fixture.active = false;
            harnessRoot.find(content, "readTab").openBook({seriesId: 9, title: "Dune"});
            GlobalStates.sidebarLeftOpen = false;
            harnessRoot.log("waiting book as it closes", [harnessRoot.find(content, "bookPage").visible, Library.bookPage.state]);
            LeftSidebar.open("read");
        },
        () => {
            if (Library.bookPage.state === "loading" && harnessRoot.waits++ < 20) { // As long as a slow machine takes to answer
                harnessRoot.at--;
                return;
            }
            harnessRoot.log("waiting book turned back", [harnessRoot.find(content, "bookPage").visible, Library.bookPage.state]);
            console.log("TEST load ok: true");
            Qt.quit();
        }
    ]
    property bool clearShown: false
    property int waits: 0
    StepTimer {
        id: step
        interval: 500 // Past a fade through, and past the Watch search's own wait
        onFired: harnessRoot.steps[harnessRoot.at++]()
    }
}
'''


# Stands in for library.py for the one page asked for off the fixture; nothing else answers
LIBRARY = '''import json, sys
if sys.argv[1] != "series":
    sys.exit(1)
print(json.dumps({"state": "ok", "item": {"seriesId": 9, "title": "Dune", "writers": [], "genres": [], "year": "2021",
    "pages": 200, "pagesRead": 40, "progress": 0.2, "read": False}, "parts": []}))
'''


# Read and Watch while Kavita and Jellyfin load, answer and then can't be reached
STATES_HARNESS = HARNESS.split('    Timer {')[0] + """    function say(name) {
        harnessRoot.log(name, harnessRoot.visibleText(harnessRoot.find(content, LeftSidebar.tab + "Tab")));
    }
    property int step: 0
    readonly property var steps: [
        () => { Fixture.active = true; LeftSidebar.open("read"); Library.read.clear(); Library.read.begin(); Library.shelves.begin(); },
        () => {
            harnessRoot.say("read loading");
            Library.read.succeed(true);
            Library.series = [{seriesId: 11, libraryId: 1, title: "Berserk", subtitle: "Manga", cover: "", progress: 0, url: ""}];
            Library.shelves.succeed(true);
        },
        () => {
            harnessRoot.say("nothing saved");
            Library.later = [11];
            [Library.read, Library.shelves].forEach(load => { load.succeed(true); load.fail("unreachable", "no answer from the server"); });
        },
        () => { harnessRoot.say("read lost"); Library.watch.clear(); Library.watch.begin(); Library.resume = []; LeftSidebar.open("watch"); },
        () => {
            harnessRoot.say("watch loading");
            Library.resume = [{itemId: "a", title: "Severance", subtitle: "S1E2", cover: "", progress: 0.4, kind: "Episode", url: ""}];
            Library.watch.succeed(true);
            Library.watch.fail("unreachable", "no answer from the server");
        },
        () => { harnessRoot.say("watch lost"); console.log("TEST load ok: true"); Qt.quit(); },
    ]
    StepTimer {
        interval: 300
        running: Config.ready && harnessRoot.step < harnessRoot.steps.length
        onFired: harnessRoot.steps[harnessRoot.step++]()
    }
}
"""


# Watch from the keyboard, as what has the focus goes
FOCUS_HARNESS = HARNESS.split('    Timer {')[0] + """    function where() {
        for (let node = content.Window.activeFocusItem; node; node = node.parent)
            if (node.objectName.length > 0)
                return node.objectName;
        return "";
    }
    readonly property var watch: harnessRoot.find(content, "watchTab")
    property int step: 0
    readonly property var steps: [
        () => {
            Fixture.active = true;
            LeftSidebar.open("watch");
            ForkConfig.options.bar.jellyfin.seerrUrl = "https://seerr.example";
            Library.requests = {state: "ok", items: [1, 2].map(id => ({id, title: "Film " + id, year: "2026", kind: "movie", status: "pending"}))};
        },
        () => { KeyNav.focus(harnessRoot.find(harnessRoot.watch, "waitingAll").plate); harnessRoot.log("on the waiting", harnessRoot.where()); },
        () => Library.requests = {state: "ok", items: []},
        () => {
            harnessRoot.log("all answered elsewhere", harnessRoot.where());
            Library.requests = {state: "ok", items: [{id: 3, title: "Film 3", year: "2026", kind: "movie", status: "pending"}]};
        },
        () => { KeyNav.focus(harnessRoot.find(harnessRoot.watch, "approve")); keys.keyClick(Qt.Key_Space); },
        () => {
            harnessRoot.log("answered from the keyboard", [Library.requests.items[0].status, harnessRoot.where()]);
            Library.requests = {state: "ok", items: []};
            WatchRequests.items = [];
            ForkConfig.options.bar.jellyfin.seerrUrl = "";
            Library.nextUp = [];
            Fixture.videos = [];
            WatchLibrary.refresh();
            Library.calendar = {state: "ok", items: []};
            Library.resume = [{itemId: "a", title: "Severance", subtitle: "S1E2", cover: "", progress: 0.4, kind: "Episode", url: ""}];
        },
        () => { KeyNav.focus(harnessRoot.coverOf(harnessRoot.watch, "resumeShelf")); harnessRoot.log("stops", KeyNav.under(harnessRoot.watch, KeyNav.isStop).length); },
        () => Library.resume = [],
        () => { harnessRoot.log("the last cover gone", harnessRoot.where()); console.log("TEST load ok: true"); Qt.quit(); },
    ]
    StepTimer {
        interval: 300
        running: Config.ready && harnessRoot.step < harnessRoot.steps.length
        onFired: harnessRoot.steps[harnessRoot.step++]()
    }
}
"""


class SidebarReadWatchTest(ShellHarnessTest):
    CONFIG = {'bar': {'jellyfin': {'enable': True}}}  # Watch's tab shows with Jellyfin; no address, nothing fetched
    SHELL = HARNESS
    KEPT_SERVICES = ShellHarnessTest.KEPT_SERVICES + ('LeftSidebar.qml', 'Library.qml', 'Jellyfin.qml', 'Downloads.qml', 'DjMusic.qml', 'Vikunja.qml',
                                                      'Music.qml', 'MprisController.qml')  # The Music page is made in the background too

    def run_once(self):
        (self.config / 'scripts/homeserver/library.py').write_text(LIBRARY)
        self.values = {key: json.loads(value) for key, value in self.run_harness().items() if key != 'load ok'}

    def test_read_shows_continue_later_collections_and_all(self):
        read = self.values['read']
        for text in ('Search books and manga', 'Continue reading', 'Read later', 'Berserk', 'Collections', 'Cosmere', 'Library', 'All', 'Manga', 'Libros'):
            self.assertIn(text, read)
        self.assertEqual(read.count('All'), 1, 'the chip, and not the heading over it too')
        self.assertEqual(self.values['continue shelf'], ['Bleach'])
        self.assertEqual(self.values['later'], ['Berserk'])

    def test_a_books_row_opens_its_page_in_the_tab_and_back_returns(self):
        self.assertEqual(self.values['row opens'], [True, True, True, True, 'ok'],
                         "a tap opens the series' page in the tab (the sidebar stays), headed with its name")
        self.assertEqual(self.values['book back'], [False, None], "the back arrow returns to the list and lets the page go")

    def test_the_card_and_the_tab_share_the_page_without_closing_each_others(self):
        self.assertEqual(self.values['tab page asked again'], [True, True], "the card closing gives the tab its own page back")
        self.assertTrue(self.values['card page kept'], "a tab with no page open leaves the card's alone")

    def test_a_videos_row_opens_its_page_in_the_tab_and_back_returns(self):
        self.assertEqual(self.values['video opens'], [True, True, 'ep7', 'Mindhunter', 'ok', True])
        self.assertEqual(self.values['video back'], [False, None])

    def test_read_filters_by_library_and_collection(self):
        self.assertEqual(self.values['manga'], ['Bleach', 'Berserk'])
        self.assertEqual(self.values['collection'], ['Cosmere', ['Dune']])

    def test_a_library_the_arrows_pick_shows_at_once(self):
        self.assertEqual(self.values['keyed'], [['library', '2'], 1])

    def test_read_search_lists_the_matching_series_alone(self):
        search = self.values['search']
        self.assertIn('In your library', search)
        self.assertIn('Berserk', search)
        self.assertNotIn('Continue reading', search)
        self.assertNotIn('Bleach', search)

    # An action from the keyboard doesn't wait on motion: the first letter shows the results at once, fading them in
    # where they are, rather than fading the shelves out first and the results in rising.
    def test_typing_swaps_to_the_results_at_once(self):
        self.assertEqual(self.values['typed'], [True, 0])

    # A tab left faded is blank, and a transform left on takes its text off the pixel grid (DESIGN.md, Motion).
    def test_after_a_chip_and_the_search_change_the_tab_rests_whole(self):
        self.assertEqual(self.values['at rest'], [[1, 0], [1, 0]])

    def test_the_search_clears_from_its_button(self):
        self.assertEqual(self.values['clear'], [True, '', '', False],
                         'the clear button shows with text, empties the search and the list, then goes')

    def test_watch_takes_the_cards_words(self):
        self.assertEqual(self.values['query'], ['frieren', ''])

    def test_watch_shows_what_waits_then_the_rest(self):
        watch = self.values['watch']
        for text in ('Frieren', 'Approve', 'Decline', 'Continue watching', 'Mindhunter', 'Next up',
                     'This week', 'La bola negra', 'Requests', '1 not here yet'):
            self.assertIn(text, watch)
        self.assertNotIn('Night Train', watch, 'one answered is on the requests\' own page')
        order = [watch.index(text) for text in ('Frieren', 'Continue watching', 'Requests', 'Next up')]
        self.assertEqual(order, sorted(order), 'what waits for a yes first, then what you were in the middle of')
        self.assertNotIn('Recently added', watch, 'an empty shelf hides')
        self.assertEqual(self.values['next up shelf'], ['Arcane'])

    def test_a_rows_menu_closes_with_its_tab(self):
        self.assertEqual(self.values['read menu'], [True, False], "Read's menu goes as the sidebar closes")
        self.assertEqual(self.values['watch menu'], [True, False], "Watch's menu goes as another tab shows")
        self.assertEqual(self.values['open menu known'], [True, None],
                         'the sidebar knows a menu is open, so a click outside closes it first, and forgets it once it goes')

    # As Settings' "See all apps": a page of every collection in the tab's place, whose back arrow comes back
    def test_see_all_collections_opens_their_page_and_back_returns(self):
        visible, label, shown = self.values['see all row']
        self.assertTrue(visible)
        self.assertEqual(label, 'See all 7')
        self.assertEqual(sorted(set(shown)), ['Cosmere'], 'the summary shows the first few, not the rest')
        page_visible, summary_visible, page_text = self.values['collections page']
        self.assertEqual([page_visible, summary_visible], [True, False])
        self.assertIn('Collections', page_text)
        self.assertIn('7 collections', page_text)
        for title in ('Cosmere', 'Amber Shore', 'Ember Reach', 'Frost Mile'):
            self.assertIn(title, page_text)
        self.assertEqual(self.values['back from collections'], [False, True])

    def test_a_collection_on_its_page_shows_its_series(self):
        self.assertEqual(self.values['collection from its page'], ['Frost Mile', False])

    def test_closing_the_sidebar_on_the_collections_page_keeps_it_until_the_slide_has_ended(self):
        self.assertEqual(self.values['closing on its page'], [True, False], self.values)
        self.assertEqual(self.values['closed on its page'], [False, True], self.values)

    def test_a_book_stays_as_the_sidebar_closes_and_opens_again_until_the_cards_words_come(self):
        self.assertEqual(self.values['book as it closes'], [True, True, False, None, 'ber'], self.values)

    def test_a_video_stays_until_the_slide_has_ended(self):
        self.assertEqual(self.values['video as it closes'], [True, 'ep7'], self.values)
        self.assertEqual(self.values['video once closed'], [False, None], self.values)

    def test_a_book_still_on_its_way_comes_when_the_sidebar_opens_again_before_it_is_gone(self):
        self.assertEqual(self.values['waiting book as it closes'], [True, 'loading'], self.values)
        self.assertEqual(self.values['waiting book turned back'], [True, 'ok'], self.values)

    # Its year and kind under its title leave Approve and Decline the room they need at the sidebar's width
    def test_a_waiting_request_keeps_its_buttons_inside_its_row(self):
        width, approve_end = self.values['request row']
        self.assertGreater(width, 0)
        self.assertLessEqual(approve_end, width)

    def test_a_request_is_answered_from_its_row(self):
        self.assertEqual(self.values['answered'], ['requested', 0, True, 'Approved'], 'its row stays, with the answer')

    def test_enter_on_a_cover_carries_on(self):
        for shelf in ('resumeShelf', 'nextUpShelf'):
            self.assertEqual(self.values[f'{shelf} enter'], [1, False, False], 'it plays and the sidebar leaves, with no page')
        self.assertEqual(self.values['continueShelf enter'], [0, False, False], 'the book opens and the sidebar leaves, with no page')

    def test_a_click_on_any_other_cover_opens_its_page(self):
        self.assertEqual(self.values['library click'], [True, True])

    def test_a_search_on_its_way_keeps_the_last_results(self):
        self.assertEqual(self.values['search on its way'], ['Arrival', 'Searching…'], 'the film found stays, and nothing says "Nothing called" meanwhile')

    def test_a_search_with_nothing_found_asks_seerr(self):
        self.assertEqual(self.values['seerr'], ['arrival', ['Arrival', 'Series · 2016', 'Already asked for']])


class SidebarReadWatchStatesTest(ShellHarnessTest):
    CONFIG = SidebarReadWatchTest.CONFIG
    SHELL = STATES_HARNESS
    KEPT_SERVICES = SidebarReadWatchTest.KEPT_SERVICES

    def run_once(self):
        self.values = {key: json.loads(value) for key, value in self.run_harness().items() if key != 'load ok'}

    def test_a_first_load_is_not_called_empty(self):
        self.assertIn('Loading…', self.values['read loading'])
        self.assertNotIn('Nothing half read', self.values['read loading'])
        self.assertIn('Loading…', self.values['watch loading'])
        self.assertNotIn('Nothing half watched', self.values['watch loading'])

    def test_read_later_shows_only_what_is_saved(self):
        for state in ('read loading', 'nothing saved'):
            self.assertNotIn('Read later', self.values[state])
        self.assertIn('Read later', self.values['read lost'])

    def test_lists_from_before_stay_with_since_when_and_why(self):
        for tab, item, app in (('read', 'Berserk', 'Kavita'), ('watch', 'Severance', 'Jellyfin')):
            texts = self.values[f'{tab} lost']
            self.assertIn(item, texts)
            self.assertIn(f"Can't reach {app}", texts)
            self.assertIn('no answer from the server', texts)
            self.assertTrue([text for text in texts if text.startswith("Couldn't refresh · from ")], texts)


class WatchFocusTest(ShellHarnessTest):
    """Watch from the keyboard, as the row, the buttons or the cover with the focus go."""
    CONFIG = SidebarReadWatchTest.CONFIG
    SHELL = FOCUS_HARNESS
    KEPT_SERVICES = SidebarReadWatchTest.KEPT_SERVICES

    def run_once(self):
        self.values = {key: json.loads(value) for key, value in self.run_harness().items() if key != 'load ok'}

    def test_the_waiting_row_gone_with_its_section_leaves_the_focus_on_the_next_row(self):
        self.assertEqual(self.values['on the waiting'], 'waitingAll')
        self.assertEqual(self.values['all answered elsewhere'], 'requestsRow')

    def test_a_request_answered_from_the_keyboard_keeps_the_focus_on_its_row(self):
        self.assertEqual(self.values['answered from the keyboard'], ['requested', 'waitingRequest'])

    def test_the_last_cover_gone_leaves_the_focus_on_the_search(self):
        self.assertEqual(self.values['stops'], 1, 'the cover is all there is to land on')
        self.assertEqual(self.values['the last cover gone'], 'watchSearch')


if __name__ == '__main__':
    unittest.main()
