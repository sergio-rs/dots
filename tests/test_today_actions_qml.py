#!/usr/bin/env python3
"""Today's actions, in isolated, offscreen Quickshell against a fake Vikunja: a due task's check marks
it done in Vikunja (through the real Vikunja service), today or on another day, and offers an Undo in the task's own place, so no other
row moves and a double click's second press does nothing, that puts it back; an event row
carries its calendar link (its Calendar button's, tests/test_today_events_qml.py); and every row keeps the popup's one text column, with the check on the
right edge.
Run with: python3 tests/run.py today_actions
"""
import datetime
import json
import shutil
import unittest

from shell_harness import ShellHarnessTest, SOURCE
from test_todo_vikunja import FakeVikunja, TOKEN, task

HARNESS = '''//@ pragma UseQApplication
//@ pragma Env QT_QUICK_CONTROLS_STYLE=Basic
import qs
import qs.services
import qs.modules.common
import qs.modules.ii.bar
import QtQuick
import QtQuick.Layouts
import Quickshell

ShellRoot {
    id: harnessRoot
    FloatingWindow {
        implicitWidth: 600
        implicitHeight: 700
        ClockWidgetPopup {
            id: popup
            hoverTarget: null
        }
    }
    property var opened: []
    readonly property var day: harnessRoot.find(popup.contentItem, "day")
    readonly property var due: harnessRoot.day.overdue.concat(harnessRoot.day.entries) // The board's tasks are overdue ones
    function say(key, value) {
        console.log("TEST " + key + ": " + JSON.stringify(value));
    }
    function find(item, name) {
        for (const child of item.children) {
            if (child.objectName === name && child.visible)
                return child;
            const inner = harnessRoot.find(child, name);
            if (inner)
                return inner;
        }
        return null;
    }
    function under(item, wanted) {
        for (const child of item.children) {
            const found = wanted(child) ? child : harnessRoot.under(child, wanted);
            if (found)
                return found;
        }
        return null;
    }
    function rows() {
        const found = [];
        const walk = item => {
            for (const child of item.children) {
                if (child.visible && child.tappable !== undefined && child.label !== undefined)
                    found.push(child);
                walk(child);
            }
        };
        walk(popup.contentItem);
        return found;
    }
    // The card's rows, each its label, place and height
    function places() {
        return harnessRoot.rows().filter(row => row.objectName !== "overdue").map(row => [row.label, Math.round(row.mapToItem(popup.contentItem, 0, 0).y), row.height]);
    }
    function unfolded() { // The overdue tasks, whole: a tap eases them open
        const section = harnessRoot.under(popup.contentItem, item => item.pageTitle === "Overdue");
        return section.height > harnessRoot.find(section, "overdue").height && !section.clip;
    }
    function tick(label) {
        harnessRoot.find(harnessRoot.rows().find(row => row.label === label), "tick").clicked();
    }
    function undoOf(label) {
        return harnessRoot.find(harnessRoot.rows().find(row => row.label === "Done: " + label), "undo");
    }
    property int step: 0
    readonly property var steps: [
        [() => Vikunja.load.has && Vikunja.list.length > 0 && !Vikunja.refreshing, () => harnessRoot.find(popup.contentItem, "overdue").tapped()],
        [() => harnessRoot.rows().some(row => row.label === "Pay the rent") && harnessRoot.unfolded(), () => {
            const entry = harnessRoot.due.find(entry => entry.taskId === 1);
            harnessRoot.say("before", harnessRoot.due.map(entry => [entry.title, entry.taskId ?? null]));
            const row = harnessRoot.rows().find(row => row.label === "Pay the rent");
            const tick = harnessRoot.find(row, "tick");
            const rowRight = row.mapToItem(popup.contentItem, row.width, 0).x;
            const tickRight = tick.mapToItem(popup.contentItem, tick.width, 0).x;
            const icons = harnessRoot.rows().filter(row => row.icon.length > 0).map(row => row.icon);
            harnessRoot.say("geometry", [rowRight - tickRight, tick.width, icons.length > 0]);
            harnessRoot.say("places", harnessRoot.places());
            tick.clicked();
            harnessRoot.undoOf("Pay the rent").clicked(); // The rest of a double click: the Undo is where the tick was
            harnessRoot.say("after tick", harnessRoot.due.map(entry => entry.title));
        }],
        [() => true, () => {
            harnessRoot.say("places after tick", harnessRoot.places());
            harnessRoot.tick("Feed the cat");
        }],
        [() => !Vikunja.refreshing && Vikunja.writesInFlight === 0 && Date.now() - harnessRoot.day.pressed.at > Qt.styleHints.mouseDoubleClickInterval, () => {
            harnessRoot.say("places after both", harnessRoot.places());
            const undo = harnessRoot.undoOf("Pay the rent");
            harnessRoot.say("undo size", [undo.implicitHeight, (undo.implicitWidth - undo.contentItem.implicitWidth) / 2]);
            undo.clicked();
            undo.clicked(); // The rest of a double click
        }],
        [() => harnessRoot.due.some(entry => entry.taskId === 1), () => harnessRoot.say("ticked after undo", harnessRoot.day.ticked.map(task => task.row.title))],
        [() => true, () => harnessRoot.say("places after undo", harnessRoot.places())],
        [() => !Vikunja.refreshing && Vikunja.writesInFlight === 0 && Vikunja.list.find(task => task.id === 1)?.done === false && harnessRoot.due.some(entry => entry.taskId === 1), () => {
            harnessRoot.say("event", harnessRoot.due.filter(entry => entry.taskId === undefined).map(entry => [entry.title, entry.url]));
            const calendar = harnessRoot.under(popup.contentItem, item => item.resetToToday !== undefined);
            const now = new Date();
            calendar.selectedIso = GoogleCalendar.dateKey(new Date(now.getFullYear(), now.getMonth(), now.getDate() + 1));
        }],
        [() => harnessRoot.day.pages.transform.length === 0 && harnessRoot.rows().some(row => row.label === "Water the plants"), () => {
            harnessRoot.say("another day", harnessRoot.places());
            harnessRoot.tick("Water the plants");
        }],
        [() => !Vikunja.refreshing && Vikunja.writesInFlight === 0 && Vikunja.list.find(task => task.id === 7)?.done !== false, () => {
            harnessRoot.say("another day ticked", harnessRoot.places());
            console.log("TEST load ok: true");
            Qt.quit();
        }],
    ]
    StepTimer {
        interval: 50
        running: Config.ready
        onFired: {
            const [until, then] = harnessRoot.steps[harnessRoot.step];
            if (!until())
                return;
            harnessRoot.step += 1;
            then();
        }
    }
    Timer {
        interval: 30000
        running: true
        onTriggered: {
            harnessRoot.say("stuck at step " + harnessRoot.step, Vikunja.list.length);
            console.log("TEST load ok: true");
            Qt.quit();
        }
    }
    Component.onCompleted: {
        const day = new Date(new Date().getFullYear(), new Date().getMonth(), new Date().getDate());
        const events = {};
        events[GoogleCalendar.dateKey(day)] = [{ "id": "e1", "title": "Dentist", "location": "", "url": "https://calendar.example/event/e1", "allDay": true,
            "start": day, "end": new Date(day.getTime() + 86400000), "firstDay": true, "lastDay": true }];
        GoogleCalendar.load.succeed(events);
        Vikunja.refresh();
    }
}
'''


class TodayActionsTest(ShellHarnessTest):
    SHELL = HARNESS

    def install_services(self):
        super().install_services()
        shutil.copytree(SOURCE / 'services', self.config / 'services', dirs_exist_ok=True,
                        ignore=shutil.ignore_patterns('IdleInhibit.qml', 'KeyringStorage.qml', 'Translation.qml'))

    def setUp(self):
        super().setUp()
        self.stub_bar_popups()
        self.vikunja = FakeVikunja()
        tomorrow = datetime.datetime.now().astimezone() + datetime.timedelta(days=1)
        self.vikunja.tasks[7] = task(7, 1, title='Water the plants', due_date=tomorrow.replace(hour=12, minute=0).isoformat(timespec='seconds'))
        self.addCleanup(self.vikunja.server.shutdown)
        token = self.home / 'vikunja-token'
        token.write_text(TOKEN + '\n')
        (self.home / 'config/illogical-impulse/fork.json').write_text(json.dumps(
            {'todo': {'vikunja': {'baseUrl': self.vikunja.url, 'tokenPath': str(token), 'pollInterval': 600}}}))

    def test_a_due_task_is_ticked_off_in_vikunja_and_undone(self):
        values = {key: json.loads(value) for key, value in self.run_harness().items() if key != 'load ok'}
        self.assertNotIn('stuck', ' '.join(values), values)
        self.assertIn(['Pay the rent', 1], values['before'])
        # Ticked: no longer due at once, and still so after the second press, on the Undo that took the tick's place.
        self.assertNotIn('Pay the rent', values['after tick'])
        # Each Undo row stands in its task's place, as tall, so every other row stays where it was.
        places = values['places']
        self.assertIn('Dentist', [label for label, _, _ in places])
        self.assertGreater(len({y for _, y, _ in places}), 3)  # Laid out, each at its own height

        def done(*titles):
            return [[f'Done: {label}' if label in titles else label, y, height] for label, y, height in places]
        self.assertEqual(values['places after tick'], done('Pay the rent'))
        self.assertEqual(values['places after both'], done('Pay the rent', 'Feed the cat'))
        self.assertEqual(values['places after undo'], done('Feed the cat'))
        # Vikunja had it done, then undone: one update each way, the task as it was.
        self.assertEqual(self.vikunja.writes.count(('POST', '/tasks/1')), 2)
        # Undone: back in the list, Vikunja not done.
        self.assertEqual(values['undo size'], [36, 14])
        self.assertEqual(values['ticked after undo'], ['Done: Feed the cat'])
        self.assertFalse(self.vikunja.tasks[1]['done'])
        self.assertEqual(self.vikunja.tasks[1]['due_date'], '2026-11-20T10:00:00+01:00')
        # Another day's, the same: Vikunja has it done, its Undo in its place
        other = values['another day']
        self.assertEqual(values['another day ticked'], [[label.replace('Water', 'Done: Water'), y, height] for label, y, height in other])
        self.assertIn('Water the plants', [label for label, _, _ in other])
        self.assertTrue(self.vikunja.tasks[7]['done'])
        # An event row carries the link it opens.
        self.assertIn(['Dentist', 'https://calendar.example/event/e1'], values['event'])
        # The check uses the settings' 28 px button size.
        _edge, size, has_icons = values['geometry']
        self.assertEqual(size, 28)
        self.assertTrue(has_icons)


if __name__ == '__main__':
    unittest.main()
