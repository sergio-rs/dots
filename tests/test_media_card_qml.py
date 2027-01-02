#!/usr/bin/env python3
"""The Reading and Watching pills and their cards (ReadingPopup.qml, WatchingPopup.qml), in isolated, offscreen
Quickshell (tests/shell_harness.py) on the library's fixture data: both pills load, each card holds its own sections
and none of the other's, what each item's menu offers, that its entries act on the item (Read later, off Continue
reading or watching, the left sidebar on its tab), each waiting request answered on its own row, and each search's
results with its words carried to its own tab's search. The writes themselves
are library.py's (test_library_fetcher.py); with the fixture on, nothing runs. MediaCardWritesTest runs the menus'
Mark as unread and unwatched and a stuck download's Remove against stand-ins of library.py and homeserver.py that
only log what they were asked.

Run with: python3 tests/run.py media_card
"""
import json
import unittest

from shell_harness import ShellHarnessTest

HARNESS = '''//@ pragma UseQApplication
//@ pragma Env QT_QUICK_CONTROLS_STYLE=Basic
import qs
import qs.modules.common
import qs.modules.ii.bar.homeserver
import qs.services
import QtQuick
import Quickshell

ShellRoot {
    id: harnessRoot
    ReadingPopup {
        id: popup
        hoverTarget: Item {}
    }
    WatchingPopup {
        id: watching
        hoverTarget: Item {}
    }
    ReadingBar { id: readingPill }
    WatchingBar { id: watchingPill }
    function visibleText(item) {
        if (!item.visible)
            return [];
        const text = typeof item.text === "string" && item.text.length > 0 && item.iconSize === undefined ? [item.text] : [];
        for (const child of item.children)
            text.push(...harnessRoot.visibleText(child));
        return text;
    }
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
    // What a frame does for the shelves' ListViews, which draw a model's new rows then: the harness has no window,
    // so no frame comes.
    function settle(item) {
        if (typeof item.forceLayout === "function")
            item.forceLayout();
        for (const child of item.children)
            harnessRoot.settle(child);
    }
    // Each row shown as a container of a segmented group: its label and its top and bottom corners
    function segments(item) {
        if (!item.visible)
            return [];
        const found = item.popupSegment === true && item.segmented ? [[item.label, item.segmentTopRadius, item.segmentBottomRadius]] : [];
        for (const child of item.children)
            found.push(...harnessRoot.segments(child));
        return found;
    }
    function texts(entries) {
        return entries.map(entry => entry.separator ? "---" : entry.submenu ? entry.text + " >" : entry.text);
    }
    function log(name, value) {
        console.log("TEST " + name + ": " + JSON.stringify(value));
    }
    Timer {
        interval: 200
        running: Config.ready
        onTriggered: {
            Fixture.active = true;
            Library.read.succeed(true);
            Library.series = [{seriesId: 7, libraryId: 1, title: "Bleach", subtitle: "Manga", cover: "", progress: 0.5, url: "https://kavita.example/s/7"},
                              {seriesId: 9, libraryId: 2, title: "Dune", subtitle: "Libros", cover: "", progress: 0.2, url: "https://kavita.example/s/9"}];
            Library.continueReading = [{seriesId: 7, libraryId: 1, title: "Bleach", subtitle: "Vol. 3", cover: "", progress: 0.5, url: "https://kavita.example/r/7"},
                                       {seriesId: 9, libraryId: 2, title: "Dune", subtitle: "Part 2", cover: "", progress: 0.2, url: "https://kavita.example/r/9"}];
            Library.collections = [{id: 1, title: "Cosmere", cover: "", seriesIds: [9]}, {id: 2, title: "Seinen", cover: "", seriesIds: [7]}];
            Library.later = [9];
            Library.requests = {state: "ok", error: "", items: [{id: 4, title: "One Piece", subtitle: "Pending", status: "pending", year: "1999", kind: "tv"},
                                                              {id: 5, title: "Night Train", subtitle: "Available", status: "available", year: "1977", kind: "movie"}]};
            Jellyfin.load.succeed(true);
            Jellyfin.continuing = [{itemId: "ep7", name: "Mindhunter", episode: "S2E7", progress: 0.3, image: "", url: "https://jellyfin.example/web/#/details?id=ep7"}];
            Jellyfin.watching = [{user: "Ana", device: "TV", series: "Severance", title: "Hello", episode: "S1E1", progress: 0.4, paused: false, left: 600}];
            popup.pinned = true;
            watching.pinned = true;
            harnessRoot.log("pills", [readingPill, watchingPill].map(pill => [pill.objectName, pill.implicitWidth > 0,
                pill.children.filter(child => child.hoverTarget === pill).map(child => child.name)]));

            const watchers = Downloads.watchers;
            popup.active = false;
            const readingClosed = Downloads.watchers;
            watching.active = false;
            const watchingClosed = Downloads.watchers;
            popup.active = true;
            watching.active = true;
            harnessRoot.log("download watchers", [readingClosed - watchers, watchingClosed - watchers, Downloads.watchers - watchers]);

            const bleach = Library.continueReading[0];
            harnessRoot.log("book menu", harnessRoot.texts(popup.bookEntries(bleach, true)));
            harnessRoot.log("book collections", harnessRoot.texts(popup.bookEntries(bleach, true).find(entry => entry.submenu).submenu));
            harnessRoot.log("later book menu", harnessRoot.texts(popup.bookEntries(Library.continueReading[1], true)));
            harnessRoot.log("found book menu", harnessRoot.texts(popup.bookEntries({seriesId: 7, libraryId: 1, title: "Bleach"}, false)));
            harnessRoot.log("video menu", harnessRoot.texts(watching.videoEntries(Jellyfin.continuing[0], true)));
            harnessRoot.settle(popup.contentItem);
            harnessRoot.settle(watching.contentItem);
            harnessRoot.log("reading card", harnessRoot.visibleText(popup.contentItem));
            harnessRoot.log("watching card", harnessRoot.visibleText(watching.contentItem));
            harnessRoot.log("shelves", [harnessRoot.find(watching.contentItem, "watchShelf").items.map(item => item.title),
                                        harnessRoot.find(popup.contentItem, "readShelf").items.map(item => item.title),
                                        harnessRoot.find(popup.contentItem, "laterShelf").items.map(item => item.title)]);
            harnessRoot.log("only their own", [harnessRoot.find(popup.contentItem, "watchShelf"), harnessRoot.find(popup.contentItem, "waitingRequest"),
                                               harnessRoot.find(watching.contentItem, "readShelf"), harnessRoot.find(watching.contentItem, "laterShelf")]
                                               .map(item => item !== null));

            popup.bookEntries(bleach, true).find(entry => entry.text === "Read later").action();
            harnessRoot.log("later after", Library.later);
            popup.bookEntries(bleach, true).find(entry => entry.text === "Remove from Continue reading").action();
            harnessRoot.log("on deck after", Library.continueReading.map(item => item.title));
            watching.videoEntries(Jellyfin.continuing[0], true).find(entry => entry.text === "Remove from Continue watching").action();
            harnessRoot.log("continuing after", Jellyfin.continuing.length);
            harnessRoot.settle(watching.contentItem);
            const request = harnessRoot.find(watching.contentItem, "waitingRequest");
            harnessRoot.find(request, "approve").clicked();
            harnessRoot.settle(watching.contentItem);
            harnessRoot.log("waiting after", [harnessRoot.find(watching.contentItem, "waiting").open.length, harnessRoot.find(request, "answer").visible && harnessRoot.find(request, "answer").text,
                                              harnessRoot.find(request, "approve").enabled, harnessRoot.find(watching.contentItem, "waitingRequest") === request]);
            watching.active = false;
            watching.active = true;
            harnessRoot.log("answered there once opened again", harnessRoot.find(watching.contentItem, "waitingRequest") !== null);

            watching.videoEntries(Jellyfin.continuing[0] ?? {itemId: "x", url: ""}, false).find(entry => entry.text === "Open in sidebar").action();
            harnessRoot.log("sidebar at", [GlobalStates.sidebarLeftOpen, LeftSidebar.tab]);
            GlobalStates.sidebarLeftOpen = false;

            // Past the four a card's width shows, its row takes every one, and its heading's See all opens its tab
            Jellyfin.continuing = Array.from({length: 6}, (_, i) => ({itemId: "e" + i, name: "Episode " + i, episode: "", progress: 0, image: "",
                url: "https://jellyfin.example/web/#/details?id=e" + i}));
            harnessRoot.settle(watching.contentItem);
            harnessRoot.log("long shelf", harnessRoot.find(watching.contentItem, "watchShelf").items.length);
            const tabLinks = [];
            for (const card of [popup, watching]) {
                card.pinned = true;
                harnessRoot.find(card.contentItem, "tabLink").clicked();
                tabLinks.push([GlobalStates.sidebarLeftOpen, LeftSidebar.tab]);
                GlobalStates.sidebarLeftOpen = false;
            }
            harnessRoot.log("tab links", tabLinks);

            popup.pinned = true;
            watching.pinned = true;
            Library.searched.succeed([{title: "Bleach", subtitle: "Manga", kind: "manga", seriesId: 7, libraryId: 1, url: ""},
                             {title: "Dune", subtitle: "Libros", kind: "book", seriesId: 9, libraryId: 2, url: ""},
                             {title: "Night Train", subtitle: "1977", kind: "film", itemId: "film", url: ""}]);
            popup.words = "night";
            watching.words = "night";
            harnessRoot.log("book search", harnessRoot.visibleText(popup.contentItem));
            harnessRoot.log("video search", harnessRoot.visibleText(watching.contentItem));
            popup.seeAll();
            harnessRoot.log("books see all", [Library.query, GlobalStates.sidebarLeftOpen, LeftSidebar.tab]);
            GlobalStates.sidebarLeftOpen = false;
            Library.query = "";
            watching.seeAll();
            harnessRoot.log("videos see all", [Library.query, GlobalStates.sidebarLeftOpen, LeftSidebar.tab]);
            GlobalStates.sidebarLeftOpen = false;
            Library.searched.succeed([{title: "Night Train", subtitle: "1977", kind: "film", itemId: "film", url: ""}]);
            harnessRoot.log("found counts", [popup.foundCount, watching.foundCount]);
            const searchWords = card => harnessRoot.visibleText(card.contentItem).filter(text => ["Night Train", "Searching…", "Nothing matches", "Search needs the server"].includes(text));
            Library.searched.begin(); // Other words typed: their answer is on its way
            harnessRoot.log("search on its way", [searchWords(watching), searchWords(popup)]);
            Library.searched.succeed([]);
            Library.searched.begin();
            harnessRoot.log("search on its way after nothing", [searchWords(watching), searchWords(popup)]);
            Library.searched.fail("unreachable", "");
            harnessRoot.log("search failed", searchWords(watching));

            Library.searched.succeed([]);
            popup.active = watching.active = false; // See all closes them, and they open again
            popup.active = watching.active = true;
            popup.words = "arrival";
            watching.words = Library.answeredWords = "arrival"; // As its answer, or its search's under the fixture, does
            const asking = harnessRoot.find(watching.contentItem, "asking");
            const shown = name => harnessRoot.find(asking, name).visible;
            harnessRoot.log("seerr not set up", [asking.visible, harnessRoot.visibleText(watching.contentItem)]);
            ForkConfig.options.bar.jellyfin.seerrUrl = "https://seerr.example";
            harnessRoot.log("nothing found", harnessRoot.visibleText(watching.contentItem));
            harnessRoot.log("reading asks", [harnessRoot.find(popup.contentItem, "asking").visible, harnessRoot.visibleText(popup.contentItem).includes("Seerr")]);
            harnessRoot.log("not asked yet", Library.seerrWords);
            watching.enter();
            Library.seerrState = "ok";
            harnessRoot.log("asked seerr", [Library.seerrWords, shown("looking")]);
            Library.seerrFound = [{tmdbId: 329865, kind: "movie", title: "Arrival", year: "2016", status: ""}];
            harnessRoot.log("one match", harnessRoot.visibleText(watching.contentItem));
            harnessRoot.find(asking, "ask").clicked();
            const asked = harnessRoot.find(asking, "known");
            harnessRoot.log("requested", [Library.seerrFound[0].status, asked.visible ? asked.text : "", harnessRoot.find(asking, "ask").enabled]);
            Library.seerrFound = [{tmdbId: 329865, kind: "movie", title: "Arrival", year: "2016", status: "failed"}];
            harnessRoot.log("failed", [harnessRoot.visibleText(watching.contentItem).includes("Failed"), harnessRoot.find(asking, "ask").enabled]);
            Library.seerrFound = [{tmdbId: 1, kind: "movie", title: "Arrival", year: "2016", status: ""},
                                  {tmdbId: 2, kind: "tv", title: "Arrival Day", year: "2022", status: "requested"},
                                  {tmdbId: 3, kind: "movie", title: "The Arrival", year: "1996", status: "available"}];
            harnessRoot.log("several", harnessRoot.visibleText(watching.contentItem));
            harnessRoot.log("several segments", harnessRoot.segments(watching.contentItem));
            const askable = item => (item.objectName === "ask" && item.enabled ? 1 : 0) + Array.from(item.children).reduce((sum, child) => sum + askable(child), 0);
            harnessRoot.log("several askable", askable(watching.contentItem));
            Library.seerrFound = [];
            harnessRoot.log("seerr has nothing", harnessRoot.visibleText(watching.contentItem));
            Library.seerrState = "unreachable";
            harnessRoot.log("seerr out of reach", [harnessRoot.visibleText(watching.contentItem).includes("Can't reach Seerr"),
                                                   harnessRoot.visibleText(watching.contentItem).includes("Try again")]);
            watching.words = "arrival";
            harnessRoot.log("same search keeps it", Library.seerrWords);
            watching.words = Library.answeredWords = "arrivals";
            harnessRoot.log("other search forgets it", Library.seerrWords);
            harnessRoot.log("new words ask again", shown("looking"));
            ForkConfig.options.bar.jellyfin.seerrUrl = "";
            popup.words = "";
            watching.words = "";

            Jellyfin.watching = ["Ana", "Bea", "Carlos", "Dani", "Eva"].map(user => ({id: user, user, device: "TV", series: "Severance", title: "Hello",
                                                                                   episode: "S1E1", progress: 0.4, paused: false, left: 600}));
            harnessRoot.settle(watching.contentItem);
            const seeAll = harnessRoot.find(watching.contentItem, "seeAll");
            const seeAllLabel = seeAll.visible ? seeAll.label : "";
            seeAll.tapped();
            harnessRoot.settle(watching.contentItem);
            const pageList = harnessRoot.find(watching.contentItem, "pageList");
            harnessRoot.log("viewers page", [seeAllLabel, watching.pages.open, harnessRoot.find(watching.contentItem, "pageHeading").label,
                                             pageList.count, watching.canGoBack]);
            watching.backRequested();
            harnessRoot.log("viewers back", [watching.pages.open, watching.canGoBack]);
            console.log("TEST load ok: true");
            Qt.quit();
        }
    }
}
'''


MENU_HARNESS = HARNESS.split('    Timer {')[0] + '''    function menuOf() {
        return harnessRoot.find(popup.contentItem, "itemMenu");
    }
    property var menu: null
    // What a frame's polish does for the menu's layouts, inner ones first, as the harness draws no frame
    function polish(item) {
        for (const child of item.children)
            harnessRoot.polish(child);
        item.ensurePolished();
    }
    function openOnShelf() {
        const bleach = Library.continueReading[0];
        popup.openMenu(harnessRoot.find(popup.contentItem, "readShelf"), bleach.title, popup.bookEntries(bleach, true));
        harnessRoot.polish(harnessRoot.menu);
        return harnessRoot.menu.shown;
    }
    Timer {
        interval: 200
        running: Config.ready
        onTriggered: {
            Fixture.active = true;
            Library.read.succeed(true);
            Library.series = [{seriesId: 7, libraryId: 1, title: "Bleach", subtitle: "Manga", cover: "", progress: 0.5, url: ""}];
            Library.continueReading = [{seriesId: 7, libraryId: 1, title: "Bleach", subtitle: "Vol. 3", cover: "", progress: 0.5, url: ""}];
            harnessRoot.menu = harnessRoot.menuOf();
            popup.popupHovered = true;

            const shownFirst = harnessRoot.openOnShelf();
            const menu = harnessRoot.menu;
            const centre = [menu.x + menu.width / 2, menu.y + menu.height / 2];
            const onTop = menu.parent.childAt(centre[0], centre[1]) === menu;
            const keys = [harnessRoot.find(menu, "menuEntry0").focus];
            menu.focusEntry(1);
            keys.push(harnessRoot.find(menu, "menuEntry1").focus);
            menu.focusEntry(-1);
            menu.focusEntry(-1);
            const bookEntries = popup.bookEntries(Library.continueReading[0], true);
            keys.push(harnessRoot.find(menu, "menuEntry" + (bookEntries.length - 1)).focus);
            menu.focusEntry(-1);
            keys.push(harnessRoot.find(menu, "menuEntry" + (bookEntries.findIndex(entry => entry.separator) - 1)).focus);
            const split = bookEntries.findIndex(entry => entry.separator);
            harnessRoot.log("entries either side of a separator share a container",
                split > 0 && harnessRoot.find(menu, "menuEntry" + (split - 1)).parent === harnessRoot.find(menu, "menuEntry" + (split + 1)).parent);
            harnessRoot.log("in the card", [shownFirst, menu.width > 0, onTop]);
            menu.pressedElsewhere();
            harnessRoot.log("press beside keeps the card", popup.pinned);
            popup.pinned = false;

            harnessRoot.openOnShelf();
            const keeps = popup.keepOnOutsidePress;
            const unpins = popup.unpins;
            popup.popupHovered = false;
            popup.outsidePressed();
            harnessRoot.log("click outside", [keeps, harnessRoot.menu.shown, popup.unpins - unpins, popup.keepOnOutsidePress]);
            popup.popupHovered = true;
            popup.pinned = false;

            harnessRoot.openOnShelf();
            harnessRoot.menu.close();
            harnessRoot.log("escape lets the card go", popup.pinned);
            harnessRoot.log("keys", keys);

            harnessRoot.openOnShelf();
            harnessRoot.menu.close();
            harnessRoot.log("closed takes no keys", harnessRoot.find(harnessRoot.menu, "menuEntry0").enabled);

            const opened = harnessRoot.openOnShelf();
            const pinnedOpen = popup.pinned;
            popup.active = false;
            harnessRoot.log("card closes", [opened, pinnedOpen, harnessRoot.menu.shown, popup.pinned]);
            popup.active = true;

            harnessRoot.openOnShelf();
            popup.hidden = true;
            harnessRoot.log("card hides", harnessRoot.menu.shown);
            popup.hidden = false;

            harnessRoot.openOnShelf();
            harnessRoot.find(harnessRoot.menu, "menuEntry" + bookEntries.findIndex(entry => entry.text === "Read later")).clicked();
            harnessRoot.log("entry picked", [harnessRoot.menu.shown, Library.later, popup.pinned]);

            // The pointer is on the menu, off the card, as it picks the page
            popup.popupHovered = false;
            harnessRoot.openOnShelf();
            harnessRoot.find(harnessRoot.menu, "menuEntry1").clicked();
            harnessRoot.log("page from the menu", [bookEntries[1].text, harnessRoot.menu.shown, popup.canGoBack, Library.bookAsked, popup.pinned]);
            popup.backRequested();
            popup.popupHovered = true;

            popup.pinned = true;
            harnessRoot.openOnShelf();
            harnessRoot.menu.close();
            harnessRoot.log("pinned before", popup.pinned);
            popup.pinned = false;

            harnessRoot.openOnShelf();
            popup.popupHovered = false;
            hoverStep.start();
        }
    }
    Timer {
        id: hoverStep
        interval: popup.closeDelay / 2
        onTriggered: {
            harnessRoot.log("pointer just left", harnessRoot.menu.shown);
            leftStep.start();
        }
    }
    Timer {
        id: leftStep
        interval: popup.closeDelay
        onTriggered: {
            harnessRoot.log("pointer left", harnessRoot.menu.shown);
            popup.popupHovered = true;
            popup.pinned = true;
            Library.collections = [{id: 1, title: "Cosmere", cover: "", seriesIds: []}];
            harnessRoot.openOnShelf();
            harnessRoot.find(harnessRoot.menu, "menuEntry" + popup.bookEntries(Library.continueReading[0], true).findIndex(entry => entry.submenu)).clicked();
            submenuShown.start();
        }
    }
    property var leaving: []
    Timer {
        id: submenuShown
        interval: Tokens.motion.enter.duration + 100
        onTriggered: {
            harnessRoot.menu.close();
            harnessRoot.leaving = harnessRoot.visibleText(harnessRoot.menu);
            fadedOut.start();
        }
    }
    Timer {
        id: fadedOut
        interval: Tokens.motion.exit.duration + 100
        onTriggered: {
            const gone = harnessRoot.menu.visible;
            harnessRoot.openOnShelf();
            harnessRoot.log("submenu fades out as it was", [harnessRoot.leaving, gone, harnessRoot.visibleText(harnessRoot.menu)]);
            console.log("TEST load ok: true");
            Qt.quit();
        }
    }
}
'''


WRITES_HARNESS = HARNESS.split('    Timer {')[0] + '''    function findAll(item, name) {
        const found = item.objectName === name ? [item] : [];
        for (const child of item.children)
            found.push(...harnessRoot.findAll(child, name));
        return found;
    }
    function offered(row, name) {
        const button = harnessRoot.find(row, name);
        return button !== null && button.visible && button.enabled;
    }
    function downloadRows() {
        harnessRoot.settle(watching.contentItem);
        return harnessRoot.findAll(watching.contentItem, "downloadRow").filter(row => row.visible)
            .map(row => [row.label, row.subtitle, harnessRoot.offered(row, "retry"), harnessRoot.offered(row, "remove")]);
    }
    property int ticks: 0
    StepTimer {
        interval: 200
        running: Config.ready
        onFired: {
            if (harnessRoot.ticks++ === 0) {
                popup.pinned = true;
                watching.pinned = true;
                Library.read.succeed(true);
                Library.series = [{seriesId: 7, libraryId: 1, title: "Bleach", subtitle: "Manga", cover: "", progress: 1, url: ""},
                                  {seriesId: 9, libraryId: 2, title: "Dune", subtitle: "Libros", cover: "", progress: 0.2, url: ""}];
                const markOf = entries => entries.map(entry => entry.text ?? "").filter(text => text.startsWith("Mark as"));
                harnessRoot.log("mark entries", [popup.bookEntries(Library.series[0], false), popup.bookEntries(Library.series[1], false),
                    popup.bookEntries({seriesId: 7, libraryId: 1, title: "Bleach", kind: "manga", url: ""}, false),
                    popup.bookEntries({seriesId: 12, libraryId: 1, title: "Monster", kind: "manga", url: ""}, false),
                    watching.videoEntries({itemId: "crown", title: "The Crown", kind: "series", played: true, url: ""}, false),
                    watching.videoEntries({itemId: "film", title: "Night Train", kind: "film", played: false, url: ""}, false),
                    watching.videoEntries({itemId: "ep7", name: "Mindhunter", episode: "S2E7", progress: 0.3, url: ""}, true)].map(markOf));
                popup.bookEntries(Library.series[0], false).find(entry => entry.text === "Mark as unread")?.action();
                Library.searched.succeed([{itemId: "crown", title: "The Crown", subtitle: "Series", cover: "", kind: "series", played: true, url: "crown"}]);
                watching.videoEntries(Library.found[0], false).find(entry => entry.text === "Mark as unwatched")?.action();
                harnessRoot.log("found after unwatched", markOf(watching.videoEntries(Library.found[0], false)));

                Downloads.state = "ok";
                Downloads.items = [{title: "Severance · S02E07", source: "sonarr", progress: 0, eta: null, state: "failed", ids: [107]},
                                   {title: "Severance · S02E06", source: "sonarr", progress: 1, eta: 0, state: "warning", ids: [106]},
                                   {title: "The Bear · S03", source: "sonarr", progress: 1, eta: 0, state: "warning", ids: [201, 202]},
                                   {title: "Dune (2021)", source: "radarr", progress: 1, eta: 0, state: "importing", ids: [7]},
                                   {title: "Big.Buck.Bunny.2008", source: "decypharr", progress: 0.25, eta: 8, state: "downloading"}];
                harnessRoot.log("download rows", harnessRoot.downloadRows());
                harnessRoot.log("downloads summary", harnessRoot.find(watching.contentItem, "downloadsRow").subtitle);
                const stuck = harnessRoot.findAll(watching.contentItem, "downloadRow").find(row => row.label === "Severance · S02E06");
                harnessRoot.find(stuck ?? harnessRoot, "remove")?.clicked();
                harnessRoot.log("after remove", harnessRoot.downloadRows());
                harnessRoot.log("still listed", Downloads.items.map(item => item.title));
                return;
            }
            if (Library.writesDone < 2 && harnessRoot.ticks < 50)
                return;
            watching.active = false;
            watching.active = true;
            harnessRoot.log("once closed", harnessRoot.downloadRows());
            console.log("TEST load ok: true");
            Qt.quit();
        }
    }
}
'''

# Stand-ins for the card's scripts: each logs what it was asked and answers that it went through.
LOGGING_SCRIPT = '''#!/usr/bin/env python3
import json, sys
with open(LOG, 'a') as log:
    log.write(' '.join(sys.argv[1:]) + '\\n')
print(json.dumps({'state': 'ok', 'error': ''} if sys.argv[1] in ('book', 'video', 'download') else {'state': 'unreachable', 'error': 'no'}))
'''


PACK = ['The Bear · S03', 'Needs a look', False, False]


# The three cards while their servers load, while they can't be reached with an answer held, and with none
STATES_HARNESS = HARNESS.split('    Timer {')[0].replace('    ReadingBar {', """    PhotosPopup {
        id: photos
        hoverTarget: Item {}
    }
    ReadingBar {""") + """    readonly property var loads: [Library.read, Jellyfin.load, Immich.load]
    function say(name) {
        harnessRoot.log(name, [popup, watching, photos].map(card => { harnessRoot.settle(card.contentItem); return harnessRoot.visibleText(card.contentItem); }));
    }
    property int step: 0
    readonly property var steps: [
        () => { // The shell's own first fetch may have answered by now, and an error stays while the next load runs
            Fixture.active = true;
            harnessRoot.loads.forEach(load => { load.clear(); load.begin(); });
        },
        () => {
            harnessRoot.say("loading");
            Library.continueReading = [{seriesId: 7, libraryId: 1, title: "Bleach", subtitle: "Vol. 3", cover: "", progress: 0.5, url: ""}];
            Jellyfin.continuing = [{itemId: "ep7", name: "Mindhunter", episode: "S2E7", progress: 0.3, image: "", url: ""}];
            Jellyfin.seenAt = "2026-12-01T00:00:00Z";
            Jellyfin.added = [{id: "n1", name: "Night Train", count: 1, kind: "Movie", added: "2026-12-20T10:00:00Z"}];
            Immich.recent = [{id: "p1", cover: "", video: false, taken: "2026-12-18T10:00:00Z", url: ""}];
            harnessRoot.loads.forEach(load => load.succeed(true));
        },
        () => { harnessRoot.say("read"); harnessRoot.loads.forEach(load => load.fail("unreachable", "no answer")); },
        () => { harnessRoot.say("lost"); harnessRoot.loads.forEach(load => load.begin()); },
        () => {
            harnessRoot.say("trying again");
            Library.continueReading = Jellyfin.continuing = Jellyfin.added = Immich.recent = [];
            harnessRoot.loads.forEach(load => { load.clear(); load.fail("rejected", "HTTP 401"); });
        },
        () => { harnessRoot.say("never read"); console.log("TEST load ok: true"); Qt.quit(); },
    ]
    StepTimer {
        interval: 100
        running: Config.ready && harnessRoot.step < harnessRoot.steps.length
        onFired: harnessRoot.steps[harnessRoot.step++]()
    }
}
"""


class MediaCardStatesTest(ShellHarnessTest):
    """Reading, Watching and Photos keep their covers when their server can't be reached."""
    SHELL = STATES_HARNESS
    KEPT_SERVICES = ShellHarnessTest.KEPT_SERVICES + ('LeftSidebar.qml', 'Library.qml', 'Jellyfin.qml', 'Downloads.qml', 'DjMusic.qml', 'Vikunja.qml', 'Immich.qml')
    CARDS = [('Kavita', 'Bleach', 'Nothing half read'), ('Jellyfin', 'Mindhunter', 'Nothing half watched'), ('Immich', '18/12/2026', 'Nothing in Immich yet')]

    def run_once(self):
        self.stub_bar_popups()
        self.values = {key: json.loads(value) for key, value in self.run_harness().items() if key != 'load ok'}

    def cards(self, state):
        return zip(self.CARDS, self.values[state])

    def test_the_first_load_says_so_and_not_that_there_is_nothing(self):
        for (app, _, nothing), texts in self.cards('loading'):
            self.assertIn('Loading…', texts, app)
            self.assertNotIn(nothing, texts, app)

    def test_a_lost_server_leaves_the_covers_and_says_since_when_and_why(self):
        for (app, cover, _), texts in self.cards('read'):
            self.assertIn(cover, texts, app)
            self.assertFalse([text for text in texts if text.startswith("Couldn't refresh")], app)
        for state in ('lost', 'trying again'):
            for (app, cover, _), texts in self.cards(state):
                self.assertIn(cover, texts, app)
                self.assertIn(f"Can't reach {app}", texts, app)
                self.assertTrue([text for text in texts if text.startswith("Couldn't refresh · from ")], (app, texts))

    def test_what_came_in_says_it_is_old_too(self):
        watching = self.values['lost'][1]
        self.assertIn('Night Train', watching)
        self.assertEqual(len([text for text in watching if text.startswith("Couldn't refresh · from ")]), 2, watching)  # New and Continue watching

    def test_with_nothing_held_it_says_why_and_not_that_there_is_nothing(self):
        for (app, _, nothing), texts in self.cards('never read'):
            self.assertIn(f'{app} refused its key', texts, app)
            self.assertNotIn(nothing, texts, app)


class MediaCardWritesTest(ShellHarnessTest):
    SHELL = WRITES_HARNESS
    KEPT_SERVICES = ('LeftSidebar.qml', 'Library.qml', 'Jellyfin.qml', 'Downloads.qml', 'DjMusic.qml', 'Vikunja.qml') + ShellHarnessTest.KEPT_SERVICES

    def run_once(self):
        self.stub_bar_popups()
        log = self.home / 'scripts.log'
        for name in ('library.py', 'homeserver.py'):
            (self.config / 'scripts/homeserver' / name).write_text(LOGGING_SCRIPT.replace('LOG', repr(str(log))))
        self.values = {key: json.loads(value) for key, value in self.run_harness().items() if key != 'load ok'}
        self.asked = log.read_text().splitlines()

    def test_a_read_or_watched_item_offers_to_undo_it(self):
        self.assertEqual(self.values['mark entries'], [['Mark as unread'], ['Mark as read'], ['Mark as unread'], ['Mark as read'],
                                                       ['Mark as unwatched'], ['Mark as watched'], ['Mark as watched']],
                         "one entry that follows the item: a search result by its series' progress, the unknown as before")
        self.assertIn('book  unread 7', self.asked)
        self.assertIn('video  unwatched crown', self.asked)
        self.assertFalse(any(line.startswith(('book  read', 'video  watched')) for line in self.asked))
        self.assertEqual(self.values['found after unwatched'], ['Mark as watched'], "what a search found follows the answer, as no refresh fetches it again")

    def test_a_stuck_download_can_be_removed_but_not_tried_again(self):
        self.assertEqual(self.values['download rows'], [['Severance · S02E07', 'Failed', True, True], ['Severance · S02E06', 'Needs a look', False, True], PACK],
                         'a failed one is tried again or removed, a stuck one only removed, and a stuck pack of several records neither: '
                         'removing it would drop the episodes that import fine')
        self.assertEqual(self.values['downloads summary'], '2 downloading', 'an import on its way and a Decypharr torrent wait in the summary')
        self.assertEqual(self.values['after remove'], [['Severance · S02E07', 'Failed', True, True], ['Severance · S02E06', 'Removed', False, False], PACK],
                         'the answer in words on its row, where it was, its buttons off')
        self.assertNotIn('Severance · S02E06', self.values['still listed'])
        self.assertEqual([line for line in self.asked if line.startswith('download')], ['download  sonarr remove 106'], 'asked once, for that one')
        self.assertEqual(self.values['once closed'], [['Severance · S02E07', 'Failed', True, True], PACK], 'an answered download leaves once the card closes')


class MediaCardTest(ShellHarnessTest):
    CONFIG = {'bar': {'jellyfin': {'enable': True}}}  # Watch's tab shows with Jellyfin; no address, nothing fetched
    SHELL = HARNESS
    KEPT_SERVICES = ShellHarnessTest.KEPT_SERVICES + ('LeftSidebar.qml', 'Library.qml', 'Jellyfin.qml', 'Downloads.qml', 'DjMusic.qml', 'Vikunja.qml')

    def run_once(self):
        self.stub_bar_popups()
        self.values = {key: json.loads(value) for key, value in self.run_harness().items() if key != 'load ok'}

    def test_menus_search_and_answers(self):
        values = self.values
        self.assertEqual(values['book menu'], ['Continue reading', 'Open its page', 'Mark as read', 'Read later', 'Add to collection >',
                                               'Remove from Continue reading', '---', 'Open in sidebar'], 'carry on first, then its page, as its click carries on; the sidebar last')
        self.assertEqual(values['book collections'], ['Cosmere', 'Seinen'])
        self.assertIn('Remove from Read later', values['later book menu'], 'a book already on the list comes off it')
        self.assertEqual(values['found book menu'][0], 'Mark as read', 'a search result is not on deck')
        self.assertNotIn('Remove from Continue reading', values['found book menu'])
        self.assertEqual(values['video menu'], ['Play', 'Open its page', 'Mark as watched', 'Remove from Continue watching', '---', 'Open in sidebar'])

        self.assertEqual(values['pills'], [['readingBar', True, ['reading']], ['watchingBar', True, ['watching']]],
                         'two pills, each with its own card')
        self.assertEqual(values['download watchers'], [0, -1, 0], 'only the Watching card asks for the downloads while it shows')
        reading, watching = values['reading card'], values['watching card']
        for text in ('Reading', 'Continue reading', 'Bleach', 'Read later', 'Dune'):
            self.assertIn(text, reading)
        for text in ('Watching', 'Continue watching', 'Mindhunter', 'One Piece', '1999 · Series',
                     'Decline', 'Approve', 'Ana', 'Severance · S1E1 · 10 min left'):
            self.assertIn(text, watching)
        for text in ('Continue watching', 'Mindhunter', 'One Piece', 'Ana'):
            self.assertNotIn(text, reading, 'Jellyfin and Seerr are the Watching card\'s')
        for text in ('Continue reading', 'Bleach', 'Read later'):
            self.assertNotIn(text, watching, "Kavita is the Reading card's")
        self.assertEqual(values['only their own'], [False, False, False, False])
        self.assertEqual(values['shelves'], [['Mindhunter'], ['Bleach', 'Dune'], ['Dune']], 'a shelf of covers in each, and Read later')
        for card in (reading, watching):
            self.assertNotIn('Night Train', card, 'only a request that waits for a yes')
            self.assertNotIn('Music', card, "music is the Now pill's")

        self.assertEqual(values['later after'], [9, 7])
        self.assertEqual(values['on deck after'], ['Dune'])
        self.assertEqual(values['continuing after'], 0)
        waiting, answer, buttons_on, same_row = values['waiting after']
        self.assertEqual(waiting, 0)
        self.assertEqual(answer, 'Approved', 'the answer shows on its row')
        self.assertFalse(buttons_on, 'and its buttons are off')
        self.assertTrue(same_row, 'the row stays where it was while the card is open')
        self.assertFalse(values['answered there once opened again'], 'an answered request is gone when the card opens again')
        self.assertEqual(values['sidebar at'], [True, 'watch'])
        self.assertEqual(values['long shelf'], 6, 'a card\'s cover row holds more than the four it shows, scrolling sideways')
        self.assertEqual(values['tab links'], [[True, 'read'], [True, 'watch']], 'each card\'s See all opens its own tab')

        books, videos = values['book search'], values['video search']
        self.assertIn('In your library', books)
        self.assertIn('Bleach', books)
        self.assertNotIn('Night Train', books)
        self.assertIn('In your library', videos)
        self.assertIn('Night Train', videos)
        self.assertNotIn('Bleach', videos)
        for search in (books, videos):
            self.assertNotIn('See all in the sidebar', search, 'its tab has no more than the card lists')
            self.assertNotIn('Continue reading', search)
            self.assertNotIn('Continue watching', search)
        self.assertEqual(values['books see all'], ['night', True, 'read'], "a book's words go to Read's search")
        self.assertEqual(values['videos see all'], ['night', True, 'watch'], "a show's words go to Watch's search")
        self.assertEqual(values['found counts'], [0, 1], 'each card counts only its own results')

    def test_more_viewers_than_shown_open_a_page_of_them_all(self):
        self.assertEqual(self.values['viewers page'], ['See all 5', True, 'Watching now', 5, True],
                         'five watching, three shown: See all opens a page in the card with every one, and Escape goes back')
        self.assertEqual(self.values['viewers back'], [False, False], 'back on the card, Escape closes it again')

    def test_a_search_on_its_way_keeps_the_last_results_and_never_says_nothing_matches(self):
        self.assertEqual(self.values['search on its way'], [['Night Train', 'Searching…'], ['Searching…']],
                         "the Watching card keeps the film it found, and the Reading card, which found no book, says only that it searches")
        self.assertEqual(self.values['search on its way after nothing'], [['Searching…'], ['Searching…']])
        self.assertEqual(self.values['search failed'], ['Search needs the server'], 'a search that got no answer says that, not that nothing matches')

    def test_a_search_with_nothing_found_asks_seerr(self):
        values = self.values
        asks, texts = values['seerr not set up']
        self.assertEqual((asks, 'Nothing matches' in texts, 'Ask for it' in texts), (False, True, False), 'no Seerr URL, no second section')
        self.assertEqual([text for text in values['nothing found'] if text in ('In your library', 'Nothing matches', 'Ask for it', 'Seerr', 'Searching…', 'See all in the sidebar')],
                         ['Ask for it', 'Seerr', 'Searching…'], 'the library has nothing: what can be asked for takes its place, and says once that it looks')
        self.assertEqual(values['reading asks'], [False, False], "Seerr is the Watching card's")
        self.assertEqual(values['not asked yet'], '', 'not at the letter')
        self.assertEqual(values['asked seerr'], ['arrival', False], 'Enter asks at once, and the row gives way to what it finds')
        for text in ('Arrival', 'Film · 2016', 'Request'):
            self.assertIn(text, values['one match'])
        self.assertEqual(values['requested'], ['requested', 'Already asked for', False], 'one click asks, and the row says so in place')
        self.assertEqual(values['failed'], [True, True], 'a request that failed says so, with its button back')
        several = values['several']
        for text in ('Arrival', 'Arrival Day', 'Series · 2022', 'The Arrival', 'Already asked for', 'In the library'):
            self.assertIn(text, several)
        self.assertEqual(values['several askable'], 1, 'only what is not asked for yet has the button')
        self.assertEqual(values['several segments'], [['Arrival', 20, 4], ['Arrival Day', 4, 4], ['The Arrival', 4, 20]],
                         "Seerr's rows are one group, round only at its two ends")
        self.assertEqual([text for text in values['seerr has nothing'] if text.startswith('Nothing')], ['Nothing called “arrival”'], 'said once for both')
        self.assertEqual(values['seerr out of reach'], [True, True], 'a failed search says why, with Try again')
        self.assertEqual(values['same search keeps it'], 'arrival')
        self.assertEqual(values['other search forgets it'], '', 'what Seerr found goes with its words, and once the card closes')
        self.assertTrue(values['new words ask again'], 'other words are looked for in their turn')



class MediaCardMenuTest(ShellHarnessTest):
    SHELL = MENU_HARNESS
    KEPT_SERVICES = MediaCardTest.KEPT_SERVICES

    def setUp(self):
        super().setUp()
        self.stub_bar_popups()

    def test_the_menu_never_outlives_its_card(self):
        values = {key: json.loads(value) for key, value in self.run_harness().items() if key != 'load ok'}
        self.assertEqual(values['in the card'], [True, True, True], "drawn in the card's own window, over the rest")
        self.assertEqual(values['keys'], [True, True, True, True],
                         "the first entry has the keyboard, the arrows move it, round the end and over a group's end")
        self.assertTrue(values['entries either side of a separator share a container'],
                        'a separator split the menu into containers 2 px apart, which read as a flaw: it is one container')
        self.assertFalse(values['press beside keeps the card'],
                         'a press beside the menu closes only the menu, and the card goes back to closing as the pointer leaves it')
        self.assertEqual(values['click outside'], [True, False, 1, False],
                         'the first click outside the card closes only the menu, and the card goes back to closing as the pointer leaves it, even with the pointer off it')
        self.assertFalse(values['escape lets the card go'], 'Escape lets the card go as before, to close with the pointer off it')
        self.assertFalse(values['closed takes no keys'], 'a closed menu never acts on a Return meant for something else')
        leaving, shown_after_fade, reopened = values['submenu fades out as it was']
        self.assertEqual(leaving, ['Add to collection', 'Cosmere'], 'a submenu on its way out keeps showing itself, not the menu under it')
        self.assertFalse(shown_after_fade, 'then it is gone once its fade is done')
        self.assertIn('Mark as read', reopened, 'opening again starts from the menu, not the submenu it closed on')
        self.assertEqual(values['card closes'], [True, True, False, False], 'the card pinned while its menu is open, both gone as it closes')
        self.assertFalse(values['card hides'], 'a card taken over by another hides its menu with it')
        self.assertEqual(values['entry picked'], [False, [7], False], 'an entry acts, then the menu goes and the card is let go')
        self.assertEqual(values['page from the menu'], ['Open its page', False, True, 7, True],
                         "its page opens in the card, which stays though the pointer isn't on it")
        self.assertTrue(values['pinned before'], 'a card pinned before its menu opened stays pinned')
        self.assertTrue(values['pointer just left'], "the menu waits the card's hide delay")
        self.assertFalse(values['pointer left'], 'then goes, the pointer off it and the card')


if __name__ == '__main__':
    unittest.main()
