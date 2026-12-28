#!/usr/bin/env python3
"""An expanded NotificationItem's action row, in isolated, offscreen Quickshell: a row whose buttons fit its width reads
as at its end, so its trailing edge fade stays hidden over the last button (Copy), with app actions or without; a row
of more actions than fit still scrolls, and fades.
Run with: python3 tests/run.py notification_item
"""
import json
import unittest

from shell_harness import ShellHarnessTest

HARNESS = '''//@ pragma UseQApplication
//@ pragma Env QT_QUICK_CONTROLS_STYLE=Basic
import qs.modules.common
import qs.modules.common.widgets
import QtQuick
import Quickshell
import Quickshell.Services.Notifications

ShellRoot {
    id: harness
    function notification(id, actions) {
        return { notificationId: id, appName: "Files", appIcon: "", summary: "Copy finished", body: "12 photos were copied.",
                 image: "", urgency: NotificationUrgency.Normal.toString(), actions: actions, time: Date.now() };
    }
    readonly property var cases: ({
        none: notification(-1, []),
        two: notification(-2, [{ identifier: "a", text: "Snooze" }, { identifier: "b", text: "Open" }]),
        many: notification(-3, ["Reply", "Mark as read", "Archive", "Open in the browser", "Mute this thread"]
            .map((text, i) => ({ identifier: String(i), text: text })))
    })

    FloatingWindow {
        implicitWidth: 400
        implicitHeight: 600
        Column {
            id: column
            Repeater {
                model: Object.keys(harness.cases)
                NotificationItem {
                    required property int index
                    required property string modelData
                    objectName: modelData
                    width: 380
                    expanded: true
                    notificationObject: harness.cases[modelData]
                }
            }
        }
    }

    function flickable(node) {
        if (node instanceof Flickable) return node;
        for (const child of node.data ?? []) {
            const found = harness.flickable(child);
            if (found) return found;
        }
        return null;
    }
    Timer {
        interval: 1000
        running: Config.ready
        onTriggered: {
            const rows = {};
            for (const item of column.children.filter(child => child.objectName)) {
                const f = harness.flickable(item);
                rows[item.objectName] = { width: f.width, contentWidth: f.contentWidth, atXEnd: f.atXEnd };
            }
            console.log("TEST rows: " + JSON.stringify(rows));
            console.log("TEST load ok: true");
            Qt.quit();
        }
    }
}
'''


class NotificationItemActionRowTest(ShellHarnessTest):
    CONFIG = {}
    SHELL = HARNESS

    def run_once(self):
        self.rows = json.loads(self.run_harness()['rows'])

    def test_a_row_that_fits_is_at_its_end(self):
        for name in ('none', 'two'):
            row = self.rows[name]
            self.assertGreater(row['width'], 0, row)
            self.assertTrue(row['atXEnd'], f'{name}: {row}')

    def test_a_row_of_more_than_fits_scrolls(self):
        row = self.rows['many']
        self.assertGreater(row['contentWidth'], row['width'], row)
        self.assertFalse(row['atXEnd'], row)


if __name__ == '__main__':
    unittest.main()
