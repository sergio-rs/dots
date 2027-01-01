#!/usr/bin/env python3
"""The day's card as it's used, in isolated, offscreen Quickshell (tests/shell_harness.py): a click on the clock pins it
and a right click asks again for the day; the month and the card's width stay where they are whatever the day beside them
shows; a day picked over See all shows that day, and over an event's form sets the day it starts; midnight passes with the
card open; Tab goes from the month to the day; the overdue line says it unfolds; and on a narrow screen both columns fit, the
event form's own month too. Leaving that form shows the picked day's month again, and what unfolds comes whole into view.
Run with: python3 tests/run.py day_card
"""
import json
import re
import shutil
import unittest

from shell_harness import ShellHarnessTest, SOURCE

TEMPLATE = '''//@ pragma UseQApplication
//@ pragma Env QT_QUICK_CONTROLS_STYLE=Basic
import qs
import qs.services
import qs.modules.common
import qs.modules.common.functions
import qs.modules.ii.bar
import QtQuick
import QtTest
import Quickshell

ShellRoot {
    id: harness
    TestCase { id: hand; when: false }
    FloatingWindow {
        implicitWidth: 900
        implicitHeight: 1100
        ClockWidget { id: clock; x: 400 }
        ClockWidgetPopup { id: card; y: 60; hoverTarget: clock; maxContentHeight: 998 }
        Flickable { // A card too tall for its screen, as PopupFrame scrolls it
            id: shortCard
            y: 60
            width: 800
            height: 300
            contentHeight: harness.content.implicitHeight
        }
    }
    readonly property Item content: card.contentItem
    readonly property var pinned: clock.data.find(child => child instanceof BarCard && child.hoverOpens).made()
    readonly property Item calendar: harness.under(harness.content, item => item.resetToToday !== undefined)
    readonly property Item day: harness.under(harness.content, item => item.objectName === "day")
    readonly property Item pages: harness.under(harness.content, item => typeof item.openPage === "function")
    function say(key, value) {
        console.log("TEST " + key + ": " + JSON.stringify(value));
    }
    function under(item, wanted, shown) {
        for (const child of item.children) {
            if (shown && !child.visible)
                continue;
            const found = wanted(child) ? child : harness.under(child, wanted, shown);
            if (found)
                return found;
        }
        return null;
    }
    function named(name) {
        return harness.under(harness.content, item => item.objectName === name, true);
    }
    function at(day, minutes) { // Of December 2026
        return new Date(2026, 11, day, 0, minutes ?? 0);
    }
    function event(day, title, minutes) {
        return { id: title, title, location: "", allDay: minutes === undefined, start: harness.at(day, minutes), end: minutes === undefined ? harness.at(day + 1) : harness.at(day, minutes + 30),
            firstDay: true, lastDay: true, url: "" };
    }
    function pick(iso) {
        harness.under(harness.calendar, item => item.objectName === "day:" + iso).clicked();
    }
    function click(button) {
        hand.mouseClick(clock, clock.width / 2, clock.height / 2, button);
    }
    function plan() { // The rows the day shows, and the overdue line
        const labels = [];
        const walk = item => {
            for (const child of item.children) {
                if (!child.visible)
                    continue;
                if (child.modelData?.kind !== undefined && child.label !== undefined)
                    labels.push(child.label);
                walk(child);
            }
        };
        walk(harness.day);
        return [labels, harness.named("overdue")?.label ?? ""];
    }
    // Where the month is and how wide the card, which stay
    function place() {
        const from = harness.calendar.mapToItem(harness.content, 0, 0);
        return [from.x, from.y, harness.calendar.width, harness.content.implicitWidth];
    }
    function columns() { // Each column's left and right edge, and the rightmost edge of a row in the day's
        const span = item => { const x = item.mapToItem(harness.content, 0, 0).x; return [x, x + item.width]; };
        const rows = [];
        const walk = item => Array.from(item.children).filter(child => child.visible).forEach(child => { if (child.popupSegment === true) rows.push(span(child)[1]); walk(child); });
        walk(harness.pages);
        const days = Array.from({ length: 7 }, (_, i) => span(harness.under(harness.calendar, item => item.objectName === "day:2026-12-" + String(7 + i).padStart(2, "0"))));
        return { month: span(harness.calendar), days: [days[0][0], days[6][1]], day: span(harness.pages), rows: Math.max(...rows), card: harness.content.implicitWidth };
    }
    function focusIn() { // Which column has the focus, and on what
        const item = harness.content.Window.activeFocusItem;
        for (let up = item; up; up = up.parent) {
            if (up === harness.calendar)
                return "month";
            if (up === harness.pages)
                return "day";
        }
        return "";
    }
    property var heights: [] // The overdue tasks' section's, each it takes
    Connections {
        target: harness.under(harness.day, item => item.pageTitle === "Overdue")
        function onHeightChanged() {
            harness.heights.push(Math.round(target.height * 10) / 10);
        }
    }
    property int step: 0
    readonly property var steps: [
/*STEPS*/    ]
    function picker() { // The form's month: its edges with every button's in it, and the day column's
        const month = harness.named("dayPicker");
        const span = item => { const x = item.mapToItem(harness.content, 0, 0).x; return [x, x + item.width]; };
        const spans = [];
        const walk = item => Array.from(item.children).filter(child => child.visible).forEach(child => { if (child.buttonRadius !== undefined) spans.push(span(child)); walk(child); });
        walk(month);
        return { buttons: spans.length, from: Math.min(...spans.map(span => span[0])), to: Math.max(...spans.map(span => span[1])), day: span(harness.pages), card: harness.content.implicitWidth };
    }
    function away() { // To January, on the 19th
        harness.calendar.monthShift = 1;
        harness.pick("2027-01-19");
    }
    function month() { // The month shown, and the day marked in it
        const picked = harness.under(harness.calendar, item => item.selected === true && item.cell !== undefined);
        return [harness.calendar.monthShift, picked?.cell.iso ?? ""];
    }
    readonly property Item list: harness.under(harness.content, item => item.objectName === "pageList")
    function last() {
        harness.list.forceLayout();
        return harness.list.itemAtIndex(harness.list.count - 2); // An event: the task due that day is after them
    }
    function rowOf(label) {
        return harness.under(harness.day, item => item.label === label && item.modelData !== undefined, true);
    }
    function inView(row, view) { // Whether it is unfolded, and how far past the view's top and foot it reaches
        if (!row)
            return { open: false };
        const y = row.mapToItem(view, 0, 0).y;
        return { open: row.height > row.lineHeight || row.open === undefined, above: Math.max(0, -y), below: Math.max(0, y + row.height - view.height) };
    }
    function marked() { // The day with today's ring
        return harness.under(harness.calendar, item => item.isToday === 1)?.objectName ?? "";
    }
    StepTimer {
        interval: 500 // Past a day's fade and a page's
        running: Config.ready && ForkConfig.ready
        onFired: if (harness.step < harness.steps.length) harness.steps[harness.step++]()
    }
}
'''

# The card as it's used
CARD_STEPS = '''        () => {
            DateTime.clock = { date: harness.at(10, 9 * 60) };
            GoogleCalendar.load.succeed({
                "2026-12-10": Array.from({ length: 9 }, (_, i) => harness.event(10, "Today " + i, 600 + i)),
                "2026-12-11": [harness.event(11, "Tomorrow")], "2026-12-12": [harness.event(12, "Saturday")], "2027-01-01": [Object.assign(harness.event(32, "New year"))] });
            Vikunja.list = [{ id: 1, content: "Late", done: false, dueAt: harness.at(8).getTime(), projectId: 1, status: "todo" },
                { id: 2, content: "Due today", done: false, dueAt: harness.at(10).getTime(), projectId: 1, status: "todo" }];
            harness.calendar.resetToToday();
        },
        () => {
            [harness.pinned, clock.details[0].made()].forEach(card => card.visible = false); // The stand-ins lie over the pill
            const pinned = [harness.pinned.pinned];
            harness.click(Qt.LeftButton);
            pinned.push(harness.pinned.pinned);
            const asks = [Agenda.asks];
            harness.click(Qt.RightButton);
            asks.push(Agenda.asks);
            pinned.push(harness.pinned.pinned); // A right click leaves it as it is
            harness.click(Qt.LeftButton);
            pinned.push(harness.pinned.pinned);
            harness.say("clicks", { pinned, asks });
        },
        () => {
            harness.say("today", harness.plan());
            harness.say("place", harness.place());
            const line = harness.named("overdue");
            const spoken = () => [line.plate.Accessible.name, line.plate.Accessible.expandable, line.plate.Accessible.expanded];
            const folded = spoken();
            line.tapped();
            harness.say("overdue spoken", [folded, spoken()]);
        },
        () => {
            harness.say("place overdue", harness.place());
            harness.named("overdue").tapped();
            harness.named("seeAll").tapped();
        },
        () => {
            harness.say("place see all", harness.place());
            card.backRequested();
        },
        () => {
            harness.say("back from see all", [harness.pages.open, harness.calendar.selectedIso]);
            harness.named("seeAll").tapped();
        },
        () => harness.pick("2026-12-12"), // Over See all: that day, from its start
        () => {
            harness.say("picked over see all", [harness.pages.open, harness.plan()]);
            harness.say("place another day", harness.place());
            harness.calendar.edit(null);
        },
        () => {
            harness.say("form", [harness.pages.open, EventDraft.fields.startDay]);
            harness.say("place form", harness.place());
            harness.pick("2026-12-11"); // Over the form: the day the event starts
        },
        () => {
            harness.say("picked over the form", [harness.pages.open, EventDraft.fields.startDay, harness.calendar.selectedIso]);
            card.backRequested();
        },
        () => {
            harness.say("back from the form", [harness.pages.open, harness.plan()[0]]);
            harness.calendar.resetToToday();
        },
        () => {
            harness.under(harness.calendar, item => item.objectName === "day:2026-12-10").forceActiveFocus();
            const places = [harness.focusIn()];
            for (let i = 0; i < 3; i++) {
                hand.keyClick(Qt.Key_Tab);
                places.push(harness.focusIn());
            }
            harness.say("tab", places);
        },
        () => { DateTime.clock = { date: harness.at(11, 0) }; },
        () => { // Today was picked: the new day is, and yesterday's task is overdue
            harness.say("midnight on today", [harness.calendar.selectedIso, harness.plan(), harness.marked()]);
            harness.pick("2026-12-12");
        },
        () => { DateTime.clock = { date: harness.at(31, 23 * 60) }; },
        () => { DateTime.clock = { date: harness.at(32, 0) }; },
        () => { // Another day was: it stays, and so does its month
            harness.say("midnight on another day", [harness.calendar.selectedIso, harness.calendar.monthShift, harness.plan()[0]]);
            harness.calendar.resetToToday();
        },
        () => {
            harness.say("the new year", [harness.calendar.selectedIso, harness.marked()]);
            DateTime.clock = { date: harness.at(10, 9 * 60) };
            harness.calendar.resetToToday();
        },
        () => { harness.say("wide", harness.columns()); card.barScreen = { width: 1280, height: 800 }; },
        () => { harness.say("1280", harness.columns()); card.barScreen = { width: 683, height: 384 }; },
        () => { harness.say("683", harness.columns()); card.barScreen = { width: 640, height: 400 }; },
        () => { harness.say("640", harness.columns()); harness.say("load ok", true); Qt.quit(); }
'''

# An event's form in it, and what unfolds
FORM_STEPS = '''        () => {
            DateTime.clock = { date: harness.at(10, 9 * 60) };
            GoogleCalendar.load.succeed({
                "2026-12-10": Array.from({ length: 9 }, (_, i) => harness.event(10, "Today " + i, 600 + i)),
                "2026-12-11": [harness.event(11, "Tomorrow")], "2026-12-12": [harness.event(12, "Saturday")], "2027-01-01": [Object.assign(harness.event(32, "New year"))] });
            Vikunja.list = [{ id: 1, content: "Late", done: false, dueAt: harness.at(8).getTime(), projectId: 1, status: "todo" },
                { id: 2, content: "Due today", done: false, dueAt: harness.at(10).getTime(), projectId: 1, status: "todo" }];
            harness.calendar.resetToToday();
        },
        () => { harness.calendar.edit(null); },
        // The form's own month (its Starts and Ends), at each width the card takes
        () => { card.barScreen = { width: 600, height: 800 }; harness.named("endDay").clicked(); },
        () => { harness.say("picker 600", harness.picker()); card.barScreen = { width: 640, height: 400 }; },
        () => { harness.say("picker 640", harness.picker()); card.barScreen = { width: 683, height: 384 }; },
        () => { harness.say("picker 683", harness.picker()); card.barScreen = null; },
        () => {
            harness.say("picker wide", harness.picker());
            harness.under(harness.named("dayPicker"), item => item.objectName === "day:2026-12-13").clicked(); // The week's last day
            harness.say("picked in the form", EventDraft.fields.endDay);
            EventDraft.cancel();
            harness.pick("2026-12-12");
        },
        () => { // Browsed away and a day picked there, then back: the arrow, Escape, Cancel
            harness.calendar.edit(null);
            harness.away();
        },
        () => { harness.say("away", harness.month()); harness.under(harness.pages, item => item.button !== undefined && item.back !== undefined, true).button.clicked(); },
        () => {
            harness.say("back by the arrow", harness.month());
            harness.calendar.edit(null); // As it was left, on the day picked in it
            harness.say("the draft again", [EventDraft.fields.startDay, harness.month()]);
        },
        () => card.backRequested(),
        () => { harness.say("back by Escape", harness.month()); harness.calendar.edit(null); },
        () => harness.named("cancelEvent").clicked(),
        () => { harness.say("back by Cancel", harness.month()); harness.calendar.edit(null); harness.away(); },
        () => EventDraft.finish(), // As a save ends
        () => { harness.say("saved", [harness.month(), harness.calendar.selectedIso]); harness.calendar.resetToToday(); },
        // The last row unfolds whole in view: on a See all page, and where the card itself scrolls
        () => {
            card.maxContentHeight = 400;
            harness.named("seeAll").tapped();
        },
        () => { // Eased, then at once (Reduce motion)
            harness.list.positionViewAtEnd();
            harness.last().tapped();
        },
        () => {
            harness.say("see all last", harness.inView(harness.last(), harness.list));
            harness.last().tapped();
        },
        () => {
            ForkConfig.options.appearance.reducedMotion = true;
            harness.list.positionViewAtEnd();
            harness.last().tapped();
        },
        () => {
            harness.say("see all last, reduced", harness.inView(harness.last(), harness.list));
            card.maxContentHeight = 998;
            card.backRequested();
        },
        () => {
            harness.content.parent = shortCard.contentItem;
            shortCard.contentY = shortCard.contentHeight - shortCard.height - 60; // Its last event at the foot
            harness.rowOf("Today 4").tapped();
        },
        () => {
            harness.say("card last", harness.inView(harness.rowOf("Today 4"), shortCard));
            harness.rowOf("Today 4").tapped();
            ForkConfig.options.appearance.reducedMotion = false;
            harness.content.parent = card;
            shortCard.visible = false; // Over the card
            [harness.pinned, clock.details[0].made()].forEach(card => card.visible = false);
            Vikunja.list = Array.from({ length: 9 }, (_, i) => ({ id: 10 + i, content: "Late " + i, done: false, dueAt: harness.at(8).getTime(), projectId: 1, status: "todo" }));
        },
        () => { // Unfolded and folded: a click eases it with the card, the keys do it at once
            harness.heights = [];
            hand.mouseClick(harness.named("overdue").plate, 20, 20);
        },
        () => { harness.say("overdue by click", harness.heights); harness.heights = []; hand.mouseClick(harness.named("overdue").plate, 20, 20); },
        () => { harness.say("overdue folded by click", [harness.heights, harness.named("seeAllOverdue") !== null]); harness.heights = []; KeyNav.focus(harness.named("overdue").plate); hand.keyClick(Qt.Key_Return); },
        () => { harness.say("overdue by key", harness.heights); harness.heights = []; hand.keyClick(Qt.Key_Return); },
        () => {
            harness.say("overdue folded by key", harness.heights);
            harness.named("overdue").tapped();
            card.maxContentHeight = 300;
        },
        () => harness.named("seeAllOverdue").tapped(), // Its rows open the task board: none unfolds
        () => harness.list.positionViewAtEnd(),
        () => {
            harness.list.forceLayout();
            harness.say("overdue last", [harness.list.count, harness.inView(harness.list.itemAtIndex(harness.list.count - 1), harness.list)]);
            harness.say("load ok", true);
            Qt.quit();
        }
'''


class DayCardHarness(ShellHarnessTest):
    CONFIG = {'bar': {'googleCalendar': {'enable': True}}}

    def install_services(self):
        super().install_services()
        services = self.config / 'services'
        shutil.copytree(SOURCE / 'services', services, dirs_exist_ok=True,
                        ignore=shutil.ignore_patterns('IdleInhibit.qml', 'KeyringStorage.qml', 'Translation.qml'))
        # Counted, and nothing asked: a refresh would replace the events and tasks given here
        agenda = (services / 'Agenda.qml').read_text()
        counted, times = re.subn(r'    function refresh\(\) \{\n.*?\n    \}\n', '    property int asks: 0\n    function refresh() { root.asks++; }\n', agenda, flags=re.S)
        self.assertEqual(times, 1)
        (services / 'Agenda.qml').write_text(counted)

    def run_once(self):
        self.stub_bar_popups()
        self.seen = {key: json.loads(value) for key, value in self.run_harness().items() if key != 'load ok'}


class DayCardTest(DayCardHarness):
    SHELL = TEMPLATE.replace('/*STEPS*/', CARD_STEPS)

    def test_a_click_pins_the_card_a_second_closes_it_and_a_right_click_asks_again(self):
        self.assertEqual(self.seen['clicks'], {'pinned': [False, True, True, False], 'asks': [0, 1]})

    def test_overdue_tasks_are_todays_alone(self):
        self.assertEqual(self.seen['today'][1], '1 overdue')
        self.assertEqual(self.seen['picked over see all'], [False, [['Saturday'], '']])

    def test_the_month_and_the_cards_width_stay_whatever_the_day_shows(self):
        for name in ('overdue', 'see all', 'another day', 'form'):
            self.assertEqual(self.seen[f'place {name}'], self.seen['place'], name)

    def test_see_all_and_the_form_come_back_to_the_day_they_were_opened_from(self):
        self.assertEqual(self.seen['back from see all'], [False, '2026-12-10'])
        self.assertEqual(self.seen['back from the form'], [False, ['Saturday']])

    def test_a_day_picked_with_the_form_open_is_the_events(self):
        self.assertEqual(self.seen['form'], [True, '2026-12-12'])
        self.assertEqual(self.seen['picked over the form'], [True, '2026-12-11', '2026-12-12'])

    def test_as_midnight_passes_today_moves_on_and_another_day_picked_stays(self):
        iso, (rows, overdue), marked = self.seen['midnight on today']
        self.assertEqual((iso, rows, overdue, marked), ('2026-12-11', ['Tomorrow'], '2 overdue', 'day:2026-12-11'))
        self.assertEqual(self.seen['midnight on another day'], ['2026-12-12', -1, ['Saturday']])
        self.assertEqual(self.seen['the new year'], ['2027-01-01', 'day:2027-01-01'])

    def test_tab_goes_from_the_month_to_the_day(self):
        self.assertEqual(self.seen['tab'][:2], ['month', 'day'])

    def test_the_overdue_line_says_it_unfolds_and_whether_it_is(self):
        self.assertEqual(self.seen['overdue spoken'], [['1 overdue', True, False], ['1 overdue', True, True]])

    def test_on_a_narrow_screen_the_columns_give_way_and_nothing_is_past_them(self):
        self.assertEqual(self.seen['1280'], self.seen['wide'])
        self.assertEqual(self.seen['wide']['card'], 340 + 16 + 340)
        for width in (683, 640):
            with self.subTest(width):
                seen = self.seen[str(width)]
                self.assertEqual(seen['card'], width - 2 * 5 - 2 * 16)  # The screen less a window's gap and the card's margin, each side
                self.assertGreaterEqual(seen['days'][0], seen['month'][0])
                self.assertLessEqual(seen['days'][1], seen['month'][1])
                self.assertEqual(seen['day'][0], seen['month'][1] + 16)
                self.assertLessEqual(seen['rows'], seen['card'])


class DayCardFormTest(DayCardHarness):
    SHELL = TEMPLATE.replace('/*STEPS*/', FORM_STEPS)

    def test_the_forms_own_month_is_whole_in_the_card_at_every_width(self):
        for width in ('600', '640', '683', 'wide'):
            with self.subTest(width):
                seen = self.seen[f'picker {width}']
                self.assertGreater(seen['buttons'], 6 * 7)
                self.assertGreaterEqual(seen['from'], seen['day'][0])
                self.assertLessEqual(seen['to'], seen['day'][1])
                self.assertLessEqual(seen['day'][1], seen['card'])
        self.assertEqual(self.seen['picked in the form'], '2026-12-13')

    def test_leaving_the_form_shows_the_picked_days_month_again(self):
        self.assertEqual(self.seen['away'], [1, '2027-01-19'])
        for way in ('the arrow', 'Escape', 'Cancel'):
            with self.subTest(way):
                self.assertEqual(self.seen[f'back by {way}'], [0, '2026-12-12'])
        self.assertEqual(self.seen['the draft again'], ['2027-01-19', [1, '2027-01-19']])

    def test_a_saved_event_shows_its_day(self):
        self.assertEqual(self.seen['saved'], [[1, '2027-01-19'], '2027-01-19'])

    def test_the_last_event_unfolds_whole_in_view(self):
        for name in ('see all last', 'see all last, reduced', 'card last'):
            with self.subTest(name):
                self.assert_whole(self.seen[name])

    def test_see_all_of_the_overdue_scrolls_to_its_last_whole(self):
        count, seen = self.seen['overdue last']
        self.assertEqual((count, seen['above'], seen['below']), (9, 0, 0))

    def assert_whole(self, seen):
        self.assertTrue(seen['open'])
        self.assertLess(seen['above'], 1)
        self.assertLess(seen['below'], 1)

    def test_the_overdue_tasks_unfold_on_a_click_with_the_card_and_from_the_keys_at_once(self):
        folded, whole = self.seen['overdue folded by key'][-1], self.seen['overdue by key'][-1]
        self.assertGreater(whole, folded + 100)
        for name, heights, end in (('open', self.seen['overdue by click'], whole), ('fold', self.seen['overdue folded by click'][0], folded)):
            with self.subTest(name):
                self.assertEqual(heights[-1], end)
                self.assertTrue([height for height in heights if folded + 1 < height < whole - 1], heights)
        self.assertFalse(self.seen['overdue folded by click'][1])  # Its rows are gone once it has closed
        self.assertEqual(self.seen['overdue by key'], [whole])
        self.assertEqual(self.seen['overdue folded by key'], [folded])


if __name__ == '__main__':
    unittest.main()
