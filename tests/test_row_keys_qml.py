#!/usr/bin/env python3
"""A list's rows (PopupRow) from the keyboard, in isolated, offscreen Quickshell (tests/shell_harness.py): Down and
Up move along the tappable rows of a surface, over a row that does nothing and from one section's rows into the
next's, and stop at the ends; Home and End go to the first and last; Right goes into a row's own button and Left
back; the Menu key asks for the row's menu; Tab from a row leaves the list for the next control rather than the
next row, and where rows are in sections (PopupSection) from one section to the next's first; and when the row with the focus is removed, the row that takes its place has it, or the last one. A media cover
(CoverItem) is a stop of the same list: the arrows move among covers by where each is drawn, Enter opens one, and
Tab leaves them.
Run with: python3 tests/run.py row_keys
"""
import json
import unittest

from shell_harness import ShellHarnessTest

HARNESS = '''//@ pragma UseQApplication
//@ pragma Env QT_QUICK_CONTROLS_STYLE=Basic
import qs
import qs.modules.common
import qs.modules.common.functions
import qs.modules.common.widgets
import qs.modules.ii.bar
import qs.modules.ii.library
import QtQuick
import QtQuick.Layouts
import QtTest
import Quickshell

ShellRoot {
    id: harness
    property string menuOf: ""
    property string opened: ""
    function cover(name) { return KeyNav.under(column, KeyNav.isCover).find(cover => cover.objectName === name); }
    FloatingWindow {
        id: pane
        implicitWidth: 800
        implicitHeight: 700
        StyledListView { // A sidebar's list, scrolled with the wheel
            id: wheeled
            visible: false
            x: 400
            width: 360
            height: 400
            model: 300
            delegate: PopupRow { required property int index; objectName: "w" + index; label: "Row " + index; tappable: true; width: ListView.view.width }
        }
        ColumnLayout {
            id: column
            width: 360
            PopupButton { objectName: "before"; label: "Before" }
            PopupRow { objectName: "a"; label: "A"; tappable: true; onMenuRequested: harness.menuOf = "a" }
            PopupRow {
                label: "A question"
                trailing: Row {
                    PopupButton { objectName: "yes"; label: "Yes" }
                    PopupButton { objectName: "no"; label: "No" }
                }
            }
            PopupRow { objectName: "note"; label: "A note" }
            PopupRow {
                objectName: "b"
                label: "B"
                tappable: true
                trailing: PopupButton { objectName: "b-button"; variant: "icon"; symbol: "close" }
            }
            Repeater {
                model: ListModel {
                    id: songs
                    ListElement { name: "c" }
                    ListElement { name: "d" }
                    ListElement { name: "e" }
                }
                delegate: PopupRow { required property string name; objectName: name; label: name; tappable: true }
            }
            PopupButton { objectName: "after"; label: "After" }
            ListView {
                id: view
                Layout.fillWidth: true
                implicitHeight: 200
                model: ListModel { // Far more rows than the view builds
                    id: listed
                    Component.onCompleted: { for (let i = 0; i < 300; i++) append({name: "r" + i}); }
                }
                delegate: PopupRow { required property string name; objectName: name; label: name; tappable: true; width: ListView.view.width }
            }
            Grid { // Two lines of three covers
                columns: 3
                Repeater {
                    model: 6
                    delegate: CoverItem {
                        required property int index
                        objectName: "k" + index
                        width: 100
                        height: 180
                        item: ({name: "Cover " + index})
                        onActivated: harness.opened = objectName
                        onMenuRequested: harness.menuOf = objectName
                    }
                }
            }
        }
    }
    TestCase {
        id: keys
        name: "keys"
        when: false
    }
    function at() { return pane.contentItem.Window.activeFocusItem; }
    // The row or button the focus is on, by name
    function where() {
        for (let node = harness.at(); node; node = node.parent)
            if (node.objectName.length > 0)
                return node.objectName;
        return "";
    }
    function row(name) { return KeyNav.rows(column).find(row => row.objectName === name); }
    function press(key, modifiers) { keys.keyClick(key, modifiers ?? Qt.NoModifier); return harness.where(); }
    property var seen: ({})
    readonly property var steps: [
        () => { harness.row("a").plate.forceActiveFocus(); harness.seen.start = harness.where(); },
        () => harness.seen.down = [harness.press(Qt.Key_Down), harness.press(Qt.Key_Down), harness.press(Qt.Key_Down)],
        () => harness.seen.up = [harness.press(Qt.Key_Up), harness.press(Qt.Key_Up), harness.press(Qt.Key_Up), harness.press(Qt.Key_Up)],
        () => harness.seen.ends = [harness.press(Qt.Key_End), harness.press(Qt.Key_Down), harness.press(Qt.Key_Up), harness.press(Qt.Key_Home)],
        () => { harness.press(Qt.Key_Menu); harness.seen.menu = harness.menuOf; },
        () => { harness.press(Qt.Key_Down); harness.seen.sideways = [harness.press(Qt.Key_Right), harness.press(Qt.Key_Right), harness.press(Qt.Key_Left), harness.press(Qt.Key_Left)]; },
        () => harness.seen.tab = [harness.press(Qt.Key_Tab), harness.press(Qt.Key_Tab), harness.press(Qt.Key_Tab)],
        () => { harness.press(Qt.Key_Tab); harness.seen.backtab = [harness.where(), harness.press(Qt.Key_Tab, Qt.ShiftModifier)]; },
        () => { KeyNav.focus(harness.row("b").plate); harness.seen.buttonTab = [harness.press(Qt.Key_Right), harness.press(Qt.Key_Tab)]; },
        () => { KeyNav.focus(harness.row("d").plate); songs.remove(1); },
        () => { harness.seen.removed = harness.where(); view.positionViewAtBeginning(); songs.remove(1); },
        () => { harness.seen.removedNext = harness.where(); harness.press(Qt.Key_End); listed.remove(299); },
        () => { harness.seen.removedLast = harness.where(); KeyNav.focus(harness.row("b").plate); harness.press(Qt.Key_Right); harness.row("b").visible = false; },
        () => { harness.seen.removedFromButton = harness.where(); KeyNav.focus(harness.cover("k0")); },
        () => harness.seen.covers = [harness.press(Qt.Key_Right), harness.press(Qt.Key_Down), harness.press(Qt.Key_Left), harness.press(Qt.Key_Left), harness.press(Qt.Key_Up)],
        () => { harness.press(Qt.Key_Return); harness.press(Qt.Key_Menu); harness.seen.coverActs = [harness.opened, harness.menuOf]; },
        () => { harness.seen.coverTab = harness.press(Qt.Key_Tab); KeyNav.focus(KeyNav.under(column, item => item.objectName === "yes")[0]); },
        () => { // Scrolled till the row with the focus is cut in half at the edge, which a refresh then takes away
            view.positionViewAtBeginning();
            KeyNav.focus(harness.row("r1").plate);
            view.contentY = harness.row("r1").y + 20;
            harness.seen.refreshed = [view.contentY];
            listed.remove(listed.get(0).name === "r1" ? 0 : 1);
        },
        () => { harness.seen.refreshed.push(view.contentY, harness.where()); KeyNav.focus(KeyNav.under(column, item => item.objectName === "yes")[0]); },
        () => harness.seen.answers = [harness.where(), harness.press(Qt.Key_Right), harness.press(Qt.Key_Right), harness.press(Qt.Key_Left), harness.press(Qt.Key_Left), harness.press(Qt.Key_Up)],
        () => { wheeled.visible = true; column.visible = false; },
        () => { // In one go, far past the row with the focus
            KeyNav.focus(KeyNav.rows(wheeled)[3].plate);
            harness.seen.wheel = [harness.where()];
            keys.mouseWheel(wheeled, 100, 200, 0, -2700);
        },
        () => {},
        () => {},
        () => harness.seen.wheel.push(wheeled.contentY, harness.where())
    ]
    property int step: 0
    StepTimer {
        interval: 200
        running: Config.ready
        onFired: {
            if (harness.step === harness.steps.length) {
                console.log("TEST seen: " + JSON.stringify(harness.seen));
                console.log("TEST load ok: true");
                Qt.quit();
                return;
            }
            harness.steps[harness.step++]();
        }
    }
}
'''


class RowKeysTest(ShellHarnessTest):
    SHELL = HARNESS

    def run_once(self):
        self.seen = json.loads(self.run_harness()["seen"])

    def test_down_and_up_move_along_the_tappable_rows_and_stop_at_the_ends(self):
        self.assertEqual(self.seen['start'], 'a')
        self.assertEqual(self.seen['down'], ['b', 'c', 'd'], 'over the note, and from the plain rows into the repeated ones')
        self.assertEqual(self.seen['up'], ['c', 'b', 'a', 'a'], 'Up on the first row stays on it')

    def test_home_and_end_go_to_the_first_and_last_row(self):
        self.assertEqual(self.seen['ends'], ['r299', 'k0', 'r299', 'a'], 'End (a row the list view had yet to build), Down into the covers under it, back Up, Home')

    def test_the_menu_key_asks_for_the_rows_menu(self):
        self.assertEqual(self.seen['menu'], 'a')

    def test_right_goes_into_a_rows_button_and_left_comes_back(self):
        self.assertEqual(self.seen['sideways'], ['b-button', 'b-button', 'b', 'b'])

    def test_the_arrows_move_along_and_out_of_the_answers_of_a_row_that_is_no_stop(self):
        self.assertEqual(self.seen['answers'], ['yes', 'no', 'no', 'yes', 'yes', 'a'], 'Right, Right and Left at the ends, Up to the row above')

    def test_tab_leaves_the_list_rather_than_going_row_by_row(self):
        self.assertEqual(self.seen['tab'], ['after', 'r0', 'before'], 'from row b past rows c to e, into the next list, and out of it (round to the top)')
        self.assertEqual(self.seen['backtab'], ['a', 'before'], 'Shift+Tab from the first row')
        self.assertEqual(self.seen['buttonTab'], ['b-button', 'after'], "from a row's own button too")

    def test_a_removed_rows_focus_goes_to_the_row_in_its_place(self):
        self.assertEqual(self.seen['removed'], 'e', 'd went: e is where it was')
        self.assertEqual(self.seen['removedNext'], 'r0', 'e went, the last of its section: the next row down')
        self.assertEqual(self.seen['removedLast'], 'r298', 'the last of all went, in a list view: the one before it')
        self.assertEqual(self.seen['removedFromButton'], 'c', "b went with the focus on its own button: the row in its place")

    def test_a_row_that_a_refresh_takes_away_does_not_scroll_the_list(self):
        before, after, focused = self.seen['refreshed']
        self.assertEqual((after, focused), (before, 'r2'))

    def test_the_wheel_scrolls_on_past_the_row_with_the_focus(self):
        first, landed, focused = self.seen['wheel']
        self.assertGreater(landed, 1500, 'the row that took the focus over stopped the list at it')
        self.assertNotIn(focused, ('', first))

    def test_covers_take_the_arrows_by_where_they_are_and_act_from_the_keyboard(self):
        self.assertEqual(self.seen['covers'], ['k1', 'k4', 'k3', 'k3', 'k0'], 'right, down a line, left, left at the edge, up')
        self.assertEqual(self.seen['coverActs'], ['k0', 'k0'], 'Enter opens it, the Menu key asks for its menu')
        self.assertEqual(self.seen['coverTab'], 'before', 'Tab leaves the covers (round to the top), not to the next cover')


SECTIONS = '''//@ pragma UseQApplication
//@ pragma Env QT_QUICK_CONTROLS_STYLE=Basic
import qs
import qs.modules.common
import qs.modules.common.widgets
import qs.modules.common.functions
import qs.modules.ii.bar
import qs.modules.ii.library
import QtQuick
import QtQuick.Layouts
import QtTest
import Quickshell

ShellRoot {
    id: harness
    FloatingWindow {
        id: pane
        implicitWidth: 400
        implicitHeight: 700
        ColumnLayout {
            width: 360
            PopupButton { objectName: "before"; label: "Before" }
            PopupSection {
                label: "Shelf"
                Row {
                    Repeater {
                        model: 3
                        delegate: CoverItem { required property int index; objectName: "k" + index; width: 100; height: 180; item: ({name: "Cover"}) }
                    }
                }
            }
            PopupSection {
                label: "First"
                PopupRow { objectName: "a1"; label: "A1"; tappable: true }
                PopupRow { objectName: "a2"; label: "A2"; tappable: true }
            }
            PopupSection {
                label: "Second"
                PopupRow { objectName: "b1"; label: "B1"; tappable: true }
                PopupRow { objectName: "b2"; label: "B2"; tappable: true; trailing: PopupButton { objectName: "b2-button"; variant: "icon"; symbol: "close" } }
            }
            PopupButton { objectName: "after"; label: "After" }
        }
    }
    TestCase { id: keys; name: "keys"; when: false }
    function where() {
        for (let node = pane.contentItem.Window.activeFocusItem; node; node = node.parent)
            if (node.objectName.length > 0)
                return node.objectName;
        return "";
    }
    function named(item, name) {
        if (item.objectName === name) return item;
        for (const child of item.children) { const found = harness.named(child, name); if (found) return found; }
        return null;
    }
    function press(key, modifiers) { keys.keyClick(key, modifiers ?? Qt.NoModifier); return harness.where(); }
    // The opacity of each focus ring shown in the pane, read in the same tick as the key that moved the focus
    function rings(item, out) {
        out = out ?? [];
        if (item.byTab !== undefined && item.shown) out.push(item.opacity);
        for (const child of item.children) harness.rings(child, out);
        return out;
    }
    property var seen: ({})
    readonly property var steps: [
        () => harness.named(pane.contentItem, "before").forceActiveFocus(),
        () => harness.seen.first = harness.press(Qt.Key_Tab),
        () => { harness.seen.ringed = KeyNav.shown; harness.seen.tab = [harness.seen.first, harness.press(Qt.Key_Tab), harness.press(Qt.Key_Tab), harness.press(Qt.Key_Tab)]; },
        () => harness.seen.back = [harness.press(Qt.Key_Tab, Qt.ShiftModifier), harness.press(Qt.Key_Tab, Qt.ShiftModifier), harness.press(Qt.Key_Tab, Qt.ShiftModifier)],
        () => harness.seen.across = [harness.press(Qt.Key_Right), harness.press(Qt.Key_Down), harness.press(Qt.Key_Down), harness.press(Qt.Key_Down), harness.press(Qt.Key_Tab)],
        () => { harness.press(Qt.Key_Tab, Qt.ShiftModifier); harness.seen.ringAtOnce = harness.rings(pane.contentItem); }
    ]
    property int step: 0
    StepTimer {
        interval: 200
        running: Config.ready
        onFired: {
            if (harness.step === harness.steps.length) {
                console.log("TEST seen: " + JSON.stringify(harness.seen));
                console.log("TEST load ok: true");
                Qt.quit();
                return;
            }
            harness.steps[harness.step++]();
        }
    }
}
'''


class SectionKeysTest(ShellHarnessTest):
    """Each section (PopupSection) is a stop for Tab of its own, entered at its first row or cover, while the arrows
    still go from one section's rows into the next's."""
    SHELL = SECTIONS

    def run_once(self):
        self.seen = json.loads(self.run_harness()["seen"])

    def test_tab_goes_section_by_section_to_each_ones_first(self):
        self.assertEqual(self.seen['tab'], ['k0', 'a1', 'b1', 'after'], 'the shelf, each list, then the control under them')

    def test_the_first_tab_into_a_section_shows_the_ring(self):
        self.assertTrue(self.seen['ringed'], "Qt's own Tab from the button above, before any key the shell moved the focus with")

    # What a key moves is there at once (DESIGN.md, "Motion"): end-4's ring faded in over 150 ms, so it read 0 here.
    def test_the_ring_is_there_at_once_as_the_key_moves_the_focus(self):
        self.assertEqual(self.seen['ringAtOnce'], [1], 'one ring, on the row the key moved to, at full opacity in the same tick')

    def test_shift_tab_comes_back_to_each_sections_first(self):
        self.assertEqual(self.seen['back'], ['b1', 'a1', 'k0'], "not to the last row of the section above, nor its own button, where Qt's order comes in from below")

    def test_the_arrows_still_cross_sections(self):
        self.assertEqual(self.seen['across'], ['k1', 'a1', 'a2', 'b1', 'after'], 'along the shelf, down into one list and on into the next; Tab from there leaves the second')


LISTS = '''//@ pragma UseQApplication
//@ pragma Env QT_QUICK_CONTROLS_STYLE=Basic
import qs
import qs.modules.common
import qs.modules.common.functions
import qs.modules.ii.bar
import qs.modules.ii.bar.library
import qs.modules.ii.library
import QtQuick
import QtQuick.Layouts
import QtTest
import Quickshell

ShellRoot {
    id: harness
    property string chosen: "all"
    property string played: ""
    property string shown: "collection"
    FloatingWindow {
        id: pane
        implicitWidth: 400
        implicitHeight: 700
        ColumnLayout {
            width: 360
            MediaSearchField { id: search; objectName: "search" }
            PopupChipRow {
                choosing: true
                PopupChip { objectName: "all"; label: "All"; toggled: harness.chosen === "all"; onClicked: harness.chosen = "all" }
                PopupChip { objectName: "manga"; label: "Manga"; toggled: harness.chosen === "manga"; onClicked: harness.chosen = "manga" }
                PopupChip { objectName: "books"; label: "Books"; toggled: harness.chosen === "books"; onClicked: harness.chosen = "books" }
            }
            PopupChipRow {
                PopupChip { objectName: "play1"; label: "One"; toggled: true; onClicked: harness.played += "1" }
                PopupChip { objectName: "play2"; label: "Two"; onClicked: harness.played += "2" }
            }
            PopupSection {
                label: "Shelf"
                Row {
                    Repeater {
                        model: ListModel {
                            id: shelf
                            ListElement { name: "k0" }
                            ListElement { name: "k1" }
                            ListElement { name: "k2" }
                        }
                        delegate: CoverItem { required property string name; objectName: name; width: 100; height: 180; item: ({name: name}) }
                    }
                }
            }
            PopupSection {
                label: "List"
                PopupRow { objectName: "a1"; label: "A1"; tappable: true }
            }
            PopupChipRow {
                choosing: true
                PopupChip { objectName: "library"; label: "Library"; toggled: harness.shown === "library"; onClicked: harness.shown = "library" }
                PopupChip { id: collection; objectName: "collection"; kind: "input"; label: "Collection"; visible: harness.shown !== "closed"; toggled: harness.shown === "collection"; onClicked: harness.shown = "closed" }
            }
        }
    }
    TestCase { id: keys; name: "keys"; when: false }
    function where() {
        for (let node = pane.contentItem.Window.activeFocusItem; node; node = node.parent)
            if (node.objectName.length > 0)
                return node.objectName;
        return "";
    }
    function press(key, modifiers) { keys.keyClick(key, modifiers ?? Qt.NoModifier); return harness.where(); }
    property var seen: ({})
    readonly property var steps: [
        () => search.focusField(),
        () => harness.seen.field = [harness.press(Qt.Key_Down), harness.press(Qt.Key_Up), harness.press(Qt.Key_Down), harness.press(Qt.Key_Right)],
        () => { harness.seen.typed = [harness.press(Qt.Key_M, Qt.ShiftModifier), search.text]; search.text = ""; },
        () => harness.seen.chips = [harness.press(Qt.Key_Tab), harness.press(Qt.Key_Right) + ":" + harness.chosen, harness.press(Qt.Key_End) + ":" + harness.chosen, harness.press(Qt.Key_Right) + ":" + harness.chosen],
        () => harness.seen.chipTab = [harness.press(Qt.Key_Tab, Qt.ShiftModifier), harness.press(Qt.Key_Tab), harness.press(Qt.Key_Tab)],
        () => harness.seen.actions = [harness.press(Qt.Key_Right), harness.played, harness.press(Qt.Key_Tab)],
        () => harness.seen.ends = [harness.press(Qt.Key_End), harness.press(Qt.Key_Home), harness.press(Qt.Key_Right)],
        () => shelf.remove(1),
        () => { harness.seen.removed = harness.where(); harness.press(Qt.Key_End); shelf.remove(1); },
        () => harness.seen.removedLast = harness.where(),
        () => collection.forceActiveFocus(),
        () => harness.seen.removable = [harness.press(Qt.Key_Left) + ":" + harness.shown, harness.press(Qt.Key_Right) + ":" + harness.shown],
        () => harness.press(Qt.Key_Space),
        () => harness.seen.removed_chip = [harness.shown, harness.where()]
    ]
    property int step: 0
    StepTimer {
        interval: 200
        running: Config.ready
        onFired: {
            if (harness.step === harness.steps.length) {
                console.log("TEST seen: " + JSON.stringify(harness.seen));
                console.log("TEST load ok: true");
                Qt.quit();
                return;
            }
            harness.steps[harness.step++]();
        }
    }
}
'''


GOING = '''//@ pragma UseQApplication
//@ pragma Env QT_QUICK_CONTROLS_STYLE=Basic
import qs
import qs.modules.common
import qs.modules.common.functions
import qs.modules.common.widgets
import qs.modules.ii.bar
import qs.modules.ii.bar.library
import qs.modules.ii.library
import QtQuick
import QtQuick.Layouts
import QtTest
import Quickshell

ShellRoot {
    id: harness
    property bool section: true
    property bool page: true
    property bool on: true
    property bool shows: true
    property bool stays: true
    property bool gone: false
    FloatingWindow {
        id: pane
        implicitWidth: 400
        implicitHeight: 700
        ColumnLayout {
            width: 360
            MediaSearchField { id: search; objectName: "search" }
            PopupSection {
                visible: harness.section
                PopupRow { id: alone; objectName: "alone"; label: "Alone"; tappable: true }
            }
            ColumnLayout {
                visible: harness.page
                PopupSection {
                    PopupRow { id: paged; objectName: "paged"; label: "Paged"; tappable: true }
                }
            }
            Item { id: coming; objectName: "coming" } // A page's own, no stop for Tab
            ColumnLayout {
                enabled: harness.stays
                visible: !harness.gone
                PopupSection {
                    PopupRow {
                        objectName: "sliding"; label: "Sliding"; tappable: true
                        trailing: PopupButton { id: sliding; label: "Yes" }
                    }
                }
            }
            PopupSection {
                PopupRow {
                    objectName: "off"; label: "Off"; tappable: true
                    trailing: PopupButton { id: off; objectName: "offButton"; label: "Yes"; enabled: harness.on }
                }
                PopupRow {
                    objectName: "hides"; label: "Hides"; tappable: true
                    trailing: PopupButton { id: hides; objectName: "hidesButton"; label: "Yes"; visible: harness.shows }
                }
                PopupRow { id: last; objectName: "last"; label: "Last"; tappable: true }
            }
            PopupSection { // As the Music tab's player, under its lists
                readonly property bool keyPinned: true
                PopupRow { objectName: "pinned"; label: "Pinned"; tappable: true }
            }
        }
    }
    function where() {
        const has = pane.contentItem.Window.activeFocusItem;
        for (let node = has?.visible ? has : null; node; node = node.parent)
            if (node.objectName.length > 0)
                return node.objectName;
        return "";
    }
    property var seen: ({})
    readonly property var steps: [
        () => { KeyNav.focus(paged.plate); harness.page = false; },
        () => { harness.seen.page = harness.where(); harness.page = true; KeyNav.focus(alone.plate); harness.section = false; },
        () => { harness.seen.section = harness.where(); KeyNav.focus(off); harness.on = false; },
        () => { harness.seen.off = harness.where(); KeyNav.focus(hides); harness.shows = false; },
        () => { harness.seen.hides = harness.where(); harness.shows = true; },
        () => { KeyNav.focus(hides); search.focusField(); harness.shows = false; },
        () => { harness.seen.left = harness.where(); KeyNav.focus(sliding); harness.stays = false; coming.forceActiveFocus(); }, // As SharedAxisPages does
        () => { harness.gone = true; harness.stays = true; },
        () => { harness.seen.coming = harness.where(); KeyNav.focus(last.plate); last.visible = false; },
        () => harness.seen.last = harness.where()
    ]
    property int step: 0
    StepTimer {
        interval: 200
        running: Config.ready
        onFired: {
            if (harness.step === harness.steps.length) {
                console.log("TEST seen: " + JSON.stringify(harness.seen));
                console.log("TEST load ok: true");
                Qt.quit();
                return;
            }
            harness.steps[harness.step++]();
        }
    }
}
'''


class GoingFocusTest(ShellHarnessTest):
    """What has the focus goes, but not as a row removed from a list: its whole section, or a row's own button."""
    SHELL = GOING

    def run_once(self):
        self.seen = json.loads(self.run_harness()["seen"])

    def test_a_row_hidden_with_its_section_hands_the_focus_on(self):
        self.assertEqual(self.seen['section'], 'paged')

    def test_the_last_rows_focus_goes_to_the_one_before_it_not_to_a_row_pinned_under_the_list(self):
        self.assertEqual(self.seen['last'], 'hides')

    def test_a_row_hidden_with_its_page_does_not(self):
        self.assertEqual(self.seen['page'], '', 'the page that comes takes the focus itself')

    def test_a_button_that_goes_off_or_hides_leaves_the_focus_on_its_row(self):
        self.assertEqual([self.seen['off'], self.seen['hides']], ['off', 'hides'])

    def test_a_button_that_hides_after_the_focus_left_it_takes_nothing_back(self):
        self.assertEqual(self.seen['left'], 'search')

    def test_a_page_that_slides_away_does_not_take_the_focus_back(self):
        self.assertEqual(self.seen['coming'], 'coming')


class ListKeysTest(ShellHarnessTest):
    """A search field, chips and a shelf from the keyboard: Down goes from the field into the list and Up on the
    first cover back; a letter typed on a cover goes to the field; chips are one stop for Tab, and Left and Right
    move along them, choosing as they go only in a row that says its chips choose; Home and End go to a shelf's ends; and
    when the cover with the focus is removed, the cover nearest takes it."""
    SHELL = LISTS

    def run_once(self):
        self.seen = json.loads(self.run_harness()["seen"])

    def test_down_goes_from_the_search_into_the_list_and_up_comes_back(self):
        self.assertEqual(self.seen['field'], ['k0', 'search', 'k0', 'k1'])

    def test_a_letter_typed_on_a_cover_goes_to_the_search(self):
        self.assertEqual([self.seen['typed'][0], self.seen['typed'][1].lower()], ['search', 'm'], 'with Shift held too (the test types no capital)')

    def test_left_and_right_choose_a_filters_chip_as_they_go(self):
        self.assertEqual(self.seen['chips'], ['all', 'manga:manga', 'books:books', 'books:books'], 'Tab to the chosen chip, Right, End, Right at the end')

    def test_chips_are_one_stop_for_tab(self):
        self.assertEqual(self.seen['chipTab'], ['search', 'books', 'play1'], 'back out of the chips, in again at the chosen one, on to the next row of them')

    def test_the_arrows_move_along_chips_that_act_without_pressing_them(self):
        self.assertEqual(self.seen['actions'], ['play2', '', 'k0'], 'though one of them shows as on (a set that plays)')

    def test_the_arrows_land_on_a_chip_that_a_click_removes_without_pressing_it(self):
        self.assertEqual(self.seen['removable'], ['library:library', 'collection:library'],
                         'Left from the open collection chooses the library; Right lands back on the chip and leaves it')

    def test_a_chip_removed_from_the_keyboard_leaves_the_focus_in_its_row(self):
        self.assertEqual(self.seen['removed_chip'], ['closed', 'library'], 'Space on the collection closes it; the focus goes to the row\'s stop')

    def test_home_and_end_go_to_a_shelfs_ends(self):
        self.assertEqual(self.seen['ends'], ['k2', 'k0', 'k1'])

    def test_a_removed_covers_focus_goes_to_the_cover_nearest(self):
        self.assertEqual(self.seen['removed'], 'k2', 'k1 went: k2 is where it was')
        self.assertEqual(self.seen['removedLast'], 'k0', 'the last went: the one before it')


if __name__ == '__main__':
    unittest.main()
