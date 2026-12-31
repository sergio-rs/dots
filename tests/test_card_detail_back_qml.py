#!/usr/bin/env python3
"""A view a card opens in its place (a row's detail: the day card's task board) heads itself with the way
back, in isolated, offscreen Quickshell on the real PopupFrame: its back arrow and the view's name over it, the arrow
and the mouse's back button bringing back the card it came from. Opened from its own pill, a detail has nowhere to go
back to and shows no arrow. Every detail the clock lists (its `details`) is opened, and on a stand-in pill the
updates card as a detail, for a header and a See all page under the way back, which the task board has not. Nothing is
fetched: the services are the day's stand-ins (test_today_pill_qml), and the updates' check is off.
Run with: python3 tests/run.py card_detail_back
"""
import json
import unittest

from test_bar_popup_window_qml import PANEL_STUB
from test_today_pill_qml import TodayPillHarness

HARNESS = '''//@ pragma UseQApplication
//@ pragma Env QT_QUICK_CONTROLS_STYLE=Basic
import qs
import qs.services
import qs.modules.common
import qs.modules.ii.bar
import qs.modules.ii.bar.updates
import QtQuick
import QtTest
import Quickshell

ShellRoot {
    id: harness
    FloatingWindow {
        implicitWidth: 1600
        implicitHeight: 40
        ClockWidget { id: clock; x: 1200; width: 100; height: 40 }
        BarPill {
            id: standIn
            x: 1400
            width: 100
            height: 40
            readonly property var details: [updatesDetail]
            function openDetail(name, from) { updatesDetail.openFrom(from); }
            PopupFrame {
                hoverTarget: standIn
                Item { implicitWidth: 300; implicitHeight: 100 }
            }
            UpdatesPopup {
                id: updatesDetail
                title: "Updates"
                hoverTarget: standIn
                hoverOpens: false
            }
        }
    }
    TestCase { id: pointer; name: "pointer"; when: false }
    function say(key, value) { console.log("TEST " + key + ": " + JSON.stringify(value)); }
    function find(item, name) {
        if (!item || item.objectName === name)
            return item;
        for (const child of item.children) {
            const found = harness.find(child, name);
            if (found)
                return found;
        }
        return null;
    }
    // A pill's own card: the one popup of its that its hover opens
    function cardOf(bar) {
        const own = bar.data.find(child => (child instanceof PopupFrame || child instanceof BarCard) && child.hoverOpens);
        return own instanceof BarCard ? own.made() : own;
    }
    // Every detail a pill can open, by the name its openDetail takes
    function detailsOf(bar) {
        return bar === standIn ? { updates: bar.details[0] }
            : { tasks: bar.details[0].made() };
    }
    function heading(popup) {
        const heading = popup.item ? harness.find(popup.item.contentItem, "backHeading") : null;
        return { shown: !!heading && heading.visible, label: heading ? harness.find(heading, "pageHeading").label : "" };
    }

    // Where the card, its header and its way back are, and what shows of its content
    function places(popup) {
        const content = popup.item.contentItem;
        const card = harness.find(content, "popupBackground");
        const at = item => item ? [Math.round(item.mapToItem(card, 0, 0).x), Math.round(item.mapToItem(card, 0, 0).y)] : null;
        const back = harness.find(content, "backButton");
        const pages = harness.pagesOf(popup);
        const arrows = [];
        const count = item => {
            if (item.objectName === "backButton" && item.visible)
                arrows.push(item);
            Array.from(item.children).forEach(count);
        };
        count(content);
        // A section's heading: the first PopupHeading with a label
        const headingIn = item => item.noteRoom !== undefined && item.label.length > 0 ? item
            : Array.from(item.children).map(headingIn).find(found => found) ?? null;
        // The back row's arrow and name against the header's icon and title: [left, width] of each, in the card
        const texts = item => (item.visible && item.text !== undefined && item.font !== undefined ? [item] : [])
            .concat(...Array.from(item.children).map(texts));
        const span = item => [Math.round(item.mapToItem(card, 0, 0).x * 2) / 2, Math.round(item.width * 2) / 2];
        const headerItem = pages.parent.children.find(child => child.visible && child !== pages);
        const edges = { arrow: span(texts(back)[0]), name: span(harness.find(back.parent, "pageHeading")),
            header: headerItem ? texts(headerItem).slice(0, 2).map(span) : null };
        const listName = harness.find(pages, "pageName");
        return { edges, arrows: arrows.length, listName: listName.visible ? [listName.label, at(listName)[0]] : null,
            section: at(headingIn(harness.find(pages, "summary")))?.[0] ?? null, card: [Math.round(card.x), Math.round(card.width)], back: back.visible ? at(back) : null,
            header: at(pages.parent.children.find(child => child.visible && child !== pages) ?? null),
            name: harness.find(back.parent, "pageHeading").label, open: pages.open };
    }
    function pagesOf(popup) {
        const walk = item => typeof item.openPage === "function" ? item : Array.from(item.children).map(walk).find(found => found) ?? null;
        return walk(popup.item.contentItem);
    }

    // The clock's day: the task board comes back to the one picked, and once both are gone it is today again
    readonly property string another: GoogleCalendar.dateKey(new Date(Date.now() + 9 * 86400000))
    function calendarOf(card) {
        const walk = item => item.resetToToday !== undefined ? item : Array.from(item.children).map(walk).find(found => found) ?? null;
        return bar => bar === clock ? walk(card.contentItem) : null;
    }

    // Each case: [the pill, the detail's name, how it goes back]
    readonly property var cases: [[clock, "tasks", "arrow"], [clock, "tasks", "mouse"], [standIn, "updates", "arrow"],
        [standIn, "updates", "mouse"]]
    property int at: 0
    property real stage: 0
    property int waited: 0
    property var results: []
    StepTimer {
        interval: 150
        running: Config.ready
        onFired: {
            if (harness.at === harness.cases.length) {
                harness.say("cases", harness.results);
                harness.ownPill();
                return;
            }
            const [bar, name, how] = harness.cases[harness.at];
            const card = harness.cardOf(bar);
            const detail = harness.detailsOf(bar)[name];
            if (harness.stage === 0) { // The card, pinned as a click leaves it
                card.togglePin();
                harness.stage = 1;
            } else if (harness.stage === 1 && card.item) {
                // Updates to list, more than a section shows, so its See all is a real one wherever this runs
                SystemUpdates.pacman.succeed(["curl", "fzf", "git", "glibc", "gtk4", "linux", "mesa", "vim"].map(name => ({ name, oldVer: "1.0-1", newVer: "1.1-1" })));
                const calendar = harness.calendarOf(card)(bar);
                if (calendar)
                    calendar.selectedIso = harness.another;
                bar.openDetail(name, card);
                harness.stage = 2;
            } else if (harness.stage === 2 && detail.item && !card.active && ++harness.waited > 3) {
                // A detail with a See all page: in and back out of it first, the card and its heading where they were
                harness.waited = 0;
                const row = harness.find(detail.item.contentItem, "seeAll");
                harness.results.push({ name, how, heading: harness.heading(detail) });
                if (!row) {
                    harness.stage = 2.6;
                    return;
                }
                harness.results[harness.results.length - 1].first = harness.places(detail);
                row.tapped();
                harness.stage = 2.2;
            } else if (harness.stage === 2.2 && ++harness.waited > 4) {
                harness.waited = 0;
                harness.results[harness.results.length - 1].inside = harness.places(detail);
                if (how === "arrow")
                    harness.find(detail.item.contentItem, "backButton").clicked();
                else
                    pointer.mouseClick(harness.find(detail.item.contentItem, "popupCard"), 40, 40, Qt.BackButton);
                harness.stage = 2.4;
            } else if (harness.stage === 2.4 && ++harness.waited > 3) {
                harness.waited = 0;
                harness.results[harness.results.length - 1].out = [harness.pagesOf(detail).open, detail.active, card.active];
                harness.stage = 2.6;
            } else if (harness.stage === 2.6) {
                if (how === "arrow")
                    harness.find(detail.item.contentItem, "backButton").clicked();
                else
                    pointer.mouseClick(harness.find(detail.item.contentItem, "popupCard"), 40, 40, Qt.BackButton);
                harness.stage = 3;
            } else if (harness.stage === 3 && (card.active && !detail.active || ++harness.waited > 20)) {
                // Back, or 3 s on without it: what it came to either way
                const result = harness.results[harness.results.length - 1];
                result.back = { card: card.pinned, detail: detail.active, cameFrom: detail.cameFrom === null };
                result.sameDay = (harness.calendarOf(card)(bar)?.selectedIso ?? harness.another) === harness.another;
                harness.waited = 0;
                harness.stage = how === "mouse" ? 5 : 3.5;
            } else if (harness.stage === 5 && ++harness.waited > 3) { // The mouse's forward button: the detail again
                harness.waited = 0;
                pointer.mouseClick(harness.find(card.item.contentItem, "popupCard"), 40, 40, Qt.ForwardButton);
                harness.stage = 5.2;
            } else if (harness.stage === 5.2 && ++harness.waited > 6) { // And again: the page that was open in it
                harness.waited = 0;
                harness.results[harness.results.length - 1].forward = [detail.active, card.active, harness.pagesOf(detail)?.open ?? false];
                pointer.mouseClick(harness.find((detail.item ?? card.item).contentItem, "popupCard"), 40, 40, Qt.ForwardButton);
                harness.stage = 5.4;
            } else if (harness.stage === 5.4 && ++harness.waited > 3) {
                harness.waited = 0;
                harness.results[harness.results.length - 1].further = [detail.active, harness.pagesOf(detail)?.open ?? false];
                harness.stage = 3.5;
            } else if (harness.stage === 3.5) {
                card.forceClose();
                detail.forceClose();
                harness.stage = 4;
            } else if (harness.stage === 4 && !card.active && !detail.active) {
                harness.results[harness.results.length - 1].today = (harness.calendarOf(card)(bar)?.selectedIso ?? "") !== harness.another;
                harness.stage = 0;
                harness.at++;
            }
        }
    }
    // Opened from its own pill, nothing to go back to: no arrow, and the mouse's back button leaves it open
    property int ownStage: 0
    function ownPill() {
        const detail = harness.detailsOf(clock).tasks;
        if (harness.ownStage === 0) {
            detail.togglePin();
            harness.ownStage = 1;
        } else if (harness.ownStage === 1 && detail.item) {
            pointer.mouseClick(harness.find(detail.item.contentItem, "popupCard"), 40, 40, Qt.BackButton);
            pointer.mouseClick(harness.find(detail.item.contentItem, "popupCard"), 40, 40, Qt.ForwardButton);
            harness.say("own pill", [harness.heading(detail).shown, detail.active]);
            harness.ownStage = 2;
            harness.say("load ok", true);
            Qt.quit();
        }
    }
}
'''


class CardDetailBackTest(TodayPillHarness):
    SHELL = HARNESS

    def run_once(self):
        bar = self.config / 'modules/ii/bar'
        self.stub_bar_popups = lambda: None  # The real PopupFrame, on a stand-in window
        (bar / 'OffscreenPanelWindow.qml').write_text(PANEL_STUB)
        popup = bar / 'PopupFrame.qml'
        lines = popup.read_text().replace('component: PanelWindow {', 'component: OffscreenPanelWindow {').splitlines()
        popup.write_text('\n'.join(line for line in lines if not line.strip().startswith('WlrLayershell.')))
        super().run_once()
        self.values = {key: json.loads(value) for key, value in self.values.items() if key != 'load ok'}

    def test_every_detail_a_card_opens_heads_itself_with_the_way_back_to_it(self):
        cases = self.values['cases']
        self.assertEqual([case['name'] for case in cases], ['tasks', 'tasks', 'updates', 'updates'])
        for case in cases:
            with self.subTest(case['name'], how=case['how']):
                self.assertTrue(case['heading']['shown'], case)
                # Back by the arrow or the mouse's back button: the card it came from is up again, the detail gone
                self.assertEqual(case['back'], {'card': True, 'detail': False, 'cameFrom': True}, case)
                # The clock's on the day it was on, and on today again once it has closed
                self.assertEqual((case['sameDay'], case['today']), (True, True), case)
        # Each named by its heading
        self.assertEqual({case['name']: case['heading']['label'] for case in cases},
                         {'tasks': 'Tasks', 'updates': 'Updates'})

    # Entering a See all page moves nothing but what is under the card's heading: the way back is the same arrow in
    # the same place, the header under it and the card's place and width as they were, and that arrow comes back to
    # the list before it brings the first card back. A second arrow under the header, or the first one gone, fails.
    def test_a_page_in_a_detail_keeps_the_card_its_header_and_its_way_back_where_they_were(self):
        paged = [case for case in self.values['cases'] if 'first' in case]
        self.assertEqual([(case['name'], case['how']) for case in paged],
                         [('updates', 'arrow'), ('updates', 'mouse')])
        for case in paged:
            with self.subTest(case['name'], how=case['how']):
                first, inside = case['first'], case['inside']
                self.assertIsNotNone(first['back'])
                self.assertIsNotNone(first['header'])
                self.assertEqual([first['open'], inside['open']], [False, True])
                for what in ('card', 'back', 'header', 'name', 'arrows'):
                    self.assertEqual(inside[what], first[what], what)
                self.assertEqual(inside['arrows'], 1)
                # Its list named where the section it came from was
                self.assertTrue(inside['listName'][0])
                self.assertEqual(inside['listName'][1], first['section'])
                # Back once: the list again, in the same card
                self.assertEqual(case['out'], [False, True, False])

    # Back twice, the page and then the detail, and the mouse's forward button opens both again, one at a time
    def test_forward_opens_again_the_detail_then_the_page_that_was_open_in_it(self):
        for case in self.values['cases']:
            if case['how'] == 'mouse':
                with self.subTest(case['name']):
                    self.assertEqual(case['forward'], [True, False, False])
                    self.assertEqual(case['further'], [True, case['name'] == 'updates'])

    # The back row is on the content edge with the header under it, as the Pixel's: its arrow centred where the
    # header's icon is, its name on the header's title's column. An arrow on the rows' icon column, 16 further in
    # (where it was before), or a header moved off the edge alone, fails.
    def test_the_way_back_and_the_header_share_their_two_left_edges(self):
        paged = [case for case in self.values['cases'] if 'first' in case and case['first']['edges']['header']]
        self.assertGreaterEqual(len(paged), 2)
        for case in paged:
            with self.subTest(case['name']):
                edges = case['first']['edges']
                (icon_x, icon_width), (title_x, _) = edges['header']
                arrow_x, arrow_width = edges['arrow']
                self.assertAlmostEqual(arrow_x + arrow_width / 2, icon_x + icon_width / 2, delta=1)
                self.assertEqual(edges['name'][0], title_x)
                self.assertEqual(icon_x, 16)  # The card's content edge (popupMargin)

    def test_a_detail_opened_from_its_own_pill_has_no_way_back(self):
        self.assertEqual(self.values['own pill'], [False, True])


if __name__ == '__main__':
    unittest.main()
