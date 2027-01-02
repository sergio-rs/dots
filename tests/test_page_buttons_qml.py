#!/usr/bin/env python3
"""The mouse's back and forward buttons over the sidebars and two cards (PageButtons, PageTrail, PageStep), pressed in
isolated, offscreen Quickshell on the demo's invented data: back goes back one page at a time and never past the
first, forward opens again what back left until another page, tab or closing comes between, what is under the pointer
is never clicked, and nothing half written is lost. Settings', the cards' windows', the vault's and the reader's are in
their own tests (settings_subpages, card_detail_back, bitwarden, reader).
Run with: python3 tests/run.py page_buttons
"""
import json
import os
import unittest
from unittest import mock

from shell_harness import ShellHarnessTest
from test_worst_case_qml import install_fake_services

HEAD = '''//@ pragma UseQApplication
//@ pragma Env QT_QUICK_CONTROLS_STYLE=Basic
import qs
import qs.modules.common
import qs.modules.common.functions
import qs.modules.common.widgets
import qs.services
import qs.modules.ii.sidebarLeft
import qs.modules.ii.sidebarRight
import QtQuick
import QtTest
import Quickshell

ShellRoot {
    id: harness
    TestCase { id: pointer; when: false }

    function find(item, name) {
        if (!item.visible)
            return null;
        if (item.objectName === name)
            return item;
        for (const child of item.children) {
            const found = harness.find(child, name);
            if (found)
                return found;
        }
        return null;
    }
    // Over an item, or the middle of the panel, whatever is there
    function press(button, item) {
        const over = item ?? content;
        pointer.mouseClick(over, over.width / 2, over.height / 2, button);
    }
    function back(item) { harness.press(Qt.BackButton, item); }
    function forward(item) { harness.press(Qt.ForwardButton, item); }
    function say(key, value) {
        console.log("TEST " + key + ": " + JSON.stringify(value));
    }
    // Each step reads what the last one did once its page has slid in
    property int at: 0
    property int waited: 0
    StepTimer {
        interval: 400
        running: Config.ready && ForkConfig.ready && Persistent.ready
        onFired: {
            if (harness.at === 0 && harness.unmade().length > 0) {
                if (++harness.waited > 50) { // 20 s
                    harness.say("never made", harness.unmade());
                    Qt.exit(1);
                }
                return;
            }
            try {
                harness.steps[harness.at++]();
            } catch (e) {
                console.log(`step ${harness.at}: ${e}\\n${e.stack}`);
                return Qt.exit(1);
            }
            if (harness.at === harness.steps.length) {
                harness.say("load ok", true);
                Qt.quit();
            }
        }
    }
    Component.onCompleted: Fixture.start()
'''

LEFT = HEAD + '''
    FloatingWindow {
        implicitWidth: 460
        implicitHeight: 1000
        HomeSidebarContent {
            id: content
            scopeRoot: harness
        }
    }
    function unmade() {
        return ["read", "watch", "photos", "documents", "github"].filter(key => !harness.all(content, "page-" + key)?.item);
    }
    function all(item, name) {
        if (item.objectName === name)
            return item;
        for (const child of item.children) {
            const found = harness.all(child, name);
            if (found)
                return found;
        }
        return null;
    }
    function tab() {
        return harness.all(content, "page-" + LeftSidebar.tab);
    }
    // The page a tab shows: its heading beside the way back, or "" on the tab's first page
    function shown() {
        const button = harness.find(harness.tab(), "backButton");
        if (button)
            return harness.find(button.parent, "pageHeading").label;
        return harness.find(harness.tab(), "collectionsPage")?.title ?? "";
    }
    // There, back and forward on one tab's page, each read once it has slid in
    function trip(tab, open) {
        return [
            () => LeftSidebar.open(tab),
            () => { harness.back(); harness.forward(); harness.say(tab + " first page", [harness.shown(), GlobalStates.sidebarLeftOpen]); open(); },
            () => { harness.log = [harness.shown()]; harness.back(); },
            () => { harness.log.push(harness.shown()); harness.forward(); },
            () => { harness.log.push(harness.shown()); harness.back(); },
            () => { harness.log.push(harness.shown()); harness.say(tab, harness.log); }
        ];
    }
    property var log: []
    STEPS
}
'''

TRIPS = LEFT.replace('STEPS', '''readonly property var steps: [
        ...harness.trip("read", () => harness.all(content, "readTab").openCollections()),
        ...harness.trip("watch", () => harness.all(content, "watchTab").openItem(Library.resume[0])),
        ...harness.trip("photos", () => harness.all(content, "photosTab").openAlbum(Immich.albums[0])),
        ...harness.trip("documents", () => harness.all(content, "documentsTab").openDocument(Documents.waiting[0])),
    ]''')

FORGOTTEN = LEFT.replace('STEPS', '''readonly property var steps: [
        // Over what a click would press
        () => LeftSidebar.open("read"),
        () => {
            const cover = harness.find(harness.tab(), "libraryCover");
            harness.back(cover);
            harness.forward(cover);
            const search = harness.find(harness.tab(), "readSearch");
            harness.back(search);
            harness.say("over a cover and a field", [harness.shown(), search.activeFocus, harness.find(harness.tab(), "itemMenu")?.shown ?? false]);
            harness.press(Qt.LeftButton, cover);
        },
        // The same cover does open its page when it is clicked. Back over the heading's own arrow is one page back, not two
        () => { harness.say("a click", harness.shown().length > 0); harness.back(harness.find(harness.tab(), "backButton")); },
        () => {
            harness.say("over the arrow", harness.shown());
            harness.forward();
            // It slides as the arrow's does, the list still leaving
            harness.say("sliding", [harness.all(content, "readTab").bookOpen, harness.find(harness.tab(), "readFlick") !== null]);
        },
        // The arrow's and Escape's way back is remembered too
        () => harness.find(harness.tab(), "backButton").clicked(),
        () => { harness.log = [harness.shown()]; harness.forward(); },
        () => { harness.log.push(harness.shown().length > 0); harness.say("after the arrow", harness.log); harness.back(); },
        // A menu open is what a press answers first; and a press says the pointer drives again, so its page slides
        () => harness.all(content, "readTab").openCollections(),
        () => {
            const menu = harness.all(harness.tab(), "itemMenu");
            menu.openAt(harness.find(harness.tab(), "collectionsPage"), "", [{ text: "One", action: () => {} }]);
            harness.log = [menu.shown];
            harness.back();
            harness.log.push(menu.shown, harness.shown());
            KeyNav.shown = true;
            harness.back();
            harness.say("over a menu", harness.log.concat(KeyNav.shown));
        },
        // Forgotten once another page opens, the tab changes or the sidebar closes
        () => harness.all(content, "readTab").openCollections(),
        () => harness.forward(),
        () => { harness.say("another page", harness.shown()); harness.back(); },
        () => { LeftSidebar.open("watch"); LeftSidebar.open("read"); harness.forward(); },
        () => { harness.say("another tab", harness.shown()); harness.all(content, "readTab").openCollections(); },
        () => { harness.back(); GlobalStates.sidebarLeftOpen = false; },
        () => LeftSidebar.open("read"),
        () => harness.forward(),
        () => { harness.say("closed since", harness.shown()); LeftSidebar.open("github"); },
        // Two pages deep: a file, its pull request, the list
        () => GithubPull.open(Github.ownPrs[0]),
        () => { harness.say("the pull request", [GithubPull.depth, harness.shown()]); GithubPull.openFile(GithubPull.current.files[0].path); },
        () => { harness.log = [GithubPull.depth]; harness.back(); },
        () => { harness.log.push(GithubPull.depth); harness.back(); },
        () => { harness.log.push(GithubPull.depth); harness.back(); harness.log.push(GlobalStates.sidebarLeftOpen); harness.forward(); },
        () => { harness.log.push(GithubPull.depth); harness.forward(); },
        () => {
            harness.log.push(GithubPull.depth, GithubPull.reading.path === GithubPull.current.files[0].path);
            harness.forward();
            harness.say("github", harness.log.concat(GithubPull.depth));
            harness.back();
            harness.back();
        },
        // Left out of the lists since: there is nothing to go forward to
        () => { ForkConfig.options.bar.github.excludedRepos = [GithubPull.pull.repository?.nameWithOwner ?? GithubPull.pull.repo]; harness.forward(); },
        () => harness.say("gone", [GithubPull.depth, harness.shown()])
    ]''')

# Music alone: its library is read and drawn on this thread
MUSIC = LEFT.replace('["read", "watch", "photos", "documents", "github"]', '["music"]').replace('STEPS', '''
    function page(name) {
        return harness.all(harness.tab(), "page-" + name);
    }
    function music() {
        return [harness.page("albums").album?.name ?? "", harness.page("playlists").playlist?.name ?? "", harness.page("playlists").editing,
            harness.tab().item.upNextOpen];
    }
    readonly property var steps: [
        () => LeftSidebar.open("music"),
        () => { Music.section = "albums"; Music.search(""); },
        () => { harness.back(); harness.say("music first page", harness.music()); harness.page("albums").opened = Music.albums[0].id; },
        () => { harness.log = [harness.music()]; harness.back(); },
        () => { harness.log.push(harness.music()); harness.forward(); },
        () => { harness.log.push(harness.music()); harness.say("album", harness.log); harness.back(); },
        // Another section comes in the albums' place
        () => { Music.section = "playlists"; harness.forward(); harness.say("another section", harness.music()); },
        // Two deep: a playlist, then editing it
        () => Music.openPlaylist(Music.playlists[0].id),
        () => harness.page("playlists").startEditing(),
        () => { harness.log = [harness.music()]; harness.back(); },
        () => { harness.log.push(harness.music()); harness.back(); },
        () => { harness.log.push(harness.music()); harness.forward(); },
        () => { harness.log.push(harness.music()); harness.forward(); },
        () => { harness.log.push(harness.music()); harness.say("playlist", harness.log); harness.back(); harness.back(); },
        () => harness.tab().item.upNextOpen = true,
        () => { harness.log = [harness.music()]; harness.back(); },
        () => { harness.log.push(harness.music()); harness.forward(); },
        () => { harness.log.push(harness.music()); harness.say("up next", harness.log); }
    ]''')

RIGHT = HEAD + '''
    FloatingWindow {
        implicitWidth: 460
        implicitHeight: 1000
        SidebarRightContent {
            id: content
            anchors.fill: parent
        }
    }
    function unmade() { return []; }
    function having(item, name) { // The first shown with such a property
        if (!item.visible)
            return null;
        if (item[name] !== undefined)
            return item;
        for (const child of item.children) {
            const found = harness.having(child, name);
            if (found)
                return found;
        }
        return null;
    }
    function type(field, text) {
        field.forceActiveFocus();
        for (const letter of text)
            pointer.keyClick(letter);
    }
    function board() {
        const board = harness.having(content, "showAddDialog");
        return [board.detailOpen, board.showAddDialog];
    }
    function title() {
        return harness.find(content, "title")?.text ?? null;
    }
    property var log: []
    readonly property var steps: [
        () => { GlobalStates.sidebarRightOpen = true; Persistent.states.sidebar.bottomGroup.tab = 0; },
        () => {
            const tile = harness.having(content, "buttonIndex");
            harness.log = [IdleInhibit.enabled];
            harness.back(tile);
            harness.forward(tile);
            harness.log.push(IdleInhibit.enabled);
            harness.press(Qt.LeftButton, tile);
            harness.log.push(IdleInhibit.enabled);
            harness.say("over a tile", harness.log);
            harness.say("first page", [content.detail, GlobalStates.sidebarRightOpen]);
            content.openDetail("wifi");
        },
        () => { harness.log = [content.detail]; harness.back(); },
        () => { harness.log.push(content.detail); harness.forward(); },
        () => { harness.log.push(content.detail); harness.back(); harness.say("a tile's page", harness.log.concat(content.detail)); },
        // A calendar event half written
        () => GoogleCalendar.calendars = [{ address: "/me/personal/", name: "Personal", writable: true }],
        () => harness.press(Qt.LeftButton, harness.find(content, "newEvent")),
        () => { harness.type(harness.find(content, "title"), "Half written"); harness.back(harness.find(content, "title")); },
        () => { harness.log = [harness.title()]; harness.forward(); },
        () => { harness.log.push(harness.title()); harness.say("event", harness.log); harness.press(Qt.LeftButton, harness.find(content, "cancelEvent")); },
        () => harness.forward(),
        () => { harness.say("event cancelled", harness.title()); Persistent.states.sidebar.bottomGroup.tab = 1; },
        // A task's page
        () => harness.having(content, "showAddDialog").openDetail(Vikunja.list[0].id),
        () => { harness.log = [harness.board()]; harness.back(); },
        () => { harness.log.push(harness.board()); harness.forward(); },
        () => { harness.log.push(harness.board()); harness.back(); harness.say("a task", harness.log.concat([harness.board()])); },
        // A new one: left while it's empty, kept while something is typed
        () => harness.having(content, "showAddDialog").openAddDialog(),
        () => { harness.log = [harness.board()]; harness.back(); },
        () => { harness.log.push(harness.board()); harness.forward(); },
        () => { harness.log.push(harness.board()); harness.type(harness.having(content, "placeholderText"), "Buy"); },
        () => { harness.back(); harness.forward(); },
        () => {
            harness.say("a new task", harness.log.concat([harness.board(), harness.having(content, "placeholderText").text]));
            pointer.keyClick(Qt.Key_Escape); // It throws away what was typed, so there is nothing to open again
            harness.log = [harness.board()[1]];
            harness.forward();
        },
        () => { harness.log.push(harness.board()[1]); harness.say("thrown away", harness.log); harness.having(content, "showAddDialog").openAddDialog(); },
        () => { // From the board too, before the field has the keys
            harness.having(content, "showAddDialog").forceActiveFocus();
            pointer.keyClick(Qt.Key_Escape);
            harness.log = [harness.board()[1]];
            harness.forward();
        },
        () => {
            harness.say("escaped while empty", harness.log.concat(harness.board()[1]));
            pointer.keyClick(Qt.Key_Escape);
            harness.having(content, "showAddDialog").startEdit(Vikunja.list[0]);
        },
        () => { pointer.keyClick(Qt.Key_Escape); harness.log = [harness.board()[1]]; harness.forward(); },
        () => {
            harness.log.push(harness.board()[1], harness.having(content, "placeholderText")?.text === Vikunja.editableText(Vikunja.list[0]));
            if (harness.board()[1])
                harness.type(harness.having(content, "placeholderText"), "x");
            pointer.keyClick(Qt.Key_Escape);
            harness.forward();
        },
        () => harness.say("an edit escaped", harness.log.concat(harness.board()[1]))
    ]
}
'''

# What two of the bar's cards open in place, their windows stood in for; the windows are card_detail_back's
CARDS = HEAD.replace('import qs.modules.ii.sidebarLeft\n', 'import qs.modules.ii.bar\nimport qs.modules.ii.bar.homeserver\n') + '''
    FloatingWindow {
        implicitWidth: 1000
        implicitHeight: 1000
        Item {
            id: content
            anchors.fill: parent
            readonly property PageTrail pageTrail: GlobalStates.cardPages
            PageButtons { trail: GlobalStates.cardPages }
            Item { id: pill }
            ClockWidgetPopup { id: clock; hoverTarget: pill }
            HomeserverPopup { id: homeserver; x: 500; hoverTarget: pill }
        }
    }
    function unmade() { return []; }
    function row(item) { // The one open
        if (item.rowKey !== undefined && item.open)
            return item;
        for (const child of item.children) {
            const found = harness.row(child);
            if (found)
                return found;
        }
        return null;
    }
    function title() {
        return harness.find(clock, "title")?.text ?? null;
    }
    property var log: []
    readonly property var steps: [
        () => GoogleCalendar.calendars = [{ address: "/me/personal/", name: "Personal", writable: true }],
        () => harness.press(Qt.LeftButton, harness.find(clock, "newEvent")),
        () => {
            harness.find(clock, "title").forceActiveFocus();
            for (const letter of "Half written")
                pointer.keyClick(letter);
            harness.back(harness.find(clock, "title"));
        },
        () => { harness.log = [harness.title()]; harness.forward(); },
        () => { harness.log.push(harness.title()); harness.say("event", harness.log); harness.back(); },
        () => homeserver.fold.openKey = homeserver.fold.openable[0],
        () => { harness.log = [homeserver.fold.openKey]; harness.back(); harness.log.push(homeserver.fold.openKey); harness.forward(); },
        () => {
            harness.say("a row", harness.log.concat(homeserver.fold.openKey));
            homeserver.backRequested(); // What Escape and the arrow ask for, by the window stood in for
            harness.log = [homeserver.fold.openKey];
            harness.forward();
            harness.say("a row escaped", harness.log.concat(homeserver.fold.openKey));
            harness.row(homeserver)?.tapped();
            harness.log = [homeserver.fold.openKey];
            harness.forward();
            harness.say("a row folded", harness.log.concat(homeserver.fold.openKey));
        }
    ]
}
'''


class DemoHarness(ShellHarnessTest):
    TIMEOUT = 60

    def install_services(self):  # The whole shell's, as the fixture fills every service
        super().install_services()
        install_fake_services(self.config)

    def run_once(self):
        tools = self.home / 'bin'
        tools.mkdir()
        for name in ('gh', 'xdg-open', 'nmcli', 'bluetoothctl'):
            (tools / name).write_text('#!/bin/sh\nexit 1\n')
            (tools / name).chmod(0o755)
        with mock.patch.dict(os.environ, {'PATH': f'{tools}:{os.environ["PATH"]}', 'QS_FIXTURE': 'demo'}):
            self.values = {key: json.loads(value) for key, value in self.run_harness().items()}


class LeftSidebarButtonsTest(DemoHarness):
    SHELL = TRIPS
    CONFIG = {'bar': {'github': {'enable': True}, 'jellyfin': {'enable': True}}, 'updates': {'enableCheck': False},
              'library': {'photos': True, 'immichUrl': 'https://photos.invalid', 'documents': True, 'paperlessUrl': 'https://docs.invalid', 'music': False}}  # The demo's Music tab keeps a harness busy for seconds at a time

    def test_back_and_forward_on_each_tabs_page(self):
        for tab in ('read', 'watch', 'photos', 'documents'):
            with self.subTest(tab):
                self.assertEqual(self.values[f'{tab} first page'], ['', True], 'nothing to go back to: the sidebar stays')
                opened, back, forward, again = self.values[tab]
                self.assertTrue(opened)
                self.assertEqual((back, forward, again), ('', opened, ''))


class LeftSidebarForgottenTest(DemoHarness):
    SHELL = FORGOTTEN
    CONFIG = LeftSidebarButtonsTest.CONFIG

    def test_nothing_under_the_pointer_is_clicked(self):
        self.assertEqual(self.values['over a cover and a field'], ['', False, False])
        self.assertTrue(self.values['a click'], 'the same cover opens its page when it is clicked')
        self.assertEqual(self.values['over the arrow'], '')

    def test_a_menu_goes_first_and_the_press_drops_the_keyboards_focus_ring(self):
        self.assertEqual(self.values['over a menu'], [True, False, 'Collections', False])

    def test_forward_slides_as_the_arrow_does(self):
        self.assertEqual(self.values['sliding'], [True, True], 'the page is on its way in, the list still leaving')

    def test_forward_opens_what_the_arrow_left(self):
        self.assertEqual(self.values['after the arrow'], ['', True])

    def test_going_anywhere_else_or_closing_the_sidebar_forgets_it(self):
        self.assertEqual(self.values['another page'], 'Collections')
        self.assertEqual(self.values['another tab'], '')
        self.assertEqual(self.values['closed since'], '')

    def test_github_goes_one_level_at_a_time_both_ways(self):
        self.assertEqual(self.values['the pull request'][0], 1)
        file, pull, lists, stays, pull_again, file_again, same_file, no_further = self.values['github']
        self.assertEqual((file, pull, lists, stays), (2, 1, 0, True))
        self.assertEqual((pull_again, file_again, same_file, no_further), (1, 2, True, 2))

    def test_forward_does_nothing_where_what_was_left_is_gone(self):
        self.assertEqual(self.values['gone'], [0, ''])


class MusicButtonsTest(DemoHarness):
    SHELL = MUSIC
    CONFIG = {'updates': {'enableCheck': False}, 'library': {'read': False}}

    def test_an_album_a_playlist_and_up_next(self):
        self.assertEqual(self.values['music first page'], ['', '', False, False])
        opened, back, forward = self.values['album']
        self.assertTrue(opened[0])
        self.assertEqual((back[0], forward), ('', opened))
        self.assertEqual([page[3] for page in self.values['up next']], [True, False, True])

    def test_editing_a_playlist_is_a_level_of_its_own(self):
        editing, playlist, lists, *again = self.values['playlist']
        self.assertEqual((editing[1:3], playlist[1:3], lists[1:3]), ([playlist[1], True], [playlist[1], False], ['', False]))
        self.assertTrue(playlist[1])
        self.assertEqual(again, [playlist, editing])

    def test_another_section_forgets_the_album(self):
        self.assertEqual(self.values['another section'][0], '')


class RightSidebarButtonsTest(DemoHarness):
    SHELL = RIGHT
    CONFIG = {'bar': {'googleCalendar': {'enable': True, 'caldavUrl': 'https://calendar.invalid/me/'}}, 'updates': {'enableCheck': False}, 'todo': {'vikunja': {'enable': True}},
              'sidebar': {'quickToggles': {'android': {'columns': 4, 'toggles': [{'type': 'idleInhibitor', 'size': 2}]}}}}

    def test_nothing_under_the_pointer_is_clicked_and_the_sidebar_stays(self):
        self.assertEqual(self.values['over a tile'], [False, False, True], 'only the left click, last, turns the tile on')
        self.assertEqual(self.values['first page'], ['', True])

    def test_a_tiles_page_and_a_task(self):
        self.assertEqual(self.values["a tile's page"], ['wifi', '', 'wifi', ''])
        self.assertEqual([detail for detail, _ in self.values['a task']], [True, False, True, False])

    def test_a_half_written_event_comes_back_as_it_was_until_it_is_cancelled(self):
        self.assertEqual(self.values['event'], [None, 'Half written'])
        self.assertIsNone(self.values['event cancelled'])

    def test_a_new_task_closes_only_while_nothing_is_typed(self):
        opened, back, forward, typed, text = self.values['a new task']
        self.assertEqual([opened[1], back[1], forward[1]], [True, False, True])
        self.assertEqual((typed[1], text), (True, 'Buy'))

    def test_escape_leaves_a_tasks_form_for_forward_unless_it_threw_something_away(self):
        self.assertEqual(self.values['escaped while empty'], [False, True])
        self.assertEqual(self.values['thrown away'], [False, False])
        self.assertEqual(self.values['an edit escaped'], [False, True, True, False])


class CardButtonsTest(DemoHarness):
    SHELL = CARDS
    CONFIG = dict(RightSidebarButtonsTest.CONFIG, bar=dict(RightSidebarButtonsTest.CONFIG['bar'], homeserver={'enable': True}))

    def run_once(self):
        self.stub_bar_popups()
        super().run_once()

    def test_a_half_written_event_and_a_row_opened_in_place(self):
        self.assertEqual(self.values['event'], [None, 'Half written'])
        opened, back, forward = self.values['a row']
        self.assertTrue(opened)
        self.assertEqual((back, forward), ('', opened))
        self.assertEqual(self.values['a row escaped'], ['', opened])
        self.assertEqual(self.values['a row folded'], ['', opened], 'a click on the row folds it too')


if __name__ == '__main__':
    unittest.main()
