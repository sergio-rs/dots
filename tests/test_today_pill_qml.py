#!/usr/bin/env python3
"""The bar's Today pill in isolated, offscreen Quickshell (tests/shell_harness.py): Today lists the calendar's events and due tasks by time, an overdue task first, with
a feeder's food from Home Assistant, under one weather line; its pill shows the weather now, and the day's next
item (the bar's island's) is the first upcoming row. With the To-do lists module off, the day has no tasks.
Run with: python3 tests/run.py today_pill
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
import qs.modules.ii.bar.today
import QtQuick
import QtQuick.Layouts
import Quickshell

ShellRoot {
    id: harnessRoot
    FloatingWindow {
        implicitWidth: 600
        implicitHeight: 40
        TodayBar { id: todayBar }
    }
    function texts(item, found) {
        for (const child of item.children) {
            if (child.hoverTarget !== undefined)
                continue;
            if (child.visible && typeof child.text === "string" && child.text.length > 0 && child.font !== undefined && child.iconSize === undefined)
                found.push(child.text);
            harnessRoot.texts(child, found);
        }
        return found;
    }
    Timer {
        interval: 2500
        running: Config.ready
        onTriggered: {
            const day = new Date(new Date().getFullYear(), new Date().getMonth(), new Date().getDate());
            const at = (hours, minutes) => day.getTime() + (hours * 60 + minutes) * 60000;
            const soon = new Date().getHours() * 60 + new Date().getMinutes(); // The rows are minutes ahead of now, not at a clock time
            Homeserver.statusLoad.succeed({ monitors: [{ "id": 1, "name": "a", "state": "down", "since": 0, "message": "" },
                { "id": 2, "name": "b", "state": "up", "since": 0, "message": "" }] });
            Vikunja.list = [{ "content": "Late", "done": false, "dueAt": at(-5, 0), "projectId": 1, "status": "todo" },
                { "content": "Invoice", "done": false, "dueAt": at(0, soon + 6), "projectId": 1, "status": "todo" },
                { "content": "Finished", "done": true, "dueAt": at(0, soon + 7), "projectId": 1, "status": "done" },
                { "content": "Next week", "done": false, "dueAt": at(24 * 5 + 9, 0), "projectId": 1, "status": "todo" }];
            const events = {};
            events[GoogleCalendar.dateKey(day)] = [{ "id": "1", "title": "Call", "location": "", "allDay": false,
                "start": new Date(at(0, soon + 3)), "end": new Date(at(0, soon + 18)), "firstDay": true, "lastDay": true }];
            GoogleCalendar.load.succeed(events);
            HomeAssistant.load.succeed({ "sensor.dispensed": { "state": "28.4" }, "sensor.planned": { "state": "56" } });
            harnessRoot.report = true;
        }
    }
    property bool report: false
    Timer {
        interval: 3500
        running: harnessRoot.report
        onTriggered: {
            const day = new Date(new Date().getFullYear(), new Date().getMonth(), new Date().getDate());
            console.log("TEST entries: " + JSON.stringify(todayPopup.entries.map(entry => entry.title)));
            console.log("TEST next: " + JSON.stringify([Agenda.next.title, Agenda.next.label]));
            console.log("TEST labels: " + JSON.stringify(todayPopup.entries.map(entry => [entry.title, entry.label])));
            // The card's visible parts, its sections however deep its pages hold them, in order
            const shown = [];
            const walk = item => {
                for (const child of item.children.filter(child => child.visible)) {
                    if (child.rows !== undefined || child.title !== undefined)
                        shown.push(child);
                    else
                        walk(child);
                }
            };
            walk(todayPopup.contentItem);
            console.log("TEST header: " + JSON.stringify(shown.filter(item => item.rows === undefined).map(item => item.title)));
            console.log("TEST sections: " + JSON.stringify(shown.filter(item => item.rows !== undefined)
                .map(item => [item.label, item.rows.filter(row => row.visible && row.label !== undefined).map(row => [row.label, row.value])])));
            console.log("TEST today width: " + JSON.stringify([todayPopup.contentItem.implicitWidth, Appearance.sizes.popupColumnWidth]));
            console.log("TEST todayTexts: " + JSON.stringify(harnessRoot.texts(todayBar, [])));
            const find = (item, name) => {
                for (const child of item.children) {
                    const found = child.objectName === name ? child : find(child, name);
                    if (found)
                        return found;
                }
                return null;
            };
            const tasksDetail = todayBar.details[1].made();
            find(todayPopup.contentItem, "allTasks").tapped();
            console.log("TEST all tasks: " + JSON.stringify([tasksDetail.pinned, tasksDetail.takeoverPopup === todayPopup]));
            console.log("TEST load ok: true");
            Qt.quit();
        }
    }
    TodayPopup { id: todayPopup; hoverTarget: todayBar }
}
'''


class TodayPillHarness(ShellHarnessTest):
    SHELL = HARNESS
    CONFIG = {'bar': {'homeserver': {'enable': True}, 'weather': {'enable': True},
                      'homeAssistant': {'foodDispensed': 'sensor.dispensed', 'foodPlanned': 'sensor.planned'}}}

    def install_services(self):
        super().install_services()
        services = self.config / 'services'
        shutil.copytree(SOURCE / 'services', services, dirs_exist_ok=True,
                        ignore=shutil.ignore_patterns('IdleInhibit.qml', 'KeyringStorage.qml', 'Translation.qml', 'Weather.qml'))
        (services / 'Weather.qml').write_text('''pragma Singleton
import QtQuick
import Quickshell
import qs.modules.common
Singleton {
    property bool gpsActive: false
    readonly property bool current: load.has
    readonly property var data: load.value ?? {}
    property LoadState load: LoadState {
        Component.onCompleted: succeed({city: "Lisbon", temp: "21°C", tempFeelsLike: "19°C", wCode: 2, uv: 0, wind: "12 km/h",
        windDir: "WNW", precip: "0 mm", humidity: "40%", visib: "10 km", press: "1016 hPa", sunrise: "08:00", sunset: "18:00"})
    }
    function getData() {}
}
''')

    def run_once(self):
        now = datetime.datetime.now()
        if not 25 <= now.hour * 60 + now.minute <= 24 * 60 - 25:
            self.skipTest('The rows are minutes around now and would fall on another day')
        self.stub_bar_popups()
        self.values = self.run_harness()


class TodayPillTest(TodayPillHarness):
    def test_today_lists_the_day_by_time(self):
        # The overdue task, the day's food (a whole-day item: Home Assistant has no meal times), then by time.
        self.assertEqual(json.loads(self.values['entries']), ['Late', 'Fed', 'Call', 'Invoice'])
        labels = dict(json.loads(self.values['labels']))
        self.assertEqual(labels['Late'], 'Overdue')
        self.assertEqual(labels['Fed'], '28 / 56 g')

    def test_the_popup_is_the_weather_line_then_one_timeline(self):
        # No header: the weather line comes first.
        self.assertEqual(json.loads(self.values['header']), [])
        weather, timeline = json.loads(self.values['sections'])
        self.assertEqual(weather, ['', [['21°C', 'Feels like 19°C']]])
        self.assertEqual(timeline[0], 'Schedule')
        # The day, then the way to every task (the task board, in the card's place)
        self.assertEqual([label for label, _ in timeline[1]], ['Late', 'Fed', 'Call', 'Invoice', 'See all tasks'])

    def test_see_all_tasks_opens_the_task_board_in_the_cards_place(self):
        self.assertEqual(json.loads(self.values['all tasks']), [True, True])

    def test_the_popup_is_a_card_column_wide(self):
        # However short the day's titles, the card keeps the clock popup's column width rather than eliding them.
        width, column = json.loads(self.values['today width'])
        self.assertGreaterEqual(width, column)

    def test_the_next_item_is_the_first_upcoming_row(self):
        title, label = json.loads(self.values['next'])
        self.assertEqual(title, 'Call')
        self.assertEqual(dict(json.loads(self.values['labels']))[title], label)  # The row says the same

    def test_the_pill_shows_the_weather_now(self):
        self.assertEqual(json.loads(self.values['todayTexts']), ['21°'])


class TodayPillTodoOffTest(TodayPillHarness):
    """The To-do lists module off: the day has no tasks, and no way to the board."""
    CONFIG = {**TodayPillHarness.CONFIG, 'todo': {'vikunja': {'enable': False}}}

    def test_the_day_has_no_tasks_and_no_way_to_them(self):
        _, timeline = json.loads(self.values['sections'])
        self.assertEqual([label for label, _ in timeline[1]], ['Fed', 'Call'])


if __name__ == '__main__':
    unittest.main()
