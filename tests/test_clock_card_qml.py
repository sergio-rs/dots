#!/usr/bin/env python3
"""The bar's clock in isolated, offscreen Quickshell (tests/shell_harness.py): its pill shows the time
alone unless its bar asks for the date (end-4's bar did), and its card is the calendar and, beside it, the day picked:
one list of its events and the tasks due that day, today's overdue tasks on a line of their own. A day with more than
the card has room for ends in See all, which opens the day in the card, and the card fits a 1080-pixel-high screen
with everything open. The right sidebar's list of the day (CalendarEventList) opens an event whole in view.
Run with: python3 tests/run.py clock_card
"""
import datetime
import json
import shutil
import unittest

from shell_harness import ShellHarnessTest, SOURCE

HARNESS = '''//@ pragma UseQApplication
//@ pragma Env QT_QUICK_CONTROLS_STYLE=Basic
import qs
import qs.services
import qs.modules.common
import qs.modules.ii.bar
import qs.modules.ii.sidebarRight.calendar
import QtQuick
import Quickshell

ShellRoot {
    id: harnessRoot
    FloatingWindow {
        implicitWidth: 600
        implicitHeight: 40
        Row {
            ClockWidget { id: clock }
            ClockWidget { id: datedClock; showDate: true }
        }
    }
    ClockWidgetPopup { id: clockPopup; hoverTarget: clock; maxContentHeight: 998 } // A 1080 screen's
    readonly property var day: harnessRoot.under(clockPopup.contentItem, item => item.objectName === "day")
    FloatingWindow {
        implicitWidth: 400
        implicitHeight: 400
        CalendarEventList {
            id: sidebarDay
            width: 400
            selectedIso: GoogleCalendar.dateKey(new Date())
        }
    }
    function say(key, value) {
        console.log("TEST " + key + ": " + JSON.stringify(value));
    }
    function texts(item, found) {
        if (typeof item.forceLayout === "function")
            item.forceLayout();
        for (const child of item.children) {
            if (child.hoverTarget !== undefined)
                continue;
            if (child.visible && typeof child.text === "string" && child.text.length > 0 && child.font !== undefined)
                found.push(child.text);
            harnessRoot.texts(child, found);
        }
        return found;
    }
    function popupTexts() {
        return harnessRoot.texts(clockPopup.contentItem, []);
    }
    function under(item, wanted) {
        for (const child of item.children) {
            const found = wanted(child) ? child : harnessRoot.under(child, wanted);
            if (found)
                return found;
        }
        return null;
    }
    function giveEvents(count, location) {
        const day = new Date(new Date().getFullYear(), new Date().getMonth(), new Date().getDate());
        GoogleCalendar.load.succeed({ [GoogleCalendar.dateKey(day)]: Array.from({ length: count }, (_, i) => ({ "id": "e" + i, "title": "Event " + (i + 1),
            "location": location, "allDay": true, "start": day, "end": new Date(day.getTime() + 86400000), "firstDay": true, "lastDay": true, "url": "" })) });
    }
    function dayRows() { // The rows the day shows, but its ways on
        const section = harnessRoot.under(harnessRoot.day, item => item.pageRows !== undefined && item.pageTitle !== "Overdue");
        return Array.from(section.rows).filter(row => row.visible && row.modelData !== undefined);
    }
    function seeAll() { // What the day's See all says ("" while it isn't there)
        const more = harnessRoot.under(harnessRoot.day, item => item.objectName === "seeAll");
        return more.visible ? more.label : "";
    }
    // A day with that many events: how many rows the card draws, and what See all says
    function dayOf(count, location) {
        harnessRoot.giveEvents(count, location);
        return [harnessRoot.dayRows().length, harnessRoot.seeAll()];
    }
    function lists() { // The day's rows, and the overdue line ("" while it isn't there)
        const overdue = harnessRoot.under(harnessRoot.day, item => item.objectName === "overdue");
        return [harnessRoot.dayRows().map(row => row.label), overdue.visible ? overdue.label : ""];
    }
    function dayShown() { // Whether it has events, and whether it names tomorrow: [events, tomorrow]
        return [harnessRoot.dayRows().some(row => row.label.startsWith("Event")), harnessRoot.popupTexts().includes(Translation.date(new Date(harnessRoot.tomorrow + "T00:00:00"), "dddd, d MMMM"))];
    }
    property string tomorrow
    property string firstRow
    property var shorter
    property int step: 0
    StepTimer {
        interval: 1500
        running: Config.ready
        onFired: {
            const day = new Date(new Date().getFullYear(), new Date().getMonth(), new Date().getDate());
            const at = (hours, minutes) => day.getTime() + (hours * 60 + minutes) * 60000;
            const soon = new Date().getHours() * 60 + new Date().getMinutes(); // Minutes ahead of now, not at a clock time
            if (harnessRoot.step === 0) {
                Vikunja.list = [{ "id": 1, "content": "Pay the rent", "done": false, "dueAt": at(0, soon + 9), "projectId": 1, "status": "todo" },
                    { "id": 2, "content": "Late", "done": false, "dueAt": at(-5, 0), "projectId": 1, "status": "todo" },
                    { "id": 3, "content": "Finished", "done": true, "dueAt": at(0, soon + 4), "projectId": 1, "status": "done" },
                    { "id": 4, "content": "Tomorrow", "done": false, "dueAt": at(24, 10), "projectId": 1, "status": "todo" }];
                const events = {};
                events[GoogleCalendar.dateKey(day)] = [
                    { "title": "Call", "location": "", "allDay": false, "start": new Date(at(0, soon + 3)), "end": new Date(at(0, soon + 18)), "url": "https://calendar.example/call" },
                    { "title": "Over", "location": "", "allDay": false, "start": new Date(at(0, soon - 60)), "end": new Date(at(0, soon - 30)), "url": "" },
                    { "title": "Holiday", "location": "", "allDay": true, "start": day, "end": new Date(at(24, 0)), "url": "" }];
                GoogleCalendar.load.succeed(events);
                HomeAssistant.load.succeed({ "sensor.dispensed": { "state": "28" } });
            } else if (harnessRoot.step === 1) {
                harnessRoot.say("time", DateTime.time);
                harnessRoot.say("clock texts", harnessRoot.texts(clock, []));
                harnessRoot.say("dated clock texts", harnessRoot.texts(datedClock, []));
                const calendar = harnessRoot.under(clockPopup.contentItem, item => item.resetToToday !== undefined);
                harnessRoot.say("lists today", harnessRoot.lists());
                harnessRoot.say("texts today", harnessRoot.popupTexts());
                calendar.selectedIso = GoogleCalendar.dateKey(new Date(at(24, 0)));
            } else if (harnessRoot.step === 2) {
                harnessRoot.say("lists another day", harnessRoot.lists());
                harnessRoot.under(clockPopup.contentItem, item => item.resetToToday !== undefined).resetToToday();
                Vikunja.list = [];
                HomeAssistant.load.succeed({});
                GoogleCalendar.load.succeed({});
            } else if (harnessRoot.step === 3) {
                harnessRoot.say("empty texts", harnessRoot.popupTexts());
                harnessRoot.say("five", harnessRoot.dayOf(5, ""));
                const said = row => [row.open, row.value, harnessRoot.under(row, item => item.objectName === "eventWhen").text];
                harnessRoot.dayOf(2, "Room 2");
                harnessRoot.dayRows()[0].tapped();
                const first = said(harnessRoot.dayRows()[0]);
                harnessRoot.dayRows()[1].tapped();
                harnessRoot.say("opened", [first, harnessRoot.dayRows()[0].open, harnessRoot.dayRows()[1].open]);
                clockPopup.active = false;
                clockPopup.active = true;
                harnessRoot.say("opened once closed", harnessRoot.dayRows()[1].open);
                // The last row of the right sidebar's full list, as Reduce motion opens it: at once, and whole in view
                ForkConfig.options.appearance.reducedMotion = true;
                harnessRoot.giveEvents(5, "");
                const events = harnessRoot.under(sidebarDay, item => item.objectName === "dayEvents");
                events.forceLayout();
                events.itemAtIndex(4).tapped();
                const last = events.itemAtIndex(4);
                harnessRoot.say("last opened", [last.height > last.lineHeight, last.y + last.height <= events.contentY + events.height + 1]);
                ForkConfig.options.appearance.reducedMotion = false;
                harnessRoot.dayOf(30, "");
            } else if (harnessRoot.step === 4) {
                harnessRoot.under(clockPopup.contentItem, item => item.resetToToday !== undefined).selectedIso = harnessRoot.tomorrow = GoogleCalendar.dateKey(new Date(at(24, 0)));
                harnessRoot.say("another day picked", harnessRoot.dayShown());
            } else if (harnessRoot.step === 5) {
                harnessRoot.say("another day shown", harnessRoot.dayShown());
                harnessRoot.under(clockPopup.contentItem, item => item.resetToToday !== undefined).resetToToday();
            } else if (harnessRoot.step === 6) {
                harnessRoot.say("thirty", harnessRoot.dayOf(30, "Room 2"));
                // The tallest day: titles on two lines, and fifteen overdue tasks unfolded over it
                const long = "A title so long that it takes both of the lines its row has for it, whatever the font";
                Vikunja.list = Array.from({ length: 15 }, (_, i) => ({ "id": 10 + i, "content": long, "done": false, "dueAt": at(-24 * (i + 1), 0), "projectId": 1, "status": "todo" }))
                    .concat(Array.from({ length: 9 }, (_, i) => ({ "id": 40 + i, "content": long, "done": false, "dueAt": at(0, 0), "projectId": 1, "status": "todo" })));
                harnessRoot.under(harnessRoot.day, item => item.objectName === "overdue").tapped();
            } else if (harnessRoot.step === 7) {
                const fit = () => [harnessRoot.lists()[1], harnessRoot.dayRows().length, clockPopup.contentItem.implicitHeight, clockPopup.maxContentHeight];
                harnessRoot.say("tallest", fit());
                clockPopup.maxContentHeight = 686; // A 768 screen's
                harnessRoot.shorter = fit;
            } else if (harnessRoot.step === 8) {
                harnessRoot.say("tallest on a shorter screen", harnessRoot.shorter());
                clockPopup.maxContentHeight = 998;
                Vikunja.list = [];
                harnessRoot.firstRow = harnessRoot.dayRows()[0].label;
                harnessRoot.under(harnessRoot.day, item => item.objectName === "seeAll").tapped();
            } else if (harnessRoot.step === 9) {
                const page = harnessRoot.under(clockPopup.contentItem, item => item.objectName === "pageList");
                page.forceLayout();
                const first = page.itemAtIndex(0);
                harnessRoot.say("page", [clockPopup.canGoBack, page.count, first.label === harnessRoot.firstRow, first.value]);
                // Pinned, the pointer gone from it: then closed, its fade over
                const calendar = harnessRoot.under(clockPopup.contentItem, item => item.resetToToday !== undefined);
                calendar.selectedIso = harnessRoot.tomorrow;
                clockPopup.pinned = true;
                clockPopup.open = false;
            } else {
                const calendar = harnessRoot.under(clockPopup.contentItem, item => item.resetToToday !== undefined);
                harnessRoot.say("pinned keeps its day", calendar.selectedIso === harnessRoot.tomorrow);
                clockPopup.pinned = false;
                clockPopup.active = false;
                harnessRoot.say("closed is back on today", calendar.selectedIso === GoogleCalendar.dateKey(day));
                console.log("TEST load ok: true");
                Qt.quit();
            }
            harnessRoot.step += 1;
        }
    }
}
'''


class ClockCardTest(ShellHarnessTest):
    SHELL = HARNESS
    CONFIG = {'bar': {'homeAssistant': {'foodDispensed': 'sensor.dispensed'}, 'googleCalendar': {'enable': True}}}

    def install_services(self):
        super().install_services()
        shutil.copytree(SOURCE / 'services', self.config / 'services', dirs_exist_ok=True,
                        ignore=shutil.ignore_patterns('IdleInhibit.qml', 'KeyringStorage.qml', 'Translation.qml'))

    def run_once(self):
        now = datetime.datetime.now()
        if now.hour * 60 + now.minute > 24 * 60 - 25:
            self.skipTest('The rows are minutes ahead of now and would fall on the next day')
        self.stub_bar_popups()
        self.values = {key: json.loads(value) for key, value in self.run_harness().items() if key != 'load ok'}

    def test_the_pill_shows_the_time_alone(self):
        self.assertEqual(self.values['clock texts'], [self.values['time']])
        # A bar that asks for the date (as end-4's did) still gets it, before the time.
        dated = self.values['dated clock texts']
        self.assertEqual(len(dated), 2)
        self.assertEqual(dated[1], self.values['time'])

    def test_a_day_is_one_list_of_its_events_and_the_tasks_due_that_day(self):
        # What is over or done is not in it, and an overdue task is on its own line, under today alone.
        self.assertEqual(self.values['lists today'], [['Fed', 'Holiday', 'Call', 'Pay the rent'], '1 overdue'])
        self.assertEqual(self.values['lists another day'], [['Tomorrow'], ''])
        self.assertNotIn('Late', self.values['texts today'])  # Folded

    def test_a_day_past_its_rows_ends_in_see_all(self):
        self.assertEqual(self.values['five'], [5, ''])
        self.assertEqual(self.values['thirty'], [6, 'See all 30'])

    def test_with_the_overdue_tasks_open_a_1080_screen_holds_the_day_and_on_a_shorter_one_it_gives_way(self):
        overdue, rows, height, most = self.values['tallest']
        self.assertEqual((overdue, rows), ('15 overdue', 6))  # Whole, beside the month
        self.assertLessEqual(height, most)
        overdue, rows, height, most = self.values['tallest on a shorter screen']
        self.assertEqual(overdue, '15 overdue')
        self.assertGreaterEqual(rows, 3)
        self.assertLess(rows, 6)
        self.assertLessEqual(height, most)

    def test_an_event_opens_in_place_one_at_a_time_until_the_card_closes(self):
        self.assertEqual(self.values['opened'], [[True, 'All day', 'All day · Room 2'], False, True])
        self.assertFalse(self.values['opened once closed'])

    def test_the_sidebars_last_event_opens_whole_in_view_with_reduced_motion(self):
        self.assertEqual(self.values['last opened'], [True, True])

    def test_see_all_opens_the_whole_day_in_the_card(self):
        self.assertEqual(self.values['page'], [True, 30, True, 'All day'])  # It starts with the day's first row

    # Its name and its events go together, once the last day's have faded out: none of them slides off as if dismissed.
    def test_another_day_picked_takes_the_last_ones_place_whole(self):
        self.assertEqual(self.values['another day picked'], [True, False], 'its events and its name')
        self.assertEqual(self.values['another day shown'], [False, True])

    def test_a_pinned_card_keeps_the_day_picked_until_it_closes(self):
        self.assertTrue(self.values['pinned keeps its day'])
        self.assertTrue(self.values['closed is back on today'])

    def test_an_empty_day_says_so(self):
        self.assertIn('Nothing scheduled for today', self.values['empty texts'])


if __name__ == '__main__':
    unittest.main()
