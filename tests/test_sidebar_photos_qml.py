#!/usr/bin/env python3
"""The left sidebar's Photos tab (sidebarLeft/photos/PhotosTab.qml) and the bar's Photos pill (PhotosBar) in isolated,
offscreen Quickshell, with Immich's answer from a stand-in for library.py: the tab's page, made in the background
while the sidebar is shut, asks Immich nothing, nor does choosing the tab while shut; showing it asks once, and showing it again while that answer is fresh asks nothing more; what
it shows from the answer; a click on a photo opens it full screen, on a memory its first photo, both with the sidebar left open, and on an
album its page, whose photos come a page at a time and open the same way; See all, and a memory whose photos weren't listed, open Immich's
web client and leave; each state says what to do; and the pill opens and closes the sidebar on Photos. PhotosCardTest does the same for the pill's hover card
(PhotosPopup): built and shut it asks nothing, opening it asks only while the answer is stale, and it shows On this day
and the latest photos, a cover opening in Immich and See all opening the tab. library.py's own tests cover what it asks
Immich.

Run with: python3 tests/run.py sidebar_photos
"""
import json
import os
import unittest
from unittest import mock

from shell_harness import ShellHarnessTest

BASE = 'https://photos.invalid'
ANSWER = {
    'state': 'ok', 'error': '',
    'memories': [{'id': 'm3', 'year': 2023, 'title': '3 years ago', 'subtitle': '2 items', 'count': 2, 'cover': '',
                  'url': f'{BASE}/memories/m3',
                  'assets': [{'id': f'm3-{n}', 'video': False, 'taken': '2023-12-19T09:30:00Z', 'url': f'{BASE}/photos/m3-{n}'} for n in (1, 2)]},
                 {'id': 'm9', 'year': 2017, 'title': '9 years ago', 'subtitle': '1 item', 'count': 1, 'cover': '',
                  'url': f'{BASE}/memories/m9'}],  # Kept from before a memory's photos were listed
    'recent': [{'id': 'p1', 'cover': '', 'video': False, 'taken': '2026-12-18T09:30:00Z', 'url': f'{BASE}/photos/p1'},
               {'id': 'p2', 'cover': '', 'video': True, 'taken': '2026-12-17T09:30:00Z', 'url': f'{BASE}/photos/p2'}],
    'albums': [{'id': f'a{n}', 'title': f'Album {n}', 'subtitle': f'{n} items', 'count': 200, 'order': 'asc', 'cover': '', 'url': f'{BASE}/albums/a{n}'}
               for n in range(1, 21)],  # More than the tab shows at any width
}


def album_page(first, count, next):
    return {'state': 'ok', 'error': '', 'next': next,
            'photos': [{'id': f'in-{n}', 'cover': '', 'video': False, 'taken': '2026-12-18T09:30:00Z', 'url': f'{BASE}/photos/in-{n}'}
                       for n in range(first, first + count)]}


# Album 1 has two pages, and then a third that fails; album 2 has nothing; album 3 is refused
ALBUM_PAGES = {('a1', ''): album_page(0, 120, 'c1'), ('a1', 'c1'): album_page(120, 40, 'c2'), ('a2', ''): album_page(0, 0, ''),
               ('a3', ''): {'state': 'rejected', 'error': 'Missing required permission: album.read'}}
# Stands in for python3: writes down how it was called, and answers as `library.py photos` and `album` do (any other command fails)
STAND_IN = '''#!/bin/sh
printf '%s\\n' "python3 $*" >> "LOG"
case "$2" in
photos) cat "ANSWERS/photos" ;;
album) cat "ANSWERS/$4-$6" ;;
photo-play) echo '{"state": "ok", "error": ""}' ;;
*) exit 1 ;;
esac
'''
XDG_OPEN = '''#!/bin/sh
printf '%s\\n' "xdg-open $*" >> "LOG"
'''

HARNESS = '''//@ pragma UseQApplication
//@ pragma Env QT_QUICK_CONTROLS_STYLE=Basic

import qs
import qs.modules.common
import qs.services
import qs.modules.ii.sidebarLeft
import qs.modules.ii.bar.homeserver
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
    function visibleText(item) {
        if (!item.visible)
            return [];
        const text = typeof item.text === "string" && item.text.length > 0 && item.iconSize === undefined ? [item.text] : [];
        for (const child of item.children)
            text.push(...harnessRoot.visibleText(child));
        return text;
    }
    function tiles(grid) { // Each one in its place (TurnLoader), made now if its turn is to come
        return grid.children.filter(child => child.atOnce !== undefined && child.visible).map(place => {
            RowTurns.now(place);
            return place.item;
        });
    }
    function full() {
        return [Immich.full?.key, Immich.full?.id, GlobalStates.sidebarLeftOpen];
    }
    function albumBack() {
        harnessRoot.find(harnessRoot.find(content, "albumPage"), "backButton").clicked();
    }
    function album(at) {
        harnessRoot.tiles(harnessRoot.find(content, "albumsGrid"))[at].activated();
    }
    function albumSays() {
        const callout = harnessRoot.find(content, "albumState");
        return [callout.visible, callout.text];
    }
    function albumIds() {
        const ids = harnessRoot.find(content, "albumGrid").items.map(photo => photo.id);
        return [ids.length, ids[0], ids[ids.length - 1]];
    }
    function log(name, value) {
        console.log("TEST " + name + ": " + JSON.stringify(value));
    }

    FloatingWindow { // For the polish pass that lays out a change of width
        implicitWidth: 1000
        implicitHeight: 1000
        Item {
            id: sidebar
            width: 460
            height: 900
            HomeSidebarContent {
                id: content
                scopeRoot: harnessRoot
            }
        }
        PhotosBar {
            id: pill
            y: 900
        }
    }
    function photosMenu() {
        return Array.from(harnessRoot.find(content, "photosTab").data).find(child => child.objectName === "itemMenu");
    }
    // The photos the album's tiles in the view show, by row and column
    function inView() {
        const flick = harnessRoot.find(content, "albumFlick");
        return harnessRoot.tiles(harnessRoot.find(content, "albumGrid"))
            .filter(tile => tile.parent.y + tile.height / 2 > flick.contentY && tile.parent.y + tile.height / 2 < flick.contentY + flick.height)
            .sort((a, b) => a.parent.y - b.parent.y || a.parent.x - b.parent.x).map(tile => parseInt(tile.item.id.slice(3)));
    }

    StepTimer { // Until the Photos page is made in the background, for 5 s at most, before the tab is chosen or opened
        interval: 100
        running: Config.ready && ForkConfig.ready
        property int waited: 0
        onFired: {
            const page = harnessRoot.find(content, "page-photos");
            if (page.item === null && ++waited <= 50)
                return;
            stop();
            harnessRoot.log("tabs", content.tabButtonList.map(tab => tab.key));
            harnessRoot.log("built while shut", [page.asynchronous, page.item !== null, Immich.load.status]);
            LeftSidebar.chosen = "photos"; // The sidebar still shut
            step.start();
        }
    }
    property int at: 0
    property var steps: [
        () => {
            harnessRoot.log("chosen while shut", [content.pageIndex, Immich.load.status]);
            LeftSidebar.open("photos"); // As `qs ipc call sidebarTab open photos`
        },
        () => {
            const tab = harnessRoot.find(content, "photosTab");
            harnessRoot.log("shown", [LeftSidebar.tab, Immich.load.status, harnessRoot.visibleText(tab)]);
            harnessRoot.log("memories", harnessRoot.find(tab, "memoriesShelf").items.map(item => item.title));
            harnessRoot.log("recent", harnessRoot.tiles(harnessRoot.find(tab, "recentGrid")).map(tile => tile.item.id));
            harnessRoot.log("albums", harnessRoot.tiles(harnessRoot.find(tab, "albumsGrid")).map(tile => tile.item.title));
            harnessRoot.fetchedAt = Immich.fetchedAt;
            GlobalStates.sidebarLeftOpen = false;
            GlobalStates.sidebarLeftOpen = true; // Shown again while the answer is fresh
        },
        () => {
            harnessRoot.log("fresh again", Immich.fetchedAt === harnessRoot.fetchedAt);
            harnessRoot.tiles(harnessRoot.find(content, "recentGrid"))[1].activated();
            harnessRoot.log("photo opened", harnessRoot.full());
            LeftSidebar.openMenu.pressedElsewhere(); // What a press outside the sidebar does, for the topmost
            harnessRoot.log("pressed outside", [Immich.full, GlobalStates.sidebarLeftOpen]);
            const cell = harnessRoot.tiles(harnessRoot.find(content, "recentGrid"))[0];
            cell.menuRequested();
            const menu = harnessRoot.photosMenu();
            harnessRoot.log("menu", menu.entries.map(entry => entry.separator ? "---" : entry.text));
            menu.entries[0].action();
            harnessRoot.log("menu's Open", harnessRoot.full());
            const memories = harnessRoot.find(content, "memoriesShelf");
            memories.activated(memories.items[0]);
            harnessRoot.log("memory opened", harnessRoot.full());
            Immich.closeFull();
            harnessRoot.log("full closed", [GlobalStates.sidebarLeftOpen, LeftSidebar.tab]);
            memories.activated(memories.items[1]);
            harnessRoot.log("unlisted memory opened", [Immich.full, GlobalStates.sidebarLeftOpen]);
            GlobalStates.sidebarLeftOpen = true;
            harnessRoot.album(0);
            harnessRoot.log("album asked", harnessRoot.albumSays());
        },
        () => {
            harnessRoot.log("album", [harnessRoot.visibleText(harnessRoot.find(content, "albumPage"))[0], Immich.album?.id, harnessRoot.albumIds()]);
            const grid = harnessRoot.find(content, "albumGrid");
            harnessRoot.tiles(grid).find(tile => tile.item.id === "in-1").activated();
            harnessRoot.log("album photo opened", [...harnessRoot.full(), Immich.photosOf("a1").length, Immich.countOf("a1")]);
            Immich.closeFull();
            harnessRoot.log("full closed in album", [GlobalStates.sidebarLeftOpen, Immich.album?.id]);
            Immich.moreAlbum();
            Immich.moreAlbum(); // While it's on its way: once
        },
        () => {
            harnessRoot.log("second page", harnessRoot.albumIds());
            const flick = harnessRoot.find(content, "albumFlick");
            harnessRoot.log("tiles", [harnessRoot.tiles(harnessRoot.find(content, "albumGrid")).length, harnessRoot.inView()]);
            flick.smoothScroll = false;
            flick.contentY = harnessRoot.find(content, "albumGrid").cellHeight * 20;
            harnessRoot.log("scrolled", harnessRoot.inView());
            sidebar.width = 900; // As Ctrl+O
        },
        () => {
            harnessRoot.log("widened", [harnessRoot.find(content, "albumGrid").columns, harnessRoot.inView()]);
            sidebar.width = 460;
        },
        () => {
            harnessRoot.log("narrowed", harnessRoot.inView());
            const flick = harnessRoot.find(content, "albumFlick"); // To the end, for the page that fails, and left there
            flick.smoothScroll = false; // At once: each step of a scroll may ask again
            flick.contentY = flick.contentHeight - flick.height;
        },
        () => {
            harnessRoot.log("page failed", [harnessRoot.albumIds()[0], Immich.albumFailed, ...harnessRoot.albumSays()]);
            harnessRoot.albumBack();
            harnessRoot.log("back", [harnessRoot.find(content, "photosTab").albumOpen, GlobalStates.sidebarLeftOpen]);
            harnessRoot.album(1);
        },
        () => {
            harnessRoot.log("empty album", harnessRoot.albumSays());
            harnessRoot.albumBack();
            harnessRoot.album(2);
        },
        () => {
            harnessRoot.log("refused album", harnessRoot.albumSays());
            harnessRoot.albumBack();
            harnessRoot.album(3);
        },
        () => {
            harnessRoot.log("unanswered album", harnessRoot.albumSays());
            GlobalStates.sidebarLeftOpen = false;
        },
        () => {
            harnessRoot.log("album after the sidebar shut", [Immich.album, harnessRoot.find(content, "photosTab").albumOpen]);
            GlobalStates.sidebarLeftOpen = true;
            Immich.showFull("recent", "p2", null);
            Immich.play("p2");
            Immich.showFull("recent", "p1", null); // Stepped on before mpv's window is up
            harnessRoot.log("playing asked", GlobalStates.sidebarLeftOpen);
        },
        () => {
            harnessRoot.log("playing", [Immich.full, GlobalStates.sidebarLeftOpen]);
            GlobalStates.sidebarLeftOpen = true;
            harnessRoot.find(content, "allAlbums").tapped();
            harnessRoot.log("all albums opened", GlobalStates.sidebarLeftOpen);
            Immich.load.fail("rejected", "HTTP 401");
        },
        () => {
            const callout = harnessRoot.find(content, "photosState");
            harnessRoot.log("rejected", [callout.visible, callout.text]);
            pill.clicked();
            harnessRoot.log("pill", [pill.visible, GlobalStates.sidebarLeftOpen, LeftSidebar.tab]);
            pill.clicked();
            harnessRoot.log("pill again", GlobalStates.sidebarLeftOpen);
            console.log("TEST load ok: true");
            Qt.quit();
        }
    ]
    property real fetchedAt: 0
    StepTimer {
        id: step
        interval: 1500 // Past library.py's stand-in answering
        onFired: harnessRoot.steps[harnessRoot.at++]()
    }
}
'''


def run_with_stand_ins(test):
    """Runs the test's harness with python3 and xdg-open as the stand-ins, keeping what it logged and what they were called with."""
    bin_dir = test.home / 'bin'
    bin_dir.mkdir()
    log = test.home / 'calls.log'
    log.touch()
    answers = test.home / 'answers'
    answers.mkdir()
    for name, answer in {'photos': ANSWER, **{'-'.join(asked): page for asked, page in ALBUM_PAGES.items()}}.items():
        (answers / name).write_text(json.dumps(answer) + '\n')
    (bin_dir / 'python3').write_text(STAND_IN.replace('LOG', str(log)).replace('ANSWERS', str(answers)))
    (bin_dir / 'xdg-open').write_text(XDG_OPEN.replace('LOG', str(log)))
    for name in ('python3', 'xdg-open'):
        (bin_dir / name).chmod(0o755)
    with mock.patch.dict(os.environ, {'PATH': f'{bin_dir}:{os.environ["PATH"]}'}):
        test.values = {key: json.loads(value) for key, value in test.run_harness().items() if key != 'load ok'}
    test.calls = log.read_text().splitlines()
    test.script = test.config / 'scripts/homeserver/library.py'


class SidebarPhotosTest(ShellHarnessTest):
    CONFIG = {'library': {'photos': True, 'music': False, 'immichUrl': BASE}}  # Music off: no other python3
    SHELL = HARNESS
    KEPT_SERVICES = ShellHarnessTest.KEPT_SERVICES + ('LeftSidebar.qml', 'Library.qml', 'Immich.qml', 'Jellyfin.qml', 'Downloads.qml',
                                                      'DjMusic.qml', 'Vikunja.qml', 'Music.qml', 'MprisController.qml')

    def run_once(self):
        self.stub_bar_popups(up=False)  # The pill's card, shut: offscreen there is no window for the real one
        run_with_stand_ins(self)

    def test_photos_is_a_tab_of_its_own(self):
        self.assertEqual(self.values['tabs'], ['read', 'photos'], 'Watch, Music and Home are off here')

    def test_immich_is_asked_once_as_the_tab_shows_not_as_its_page_is_built(self):
        self.assertEqual(self.values['built while shut'], [True, True, 'idle'], 'made in the background, nothing asked')
        self.assertEqual(self.values['chosen while shut'], [3, 'idle'], 'chosen while shut, still nothing asked')
        self.assertEqual([call for call in self.calls if call.startswith(f'python3 {self.script} photos')],
                         [f'python3 {self.script} photos {BASE}'], 'once, for the tab shown twice')
        self.assertTrue(self.values['fresh again'])

    def test_the_tab_shows_the_memories_recent_photos_and_albums(self):
        tab, state, text = self.values['shown']
        self.assertEqual((tab, state), ('photos', 'ready'))
        for heading in ('On this day', 'Recent', 'Albums', 'See all 20 in Immich'):
            self.assertIn(heading, text)
        self.assertEqual(self.values['memories'], ['3 years ago', '9 years ago'])
        self.assertEqual(self.values['recent'], ['p1', 'p2'])
        albums = [album['title'] for album in ANSWER['albums']]
        shown = self.values['albums']
        self.assertTrue(shown, 'some albums show')
        self.assertEqual(shown, albums[:len(shown)], 'the first ones, in the order Immich gave')
        self.assertLess(len(shown), len(albums), 'the rest behind See all')

    def test_see_all_opens_immichs_albums(self):
        self.assertFalse(self.values['all albums opened'])
        self.assertIn(f'xdg-open {BASE}/albums', self.calls)

    def test_a_photo_opens_full_screen_and_the_sidebar_stays(self):
        self.assertEqual(self.values['photo opened'], ['recent', 'p2', True])
        self.assertEqual(self.values['full closed'], [True, 'photos'])
        self.assertEqual([call for call in self.calls if call.startswith('xdg-open') and '/photos/' in call], [], 'never in Immich')

    def test_a_press_outside_closes_the_photo_and_leaves_the_sidebar(self):
        self.assertEqual(self.values['pressed outside'], [None, True])

    def test_a_photos_menu_opens_it_first_and_ends_in_immich(self):
        self.assertEqual(self.values['menu'], ['Open', 'Favourite', 'Copy', 'Save to Pictures', '---', 'Open in Immich'])
        self.assertEqual(self.values["menu's Open"], ['recent', 'p1', True])

    def test_a_video_playing_takes_the_full_screen_and_the_sidebar_out_of_its_way(self):
        self.assertTrue(self.values['playing asked'], 'not before its window is up')
        self.assertEqual(self.values['playing'], [None, False], 'whatever photo it had moved on to')

    def test_an_albums_few_tiles_show_the_photos_in_view_and_keep_the_place_as_the_width_changes(self):
        built, top = self.values['tiles']
        self.assertLess(built, 160, 'only those near the view')
        self.assertEqual(top, list(range(len(top))))
        scrolled = self.values['scrolled']
        self.assertGreater(scrolled[0], 40)
        self.assertEqual(scrolled, list(range(scrolled[0], scrolled[0] + len(scrolled))), 'each in its place, none missing')
        columns, widened = self.values['widened']
        self.assertEqual(widened, list(range(widened[0], widened[0] + len(widened))))
        self.assertLessEqual(abs(widened[0] - scrolled[0]), columns, 'the same photos at the top, but for the row they fall in')
        self.assertEqual(self.values['narrowed'], scrolled, 'and back where it was')

    def test_a_memory_opens_on_its_first_photo_or_in_immich_when_they_werent_listed(self):
        self.assertEqual(self.values['memory opened'], ['m3', 'm3-1', True])
        self.assertEqual(self.values['unlisted memory opened'], [None, False])
        self.assertEqual([call for call in self.calls if '/memories/' in call], [f'xdg-open {BASE}/memories/m9'])

    def test_an_album_opens_as_a_page_whose_photos_open_full_screen(self):
        self.assertEqual(self.values['album asked'], [True, 'Loading…'])
        self.assertEqual(self.values['album'], ['Album 1', 'a1', [120, 'in-0', 'in-119']])
        self.assertEqual(self.values['album photo opened'], ['a1', 'in-1', True, 120, 200], 'counted out of all it has')
        self.assertEqual(self.values['full closed in album'], [True, 'a1'], 'back to its page')
        self.assertEqual(self.values['back'], [False, True], 'and from there to the tab')
        self.assertNotIn(f'xdg-open {BASE}/albums/a1', self.calls)

    def test_an_albums_pages_are_asked_for_one_at_a_time_and_a_failed_one_keeps_the_rest(self):
        self.assertEqual(self.values['second page'], [160, 'in-0', 'in-159'])
        asked = [call.removeprefix(f'python3 {self.script} album {BASE} ') for call in self.calls if f'{self.script} album ' in call]
        self.assertEqual([call for call in asked if call.startswith('a1 ')], ['a1 asc ', 'a1 asc c1', 'a1 asc c2'],
                         "in the album's own order, each once, the failed one too")
        self.assertEqual(self.values['page failed'][:3], [160, 'unreachable', True])
        self.assertIn("Can't reach Immich", self.values['page failed'][3])

    def test_an_album_says_when_it_is_empty_refused_or_out_of_reach(self):
        self.assertEqual(self.values['empty album'], [True, 'No photos in this album'])
        self.assertTrue(self.values['refused album'][0])
        self.assertIn('album.read', self.values['refused album'][1])
        self.assertTrue(self.values['unanswered album'][0])
        self.assertIn("Can't reach Immich", self.values['unanswered album'][1])

    def test_an_albums_photos_are_let_go_as_the_sidebar_shuts(self):
        self.assertEqual(self.values['album after the sidebar shut'], [None, False])

    def test_a_refused_key_says_what_to_run(self):
        visible, text = self.values['rejected']
        self.assertTrue(visible)
        self.assertIn('bin/dots config set photos.token - --replace', text)

    def test_the_pill_opens_photos_and_closes_it(self):
        self.assertEqual(self.values['pill'], [True, True, 'photos'])
        self.assertFalse(self.values['pill again'])


CARD_HARNESS = '''//@ pragma UseQApplication
//@ pragma Env QT_QUICK_CONTROLS_STYLE=Basic

import qs
import qs.modules.common
import qs.services
import qs.modules.ii.bar.homeserver
import QtQuick
import Quickshell

ShellRoot {
    id: harnessRoot

    Item {
        width: 600
        height: 900
        PhotosBar { id: pill }
    }
    readonly property var card: pill.children.find(child => child.hoverTarget === pill) ?? null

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
    // What a frame does for the shelves' ListViews, which draw a model's new rows then: the harness has no window
    function settle(item) {
        if (typeof item.forceLayout === "function")
            item.forceLayout();
        for (const child of item.children)
            harnessRoot.settle(child);
    }
    function cover(item, id) { // A shelf's cell for the item with this id
        if (item.item?.id === id && item.coverSourceSize !== undefined)
            return item;
        for (const child of item.children) {
            const found = harnessRoot.cover(child, id);
            if (found)
                return found;
        }
        return null;
    }
    function log(name, value) {
        console.log("TEST " + name + ": " + JSON.stringify(value));
    }

    property real fetchedAt: 0
    property int at: 0
    property var steps: [
        () => { // Past the time library.py's stand-in takes to answer, had anything asked it
            harnessRoot.log("built and shut", [harnessRoot.card.name, harnessRoot.card.active, Immich.load.status]);
            harnessRoot.card.active = true; // Opened, nothing fetched yet
        },
        () => {
            const card = harnessRoot.card.contentItem;
            harnessRoot.settle(card);
            harnessRoot.log("opened", [Immich.load.status, harnessRoot.visibleText(card)]);
            harnessRoot.log("shelves", [harnessRoot.find(card, "memoriesShelf").items.map(item => item.title),
                                        harnessRoot.find(card, "recentShelf").items.map(item => item.id)]);
            harnessRoot.log("menu", harnessRoot.card.entries(Immich.recent[0], Immich.recent[0], () => {}).map(entry => entry.separator ? "---" : entry.text));
            harnessRoot.log("unlisted memory's menu", harnessRoot.card.entries(Immich.memories[1], null, null).map(entry => entry.separator ? "---" : entry.text));
            harnessRoot.fetchedAt = Immich.fetchedAt;
            harnessRoot.card.active = false;
            harnessRoot.card.active = true; // Opened again while the answer is fresh
        },
        () => {
            const card = harnessRoot.card.contentItem;
            harnessRoot.log("fresh again", Immich.fetchedAt === harnessRoot.fetchedAt); // Long enough for a fetch to have answered
            harnessRoot.cover(harnessRoot.find(card, "recentShelf"), "p2").activated();
            const pages = harnessRoot.card.pages;
            harnessRoot.log("viewer", [pages.open, pages.source?.pageTitle ?? "", pages.source?.pageNote ?? ""]);
            harnessRoot.card.backRequested();
            harnessRoot.find(card, "tabLink").clicked();
            harnessRoot.log("see all", [GlobalStates.sidebarLeftOpen, LeftSidebar.tab]);
            GlobalStates.sidebarLeftOpen = false;
            Immich.fetchedAt = Date.now() - Immich.staleAfter - 1000; // The answer now over a minute old
            harnessRoot.card.active = false;
            harnessRoot.card.active = true;
        },
        () => {
            Immich.load.fail("rejected", "HTTP 401");
            const problem = harnessRoot.find(harnessRoot.card.contentItem, "immichProblem");
            harnessRoot.log("rejected", [problem.visible, problem.label, harnessRoot.find(harnessRoot.card.contentItem, "recentShelf").visible]);
            console.log("TEST load ok: true");
            Qt.quit();
        }
    ]
    StepTimer {
        interval: 1500 // Past library.py's stand-in answering
        running: Config.ready && ForkConfig.ready
        onFired: harnessRoot.steps[harnessRoot.at++]()
    }
}
'''


class PhotosCardTest(ShellHarnessTest):
    CONFIG = SidebarPhotosTest.CONFIG
    SHELL = CARD_HARNESS
    KEPT_SERVICES = SidebarPhotosTest.KEPT_SERVICES

    def run_once(self):
        self.stub_bar_popups(up=False)  # Shut until the harness opens it
        run_with_stand_ins(self)

    def photos_calls(self):
        return [call for call in self.calls if call.startswith(f'python3 {self.script} photos')]

    def test_the_pill_holds_the_photos_card_built_shut_and_asking_nothing(self):
        self.assertEqual(self.values['built and shut'], ['photos', False, 'idle'])

    def test_opening_asks_immich_only_while_its_answer_is_stale(self):
        # The first opening (nothing fetched yet) and the one after the answer aged; none while it was fresh
        self.assertEqual(self.photos_calls(), [f'python3 {self.script} photos {BASE}'] * 2)
        self.assertTrue(self.values['fresh again'])

    def test_the_card_shows_on_this_day_and_the_latest_photos_in_immichs_order(self):
        state, text = self.values['opened']
        self.assertEqual(state, 'ready')
        for heading in ('Photos', 'On this day', 'Recent'):
            self.assertIn(heading, text)
        self.assertNotIn('Albums', text, 'the albums stay in the tab')
        memories, recent = self.values['shelves']
        self.assertEqual(memories, [memory['title'] for memory in ANSWER['memories']])
        self.assertEqual(recent, [photo['id'] for photo in ANSWER['recent']])
        self.assertIn('18/12/2026', text, "a photo's cover names its day")

    def test_a_cover_opens_in_the_cards_viewer_and_see_all_opens_the_tab(self):
        self.assertEqual(self.values['viewer'], [True, 'Recent', '2 of 2'])
        self.assertNotIn(f'xdg-open {BASE}/photos/p2', self.calls, 'the card, not Immich')
        self.assertEqual(self.values['see all'], [True, 'photos'])

    def test_a_photos_menu_opens_it_first_acts_in_place_and_ends_in_immich(self):
        self.assertEqual(self.values['menu'], ['Open', 'Favourite', 'Copy', 'Save to Pictures', '---', 'Open in sidebar', 'Open in Immich'])
        self.assertEqual(self.values["unlisted memory's menu"], ['Open in sidebar', 'Open in Immich'])

    def test_a_refused_key_shows_under_the_photos_it_gave_before(self):
        self.assertEqual(self.values['rejected'], [True, 'Immich refused its key', True])


if __name__ == '__main__':
    unittest.main()
