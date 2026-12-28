#!/usr/bin/env python3
"""The bar's clock in isolated, offscreen Quickshell (tests/shell_harness.py): its pill shows the time
alone unless its bar asks for the date (end-4's bar did), and its card is the calendar only: the
calendar's own list of the day picked, today included, and none of today's tasks, which are the
Today card's. A day with more events than the list has room for ends in See all, which opens the day in the card.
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
    ClockWidgetPopup { id: clockPopup; hoverTarget: clock }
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
    // A day with that many events: how many rows the list draws, whether they fit in it and it leaves See all clear
    // (it takes the clicks where it lies), and what See all says ("" while it isn't there)
    function dayOf(count, location) {
        const day = new Date(new Date().getFullYear(), new Date().getMonth(), new Date().getDate());
        GoogleCalendar.load.succeed({ [GoogleCalendar.dateKey(day)]: Array.from({ length: count }, (_, i) => ({ "id": "e" + i, "title": "Event " + (i + 1),
            "location": location, "allDay": true, "start": day, "end": new Date(day.getTime() + 86400000), "firstDay": true, "lastDay": true, "url": "" })) });
        const list = harnessRoot.under(clockPopup.contentItem, item => item.objectName === "dayEvents");
        const more = harnessRoot.under(clockPopup.contentItem, item => item.objectName === "seeAll");
        list.forceLayout();
        return [list.count, list.contentHeight <= list.height && (!more.visible || list.mapToItem(null, 0, list.height).y <= more.mapToItem(null, 0, 0).y), more.visible ? more.label : ""];
    }
    // The card's day list, and whether any row of the card's own (a PopupRow outside that list) shows: [list shown, rows]
    function lists() {
        const calendar = harnessRoot.under(clockPopup.contentItem, item => item.resetToToday !== undefined);
        const own = calendar.children.find(item => item.selectedIso !== undefined && item.events !== undefined);
        let rows = 0;
        const walk = item => {
            for (const child of item.children) {
                if (!child.visible || child === own)
                    continue;
                if (child.tappable !== undefined && child.label !== undefined)
                    rows += 1;
                walk(child);
            }
        };
        walk(clockPopup.contentItem);
        return [own.visible, rows];
    }
    function dayShown() { // Whether the list has events, and whether it names tomorrow: [events, tomorrow]
        const list = harnessRoot.under(clockPopup.contentItem, item => item.objectName === "dayEvents");
        list.forceLayout();
        return [list.count > 0, harnessRoot.popupTexts().includes(new Date(harnessRoot.tomorrow + "T00:00:00").toLocaleDateString(Qt.locale(), "dddd, MMMM d"))];
    }
    property string tomorrow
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
                harnessRoot.say("lists another day", harnessRoot.lists());
                calendar.resetToToday();
                Vikunja.list = [];
                GoogleCalendar.load.succeed({});
            } else if (harnessRoot.step === 2) {
                harnessRoot.say("empty texts", harnessRoot.popupTexts());
                harnessRoot.say("five", harnessRoot.dayOf(5, ""));
                const events = harnessRoot.under(clockPopup.contentItem, item => item.objectName === "dayEvents");
                const said = row => [row.open, row.value, harnessRoot.under(row, item => item.objectName === "eventWhen").text];
                harnessRoot.dayOf(2, "Room 2");
                events.itemAtIndex(0).tapped();
                const first = said(events.itemAtIndex(0));
                events.itemAtIndex(1).tapped();
                // The last row of a full list, as Reduce motion opens it: at once, and whole in view
                ForkConfig.options.appearance.reducedMotion = true;
                harnessRoot.dayOf(5, "");
                events.itemAtIndex(4).tapped();
                const last = events.itemAtIndex(4);
                harnessRoot.say("last opened", [last.height > last.lineHeight, last.y + last.height <= events.contentY + events.height + 1]);
                ForkConfig.options.appearance.reducedMotion = false;
                harnessRoot.dayOf(2, "Room 2");
                events.itemAtIndex(1).tapped();
                harnessRoot.say("opened", [first, events.itemAtIndex(0).open, events.itemAtIndex(1).open]);
                clockPopup.active = false;
                clockPopup.active = true;
                harnessRoot.say("opened once closed", events.itemAtIndex(1).open);
                harnessRoot.dayOf(30, ""); // See all takes its height once it shows
            } else if (harnessRoot.step === 3) {
                harnessRoot.under(clockPopup.contentItem, item => item.resetToToday !== undefined).selectedIso = harnessRoot.tomorrow = GoogleCalendar.dateKey(new Date(at(24, 0)));
                harnessRoot.say("another day picked", harnessRoot.dayShown());
            } else if (harnessRoot.step === 4) {
                harnessRoot.say("another day shown", harnessRoot.dayShown());
                harnessRoot.under(clockPopup.contentItem, item => item.resetToToday !== undefined).resetToToday();
            } else if (harnessRoot.step === 5) {
                harnessRoot.say("thirty", harnessRoot.dayOf(30, ""));
                harnessRoot.say("thirty with places", harnessRoot.dayOf(30, "Room 2"));
                harnessRoot.under(clockPopup.contentItem, item => item.objectName === "seeAll").tapped();
            } else if (harnessRoot.step === 6) {
                const page = harnessRoot.under(clockPopup.contentItem, item => item.objectName === "pageList");
                page.forceLayout();
                const first = page.itemAtIndex(0);
                harnessRoot.say("page", [clockPopup.canGoBack, page.count, first.label, first.subtitle, first.value]);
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

    def test_today_shows_in_the_calendars_own_list(self):
        # Today's events in the calendar's list, as any other day's, and no rows of the card's own.
        self.assertEqual(self.values['lists today'], [True, 0])
        self.assertEqual(self.values['lists another day'], [True, 0])
        self.assertIn('Call', self.values['texts today'])
        self.assertIn('Holiday', self.values['texts today'])

    def test_a_day_past_what_fits_ends_in_see_all_with_no_row_cut(self):
        self.assertEqual(self.values['five'], [5, True, ''])
        self.assertEqual(self.values['thirty'], [4, True, 'See all 30'])
        shown, whole, more = self.values['thirty with places']  # Two lines each, so fewer
        self.assertLess(shown, 4)
        self.assertEqual([whole, more], [True, 'See all 30'])

    def test_an_event_opens_in_place_one_at_a_time_until_the_card_closes(self):
        self.assertEqual(self.values['opened'], [[True, 'All day', 'All day · Room 2'], False, True])
        self.assertFalse(self.values['opened once closed'])

    def test_the_last_event_opens_whole_in_view_with_reduced_motion(self):
        self.assertEqual(self.values['last opened'], [True, True])

    def test_see_all_opens_the_whole_day_in_the_card(self):
        self.assertEqual(self.values['page'], [True, 30, 'Event 1', 'Room 2', 'All day'])

    # Its name and its events go together, once the last day's have faded out: none of them slides off as if dismissed.
    def test_another_day_picked_takes_the_last_ones_place_whole(self):
        self.assertEqual(self.values['another day picked'], [True, False], 'its events and its name')
        self.assertEqual(self.values['another day shown'], [False, True])

    def test_a_pinned_card_keeps_the_day_picked_until_it_closes(self):
        self.assertTrue(self.values['pinned keeps its day'])
        self.assertTrue(self.values['closed is back on today'])

    def test_an_empty_day_says_so(self):
        self.assertIn('No events', self.values['empty texts'])
        self.assertNotIn('Nothing scheduled for today', self.values['empty texts'])


if __name__ == '__main__':
    unittest.main()
