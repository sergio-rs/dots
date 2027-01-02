#!/usr/bin/env python3
"""The whole library at the end of the sidebar's Watch and Read tabs (LibrarySection over WatchLibrary and ReadLibrary),
against a stand-in library.py, in isolated, offscreen Quickshell: a page is asked for once, an answer to an earlier
order or filter is dropped and no titles show under another's, the order is remembered and the filters go with the
sidebar, each way it can stand has its own state with what to do next, a few hundred titles are a few dozen covers, a
mark shows at once, and all of it from the keyboard.

Run with: python3 tests/run.py library_listing
"""
import json
import unittest

from shell_harness import ShellHarnessTest
import test_sidebar_read_watch_qml as sidebar

# Jellyfin and Kavita as library.py tells of them. Titles say what they answer ("title film Drama 7"), and the genre how:
# "Slow" a second late, "Broken" not at all, "Torn" its first page and, at the third time, the next, "None" nothing.
SCRIPT = '''#!/usr/bin/env python3
import json, sys, time
command, *args = sys.argv[1:]
with open(LOG, 'a') as log:
    log.write(json.dumps([command, *args[1:]]) + '\\n')
def say(**answer):
    print(json.dumps(answer), flush=True)
if command == 'video-list':
    order, kind, genre, next, count = args[1:]
    start, total = int(next or 0), {'None': 0, 'Few': 4}.get(genre, 130)
    time.sleep(1 if genre == 'Slow' else 0.05)
    torn = [line for line in open(LOG) if '"Torn"' in line and json.loads(line)[4]]
    if genre == 'Broken' or genre == 'Torn' and next and len(torn) % 3:
        say(state='unreachable', error='no answer')
        sys.exit()
    here = range(start, min(total, start + int(count)))
    say(state='ok', error='', order=order, total=total, next=str(here.stop) if here.stop < total else '',
        items=[{'itemId': f'{order}-{kind}-{genre}-{n}', 'title': ' '.join([order, kind, genre, str(n)]), 'subtitle': '2020', 'kind': 'Movie', 'cover': '',
                'played': False, 'progress': 0, 'url': ''} for n in here], **({} if next else {'genres': ['Broken', 'Drama', 'Few', 'None', 'Slow', 'Torn']}))
    if not next and kind == 'all' and not genre:
        with open(KEPT, 'w') as file: # As library.py keeps it
            json.dump({'order': order, 'total': total, 'next': '', 'at': 1798000000000, 'genres': [], 'items': [{'itemId': 'kept', 'title': f'{order} all  kept', 'subtitle': ''}]}, file)
    if not next:
        say(covers={f'{order}-{kind}-{genre}-0': COVER})
elif command == 'genre-series':
    time.sleep(1 if args[1] == '1' else 0.05)
    say(**{'1': dict(state='ok', error='', seriesIds=[1]), '2': dict(state='ok', error='', seriesIds=[2, 3]), '3': dict(state='ok', error='', seriesIds=[]),
           '4': dict(state='unreachable', error='no answer')}[args[1]])
elif command == 'authors':
    say(authors={'1': {'names': 'Zoe Ames', 'sort': 'zoe ames'}})
    time.sleep(0.6)
    say(authors={'2': {'names': 'Ada Birch', 'sort': 'ada birch'}, '3': {'names': '', 'sort': ''}})
    say(state='ok', error='')
elif command == 'watch':
    say(state='ok', error='', resume=[], nextUp=[], requests={'state': 'ok', 'error': '', 'items': []}, calendar={'state': 'ok', 'error': '', 'items': [
        {'title': 'Lantern Bay', 'subtitle': 'S01E02', 'date': '2026-12-02T00:00:00Z', 'source': 'sonarr', 'itemId': 'lantern'},
        {'title': 'Elsewhere', 'subtitle': 'S01E03', 'date': '2026-12-03T00:00:00Z', 'source': 'sonarr', 'itemId': ''}]})
elif command == 'video':
    time.sleep(0.3)
    say(state='rejected', error='refused')
else:
    say(state='unreachable', error='no answer')
'''

SHELL = '''//@ pragma UseQApplication
//@ pragma Env QT_QUICK_CONTROLS_STYLE=Basic

import qs
import qs.modules.common
import qs.modules.common.functions
import qs.services
import qs.modules.ii.sidebarLeft
import QtQuick
import QtTest
import Quickshell

ShellRoot {
    id: harness
    function say(key, value) { console.log("TEST " + key + ": " + JSON.stringify(value)); }
    function all(item, name, found = []) {
        if (item.objectName === name)
            found.push(item);
        for (const child of item.children)
            harness.all(child, name, found);
        return found;
    }
    function find(name) { return harness.all(content.children[0].parent, name).find(item => item.visible) ?? null; }
    property var section: null // Looked for once its tab is open: a binding would go through every item again as each is made
    function covers() { return harness.all(harness.section, "libraryCover").filter(cover => cover.visible).sort((a, b) => a.parent.at - b.parent.at); }
    function titles() { return harness.covers().map(cover => cover.item.title); }
    function first() { return harness.covers()[0]?.item.title ?? ""; }
    function said(item) { return Array.from(new Set(harness.texts(item))); } // A callout's text is its own and its label's
    function texts(item) { // What it shows, in order
        const own = item.visible && typeof item.text === "string" && item.text.length > 0 && item.iconSize === undefined ? [item.text] : [];
        return item.visible ? own.concat(...Array.from(item.children).map(harness.texts)) : [];
    }
    function menu() { return LeftSidebar.openMenu; }
    function focused() { return content.Window.activeFocusItem; }
    function key(code) { keys.keyClick(code); }
    TestCase { id: keys; when: false }

    FloatingWindow { // As the sidebar's: what a layout changes is laid out in a window's frames alone
        implicitWidth: 460
        implicitHeight: 900
        HomeSidebarContent {
            id: content
            scopeRoot: harness
        }
    }

    property var log: []
    property int step: 0
    property int waited: 0
    STEPS
    StepTimer {
        interval: 30
        running: Config.ready && Persistent.ready && ForkConfig.ready
        onFired: {
            harness.section = harness.section ?? (GlobalStates.sidebarLeftOpen ? harness.all(content, LeftSidebar.tab + "Library")[0] ?? null : null);
            harness.tick?.();
            const [until, then] = harness.steps[harness.step];
            harness.waited++;
            if (!until()) {
                if (harness.waited > 400) {
                    harness.say("stuck", harness.step);
                    Qt.quit();
                }
                return;
            }
            harness.waited = 0;
            harness.step++;
            then();
            if (harness.step === harness.steps.length) {
                harness.say("load ok", true);
                Qt.quit();
            }
        }
    }
}
'''

WATCH = '''
    // At every tick: the covers drawn are all of the listing the section says it draws
    property int mixed: 0
    function tick() {
        const view = harness.section?.view;
        if (view && harness.titles().some(title => title.split(" ").slice(0, -1).join(" ") !== view.listing.split("\\n").join(" ")))
            harness.mixed++;
    }
    readonly property var flick: harness.section?.flickable
    readonly property var steps: [
        [() => WatchLibrary.load.has, () => {
            harness.say("kept", [WatchLibrary.order, WatchLibrary.items.map(item => item.title), WatchLibrary.total, WatchLibrary.load.stale]);
            LeftSidebar.open("watch");
        }],
        [() => harness.section && !WatchLibrary.load.stale && harness.covers().length > 6 && GlobalStates.sidebarLeftSlide.progress === 1 && Library.calendar.items.length > 0, () => {
            harness.say("first page", [WatchLibrary.total, harness.section.note, harness.first()]);
            harness.say("cells", [harness.all(harness.section, "libraryCover").length, harness.section.covers.cellCount]);
        }],
        [() => WatchLibrary.items[0].cover.length > 0, () => {
            harness.say("cover", WatchLibrary.items[0].cover);
            harness.say("this week", harness.all(content, "calendarRow").map(row => [row.label, row.tappable]));
            harness.all(content, "calendarRow")[0].tapped();
            harness.say("its page", harness.all(content, "watchTab")[0].askedItem);
            harness.all(content, "watchTab")[0].closeItem(true);
            harness.flick.smoothScroll = false;
            harness.flick.contentY = harness.flick.contentHeight - harness.flick.height; // Its end, over and over while a page comes
        }],
        [() => { harness.flick.contentY = harness.flick.contentHeight - harness.flick.height; return WatchLibrary.items.length === 130 && harness.waited > 10; }, () => {
            harness.say("paged", [WatchLibrary.items.length, new Set(WatchLibrary.items.map(item => item.itemId)).size, WatchLibrary.more]);
            harness.say("cells at the end", harness.all(harness.section, "libraryCover").length === harness.section.covers.cellCount);
            WatchLibrary.genre = "Slow";
            harness.say("asked slow", [WatchLibrary.items.length, WatchLibrary.total]);
        }],
        [() => harness.waited > 12, () => {
            harness.say("while it loads", [harness.section.view.status, harness.titles(), harness.section.note]);
            WatchLibrary.genre = "Drama";
        }],
        [() => WatchLibrary.held !== null && harness.first().includes("Drama"), () => harness.say("drama", [harness.first(), harness.section.note])],
        [() => harness.waited > 45, () => {
            harness.say("late answer dropped", [harness.first(), WatchLibrary.items.every(item => item.title.includes("Drama")), harness.mixed]);
            harness.flick.contentY = harness.section.start();
            harness.log = [harness.flick.contentY];
            WatchLibrary.genre = "Few";
        }],
        [() => harness.covers().length === 4 && harness.waited > 20, () => {
            harness.say("shorter list", [harness.log[0] > 0, harness.flick.contentY === harness.log[0], harness.section.note]);
            WatchLibrary.genre = "None";
        }],
        [() => harness.find("libraryEmpty") !== null, () => {
            harness.say("nothing", [harness.flick.contentY === harness.log[0], harness.said(harness.find("libraryEmpty")), harness.section.note, harness.covers().length]);
            KeyNav.focus(harness.find("libraryShowAll"));
            harness.key(Qt.Key_Space);
            harness.say("shown all", [WatchLibrary.kind, WatchLibrary.genre, harness.focused().objectName]);
        }],
        [() => harness.covers().length > 4, () => { KeyNav.shown = false; WatchLibrary.genre = "Broken"; }],
        [() => WatchLibrary.load.status === "error" && harness.section.view.status === "error" && harness.waited > 15, () => {
            harness.say("failed", [harness.said(harness.section.covers.parent), harness.section.covers.visible, harness.section.note]);
            harness.log = [WatchLibrary.asked];
            harness.find("tryAgain").clicked();
            harness.say("tried again", [WatchLibrary.asked > harness.log[0], WatchLibrary.load.retrying]);
        }],
        [() => !WatchLibrary.load.retrying, () => WatchLibrary.genre = "Torn"],
        [() => harness.covers().length > 4, () => harness.flick.contentY = harness.flick.contentHeight],
        [() => WatchLibrary.moreFailed, () => harness.say("torn", [WatchLibrary.items.length, harness.said(harness.find("libraryMore"))])],
        [() => harness.waited > 15, () => {
            WatchLibrary.showAll();
        }],
        [() => WatchLibrary.held !== null && harness.first() === "title all  0", () => {
            Library.video("watched", "title-all--0");
            harness.say("marked", WatchLibrary.items[0].played);
        }],
        [() => !WatchLibrary.items[0].played && !WatchLibrary.load.refreshing && Library.writesDone === 1, () => {
            harness.say("taken back", WatchLibrary.items[0].played);
            WatchLibrary.setOrder("year");
        }],
        [() => harness.first() === "year all  0", () => {
            WatchLibrary.kind = "film";
            WatchLibrary.genre = "Drama";
        }],
        [() => harness.first() === "year film Drama 0", () => { harness.say("mixed", harness.mixed); GlobalStates.sidebarLeftOpen = false; harness.log = [WatchLibrary.asked]; }],
        [() => !GlobalStates.sidebarLeftSlide.shown && WatchLibrary.held !== null, () => {}],
        [() => harness.waited > 10, () => {
            harness.say("closed", [WatchLibrary.order, WatchLibrary.kind, WatchLibrary.genre, harness.section.view.items[0].title, WatchLibrary.load.refreshing]);
            LeftSidebar.open("watch");
        }],
        [() => !WatchLibrary.load.stale && !WatchLibrary.load.refreshing && WatchLibrary.held !== null, () => harness.say("opened again", harness.section.live.items[0].title)],
    ]
'''

READ = '''
    readonly property var steps: [
        [() => harness.waited > 5, () => {
            Library.applyRead({libraries: [{id: 1, name: "Books"}, {id: 2, name: "Manga"}], continue: [], genres: [1, 2, 3, 4].map(id => ({id, title: "Genre " + id})),
                series: [[1, "Cinder 10", "cinder 000010", 1], [2, "The Birches", "birches", 2], [3, "Cinder 9", "cinder 000009", 1]].map(([seriesId, title, sort, libraryId]) =>
                    ({seriesId, libraryId, title, sort, subtitle: "Books", cover: "", progress: 0, url: ""}))});
            Library.read.succeed(true);
            Library.readFetchedAt = Date.now();
            LeftSidebar.open("read");
        }],
        [() => harness.covers().length === 3 && GlobalStates.sidebarLeftSlide.progress === 1, () => {
            harness.say("newest", [harness.titles(), harness.section.note]);
            ReadLibrary.setOrder("author");
            harness.say("authors on their way", [ReadLibrary.missing !== null, harness.section.live.items.length, harness.section.live.status]);
        }],
        [() => ReadLibrary.missing === null && harness.covers().length === 3, () => {
            harness.say("by author", harness.covers().map(cover => [cover.item.title, cover.item.subtitle]));
            ReadLibrary.setOrder("title");
        }],
        [() => harness.section.view.listing.startsWith("title"), () => {
            harness.say("by title", harness.titles());
            ReadLibrary.setGenre(Library.genres[0]); // Slow
            harness.say("a genre on its way", [harness.section.live.items.length, harness.section.live.status]);
            ReadLibrary.setGenre(Library.genres[1]);
        }],
        [() => harness.covers().length === 2, () => harness.say("second genre", [harness.titles(), harness.section.note])],
        [() => harness.waited > 45, () => {
            harness.say("late genre dropped", harness.titles());
            ReadLibrary.setGenre(Library.genres[0]);
            harness.say("fading out", [harness.section.live.status, harness.titles()]);
            ReadLibrary.setGenre(Library.genres[1]);
            harness.all(content, "readTab")[0].setFilter({kind: "library", id: 1, title: "Books"});
        }],
        [() => harness.covers().length === 1, () => {
            harness.say("genre in a library", [harness.titles(), harness.section.note]);
            ReadLibrary.setGenre(Library.genres[2]);
        }],
        [() => harness.find("libraryShowAll") !== null, () => { harness.find("libraryShowAll").clicked(); harness.say("all again", [ReadLibrary.genre, harness.all(content, "readTab")[0].filter]); }],
        [() => harness.covers().length === 3, () => ReadLibrary.setGenre(Library.genres[3])],
        [() => harness.section.view.status === "error", () => { harness.say("genre failed", harness.said(harness.section.covers.parent)); GlobalStates.sidebarLeftOpen = false; }],
        [() => !GlobalStates.sidebarLeftSlide.shown, () => harness.say("closed", [ReadLibrary.genre, harness.section.view.items.length, ReadLibrary.order])],
    ]
'''

KEYS = '''
    function spoken(item) { return item.Accessible.name; }
    readonly property var steps: [
        [() => harness.waited > 5, () => {
            harness.say("broken", WatchLibrary.load.has);
            LeftSidebar.open("watch");
        }],
        [() => harness.section && harness.covers().length > 6 && GlobalStates.sidebarLeftSlide.progress === 1, () => {
            const grid = harness.section.covers; // End while every cell past the first page is still being made, over the frames after
            const cells = Array.from(grid.children).filter(cell => cell.index >= grid.page && cell.build !== undefined);
            cells.forEach(cell => { cell.active = false; cell.build(); });
            const loading = cells.filter(cell => cell.status === Loader.Loading).length;
            harness.say("end while it builds", [loading > 0, grid.endCover(true)?.item.title === WatchLibrary.items[WatchLibrary.items.length - 1].title]);
            harness.section.flickable.contentY = 0;
            harness.section.flickable.smoothScroll = false;
            KeyNav.focus(harness.find("libraryOrder"));
            harness.say("order named", harness.spoken(harness.focused()));
            harness.key(Qt.Key_Space);
            harness.say("order menu", harness.menu().entries.map(entry => [entry.text, entry.icon]));
            harness.key(Qt.Key_Down);
            harness.key(Qt.Key_Return);
            harness.say("ordered", [WatchLibrary.order, harness.focused().objectName, harness.section.view.listing.split("\\n")[0]]);
        }],
        [() => harness.first() === "title all  0", () => {
            harness.key(Qt.Key_Tab);
            harness.say("tab to the chips", harness.focused().objectName);
            harness.key(Qt.Key_Right);
            harness.say("films", [WatchLibrary.kind, harness.focused().objectName]);
            harness.key(Qt.Key_Right);
            harness.key(Qt.Key_Right);
            harness.say("genre only landed on", [WatchLibrary.kind, harness.focused().objectName, harness.menu() === null, harness.spoken(harness.focused())]);
            harness.key(Qt.Key_Space);
            harness.say("genre menu", harness.menu().entries.map(entry => entry.text));
            harness.key(Qt.Key_Down);
            harness.key(Qt.Key_Down);
            harness.key(Qt.Key_Return);
            harness.say("genre picked", [WatchLibrary.genre, harness.find("filterGenre").label, harness.spoken(harness.find("filterGenre"))]);
        }],
        [() => harness.first() === "title series Drama 0", () => {
            harness.key(Qt.Key_Tab);
            harness.say("tab to the covers", [harness.focused().item.title, harness.spoken(harness.focused())]);
            harness.key(Qt.Key_Right);
            harness.key(Qt.Key_Down);
            harness.say("down a row", harness.focused().parent.at - harness.section.covers.columns);
            harness.key(Qt.Key_End);
            harness.say("end", harness.focused().item.title);
        }],
        [() => WatchLibrary.items.length === 120, () => {
            harness.key(Qt.Key_Home);
            harness.say("home", harness.focused().item.title);
            harness.key(Qt.Key_Return);
            harness.say("opened", [harness.all(content, "watchTab")[0].askedItem, GlobalStates.sidebarLeftOpen]);
            harness.all(content, "watchTab")[0].closeItem(true);
            WatchLibrary.kind = "all";
            WatchLibrary.genre = "None";
        }],
        [() => harness.find("libraryShowAll") !== null && harness.waited > 15, () => { // By Qt's own Tab, which only the ring tells
            KeyNav.shown = false;
            harness.find("libraryShowAll").forceActiveFocus(Qt.TabFocusReason);
            harness.key(Qt.Key_Space);
            harness.say("after show all", [WatchLibrary.genre, harness.focused().objectName]);
            WatchLibrary.genre = "Torn";
        }],
        [() => WatchLibrary.items.length === 60 && harness.first() === "title all Torn 0", () => harness.section.flickable.contentY = harness.section.flickable.contentHeight],
        [() => WatchLibrary.moreFailed && !WatchLibrary.moreLoading, () => {
            KeyNav.focus(harness.all(harness.find("libraryMore"), "tryAgain")[0]);
            harness.key(Qt.Key_Space);
            harness.say("asking again", [WatchLibrary.moreLoading, harness.all(harness.find("libraryMore"), "tryAgain").map(button => [button.visible, button.busy])]);
        }],
        [() => !WatchLibrary.moreLoading, () => {
            harness.say("failed again", [WatchLibrary.items.length, harness.focused().objectName]);
            harness.key(Qt.Key_Space);
        }],
        [() => !WatchLibrary.moreLoading, () => harness.say("came", [WatchLibrary.items.length >= 120, harness.focused().item?.title])],
    ]
'''


AUTHORS = '''
    function how() { return [ReadLibrary.missing === null, harness.section.live.items.length, harness.section.note]; }
    readonly property var steps: [
        [() => harness.waited > 5, () => {
            Library.applyRead({libraries: [{id: 1, name: "Books"}], continue: [], genres: [],
                series: Array.from({length: 100}, (_, n) => ({seriesId: n + 1, libraryId: 1, title: "Cinder " + n, sort: "cinder " + n, subtitle: "Books", cover: "", progress: 0, url: ""}))});
            Library.read.succeed(true);
            Library.readFetchedAt = Date.now();
            LeftSidebar.open("read");
        }],
        [() => harness.covers().length > 6 && GlobalStates.sidebarLeftSlide.progress === 1 && harness.waited > 20, () => {
            harness.say("with another order", ReadLibrary.authorsLoad.status);
            ReadLibrary.setOrder("author");
        }],
        [() => ReadLibrary.authorsTold > 0 && harness.section.view.listing.startsWith("author"), () => harness.say("half of them", harness.how())],
        [() => harness.section.view.status === "error", () => {
            harness.say("failed halfway", [harness.how(), harness.said(harness.find("libraryState"))]);
            harness.find("tryAgain").clicked();
        }],
        [() => ReadLibrary.authorsTold > 0, () => {
            harness.say("trying again", [harness.how(), harness.find("tryAgain").busy]);
            GlobalStates.sidebarLeftOpen = false;
        }],
        [() => !GlobalStates.sidebarLeftSlide.shown, () => harness.say("closed", [ReadLibrary.authorAsk === null, ReadLibrary.authorsLoad.status])],
        [() => harness.waited > 45, () => LeftSidebar.open("read")],
        [() => ReadLibrary.missing === null, () => harness.say("all kept", [harness.how(), ReadLibrary.authorsTold, harness.section.live.items[0].subtitle, ReadLibrary.authorsLoad.refreshing])],
        [() => ReadLibrary.authorsLoad.error.length > 0 && harness.find("libraryState") !== null, () => {
            harness.say("old", [harness.how(), harness.said(harness.find("libraryState"))]);
            harness.find("tryAgain").clicked();
        }],
        [() => ReadLibrary.authorAsk === null, () => {
            harness.say("fresh", [harness.how(), harness.find("libraryState") === null, harness.section.live.items[0].subtitle]);
            ReadLibrary.askAuthors();
        }],
        [() => ReadLibrary.authorsTold > 0, () => {
            ReadLibrary.setOrder("title");
            harness.say("another order", [ReadLibrary.authorAsk === null, ReadLibrary.authorsLoad.refreshing, ReadLibrary.authorsLoad.has]);
        }],
        [() => harness.waited > 45, () => {
            ReadLibrary.authorsLoad.clear(); // As a first time
            ReadLibrary.setOrder("author");
        }],
        [() => ReadLibrary.missing === null && harness.section.view.listing.startsWith("author") && harness.find("libraryState") !== null, () => {
            harness.say("one missing", [harness.how(), harness.section.live.items[99].title, harness.said(harness.find("libraryState")), harness.find("libraryResults").popupStateNote]);
            harness.find("tryAgain").clicked();
        }],
        [() => ReadLibrary.authorsTold > 0, () => {
            const busy = harness.find("tryAgain").busy;
            ReadLibrary.setOrder("title");
            harness.say("stopped asking for it", [busy, ReadLibrary.authorsLoad.refreshing, ReadLibrary.authorsLoad.errorKind]);
            ReadLibrary.setOrder("author");
        }],
        [() => ReadLibrary.authorAsk === null, () => harness.say("it came", [harness.how(), harness.section.live.items[99].subtitle, ReadLibrary.authorsLoad.error])],
    ]
'''


class ListingHarness(ShellHarnessTest):
    CONFIG = {'bar': {'jellyfin': {'enable': True, 'url': 'http://127.0.0.1:9'}}}
    KEPT_SERVICES = sidebar.SidebarReadWatchTest.KEPT_SERVICES

    def install_script(self):
        self.asked_log = self.home / 'asked.jsonl'
        self.kept = self.home / 'cache/quickshell/media/library/video-list.json'
        self.kept.parent.mkdir(parents=True, exist_ok=True)
        self.cover = str(self.config / 'assets/demo/covers/alice-s-adventures-in-wonderland.jpg')
        (self.config / 'scripts/homeserver/library.py').write_text(SCRIPT.replace('LOG', repr(str(self.asked_log))).replace('COVER', repr(self.cover)).replace('KEPT', repr(str(self.kept))))

    def asked(self, command):
        return [args for name, *args in map(json.loads, self.asked_log.read_text().splitlines()) if name == command]

    def remembered(self):
        return json.loads((self.home / 'state/quickshell/states.json').read_text())['library']


class WatchListingTest(ListingHarness):
    SHELL = SHELL.replace('STEPS', WATCH)

    def test_watch(self):
        self.install_script()
        states = self.home / 'state/quickshell'
        states.mkdir(parents=True, exist_ok=True)
        (states / 'states.json').write_text(json.dumps({'library': {'watchOrder': 'title'}}))
        self.kept.write_text(json.dumps({'state': 'ok', 'order': 'title', 'total': 9, 'next': '', 'at': 1798000000000, 'items': [
            {'itemId': 'title-all--0', 'title': 'title all  0', 'subtitle': '', 'kind': 'Movie', 'cover': '', 'played': False, 'progress': 0, 'url': ''}]}))
        seen = {key: json.loads(value) for key, value in self.run_harness().items()}
        self.assertEqual(seen['kept'], ['title', ['title all  0'], 9, True], 'the order remembered, and what was kept of it until Jellyfin answers')
        self.assertEqual(seen['first page'], [130, '130 titles', 'title all  0'])
        built, pool = seen['cells']
        self.assertLessEqual(built, pool)
        self.assertLess(pool, 40, 'a few dozen cells for 130 titles')
        self.assertTrue(seen['cells at the end'], 'the same ones at its end')
        self.assertEqual(seen['cover'], self.cover, 'a cover that came after its page')
        self.assertEqual(seen['this week'], [['Lantern Bay', True], ['Elsewhere', False]], 'only a series Jellyfin has can be opened')
        self.assertEqual(seen['its page'], 'lantern')

        self.assertEqual(seen['paged'], [130, 130, False])
        asks = self.asked('video-list')
        pages = [args[3] for args in asks[:next(at for at, args in enumerate(asks) if args[2] == 'Slow')] if args[3]]
        self.assertEqual(pages, ['60', '120'], 'each page asked for once')

        self.assertEqual(seen['asked slow'], [0, 0], 'the titles held go with their listing')
        self.assertEqual(seen['while it loads'], ['loading', [], 'Loading…'])
        self.assertEqual(seen['drama'], ['title all Drama 0', '130 titles'])
        self.assertEqual(seen['late answer dropped'], ['title all Drama 0', True, 0])
        self.assertEqual(seen['shorter list'], [True, True, '4 titles'], 'the page stays where it was scrolled to')
        self.assertEqual(seen['nothing'], [True, ['Nothing matches', 'Show all'], '0 titles', 0])
        self.assertEqual(seen['shown all'], ['all', '', 'kind-all'], 'and the keys go on from the chips')
        self.assertEqual(seen['failed'], [["Can't reach Jellyfin: no answer", 'Try again'], False, ''])
        self.assertEqual(seen['tried again'], [True, True])
        self.assertEqual(seen['torn'], [60, ["Couldn't load more", 'Try again']], 'what came stays')
        self.assertTrue(seen['marked'], 'at once')
        self.assertFalse(seen['taken back'], 'Jellyfin refused it')
        self.assertEqual(seen['mixed'], 0, "no title ever stood in another listing's place")
        self.assertEqual(seen['closed'], ['year', 'all', '', 'year all  kept', False], 'the filters go with the sidebar, the order stays, and nothing is asked for')
        self.assertEqual(seen['opened again'], 'year all  0')
        self.assertEqual([args[:3] for args in self.asked('video-list') if not args[3]][-2:], [['year', 'film', 'Drama'], ['year', 'all', '']], 'the opening asks, the closing did not')
        self.assertEqual(self.remembered()['watchOrder'], 'year')


class ReadListingTest(ListingHarness):
    SHELL = SHELL.replace('STEPS', READ)

    def test_read(self):
        self.install_script()
        self.kept.write_text('{"order": "new')  # Broken, it counts as none
        seen = {key: json.loads(value) for key, value in self.run_harness().items()}
        self.assertEqual(seen['newest'], [['Cinder 10', 'The Birches', 'Cinder 9'], '3 titles'], 'as Kavita lists them')
        self.assertEqual(seen['authors on their way'], [True, 0, 'loading'], 'not half in order')
        self.assertEqual(seen['by author'], [['The Birches', 'Ada Birch'], ['Cinder 10', 'Zoe Ames'], ['Cinder 9', 'Books']], 'saying whose each is, the one with none last')
        self.assertEqual(seen['by title'], ['The Birches', 'Cinder 9', 'Cinder 10'])
        self.assertEqual(seen['a genre on its way'], [0, 'loading'])
        self.assertEqual(seen['second genre'], [['The Birches', 'Cinder 9'], '2 titles'])
        self.assertEqual(seen['late genre dropped'], ['The Birches', 'Cinder 9'])
        self.assertEqual(seen['fading out'], ['loading', ['The Birches', 'Cinder 9']], 'its covers leave by fading, not at once')
        self.assertEqual(seen['genre in a library'], [['Cinder 9'], '1 title'])
        self.assertEqual(seen['all again'], [None, None])
        self.assertEqual(seen['genre failed'], ["Can't reach Kavita: no answer", 'Try again'])
        self.assertEqual(seen['closed'], [None, 3, 'title'])
        self.assertEqual(self.remembered()['readOrder'], 'title')
        self.assertEqual(len(self.asked('authors')), 1)


class ReadAuthorsTest(ListingHarness):
    """A hundred series' authors, over the runs of library.py that each of RUNS is: how many were kept, how many come, and how it ends"""
    SHELL = SHELL.replace('STEPS', AUTHORS)
    RUNS = """
    run = sum('"authors"' in line for line in open(LOG))
    kept, came, state = [(0, 64, 'unreachable'), (64, 64, 'ok'), (120, 120, 'unreachable'), (120, 120, 'ok'), (120, 120, 'ok'),
                         (0, 99, 'incomplete'), (99, 100, 'ok'), (99, 100, 'ok')][run - 1]
    names = lambda first, last, name: {str(n): {'names': f'{name} {n:03}', 'sort': f'{name} {n:03}'} for n in range(first, last + 1)}
    if kept:
        say(kept=names(1, kept, 'Kept'), at=1798000000000)
        time.sleep(0.8)
    say(authors=names(1, came, 'Ames'))
    time.sleep(0.5)
    with open(LOG, 'a') as log:
        log.write(json.dumps([f'ended {run}']) + chr(10))
    say(state=state, error='' if state == 'ok' else 'no answer')
"""

    def test_the_authors(self):
        self.install_script()
        script = self.config / 'scripts/homeserver/library.py'
        before, after = script.read_text().split("elif command == 'authors':")
        script.write_text(before + "elif command == 'authors':" + self.RUNS.replace('LOG', repr(str(self.asked_log))) + after[after.index("elif command == 'watch':"):])
        seen = {key: json.loads(value) for key, value in self.run_harness().items()}
        self.assertEqual(seen['with another order'], 'idle', 'nobody is asked until the Author order is on')
        self.assertEqual(seen['half of them'], [False, 0, 'Authors: 64 of 100'], 'most are known, and none is shown half in order')
        self.assertEqual(seen['failed halfway'], [[False, 0, ''], ["Can't reach Kavita: no answer", 'Try again']])
        self.assertEqual(seen['trying again'], [[False, 0, 'Authors: 64 of 100'], True], 'the button stays, busy, and the heading counts')
        self.assertEqual(seen['closed'], [True, 'idle'])
        self.assertEqual(seen['all kept'], [[True, 100, '100 titles'], 100, 'Kept 001', True], 'all that was kept shows at once, a series that went not counted')
        self.assertEqual(seen['old'][0][:2], [True, 100])
        self.assertEqual(seen['old'][1], ["Can't reach Kavita", 'no answer', 'Try again'])
        self.assertEqual(seen['fresh'], [[True, 100, '100 titles'], True, 'Ames 001'])
        self.assertEqual(seen['another order'], [True, False, True])
        self.assertEqual(seen['one missing'], [[True, 100, '100 titles'], 'Cinder 99', ["Kavita's answer is incomplete", "no answer", 'Try again'], ''],
                         'the order shows, with that one last, and nothing says it is old')
        self.assertEqual(seen['stopped asking for it'], [True, False, 'incomplete'])
        self.assertEqual(seen['it came'], [[True, 100, '100 titles'], 'Ames 100', ''])
        ends = [json.loads(line)[0] for line in self.asked_log.read_text().splitlines() if 'ended' in line]
        self.assertEqual(ends, ['ended 1', 'ended 3', 'ended 4', 'ended 6', 'ended 8'], 'the run that closing stopped, and those another order did, went no further')


class ListingKeysTest(ListingHarness):
    SHELL = SHELL.replace('STEPS', KEYS)

    def test_from_the_keyboard(self):
        self.install_script()
        self.kept.write_text('{"order": "newest", "items": 5}')  # Broken, it counts as none
        seen = {key: json.loads(value) for key, value in self.run_harness().items()}
        self.assertFalse(seen['broken'], 'nothing is made of the broken file')
        self.assertEqual(seen['end while it builds'], [True, True])
        self.assertEqual(seen['order named'], 'Order, Newest')
        self.assertEqual(seen['order menu'], [['Newest', 'check'], ['Title', ''], ['Year', ''], ['Not watched first', '']])
        self.assertEqual(seen['ordered'], ['title', 'libraryOrder', 'title'], 'at once, with the focus back on the button')
        self.assertEqual(seen['tab to the chips'], 'kind-all')
        self.assertEqual(seen['films'], ['film', 'kind-film'], 'the arrows pick as they go')
        self.assertEqual(seen['genre only landed on'], ['series', 'filterGenre', True, 'Genre'])
        self.assertEqual(seen['genre menu'], ['Any genre', 'Broken', 'Drama', 'Few', 'None', 'Slow', 'Torn'])
        self.assertEqual(seen['genre picked'], ['Drama', 'Drama', 'Genre, Drama'])
        self.assertEqual(seen['tab to the covers'], ['title series Drama 0', 'title series Drama 0, 2020'])
        self.assertEqual(seen['down a row'], 1)
        self.assertEqual(seen['end'], 'title series Drama 59', 'the last that has come, though its cell was not made')
        self.assertEqual(seen['home'], 'title series Drama 0')
        self.assertEqual(seen['opened'], ['title-series-Drama-0', True], 'its page, in the tab')
        self.assertEqual(seen['after show all'], ['', 'kind-all'], 'the row goes, and the keys stay')
        self.assertEqual(seen['asking again'], [True, [[True, True]]], 'the button stays while it asks')
        self.assertEqual(seen['failed again'], [60, 'tryAgain'])
        self.assertEqual(seen['came'], [True, 'title all Torn 60'], 'the button goes, and the keys go on from the first that came')


if __name__ == '__main__':
    unittest.main()
