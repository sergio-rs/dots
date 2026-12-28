#!/usr/bin/env python3
"""A NotificationGroup's folded and expanded states, in isolated, offscreen Quickshell, as the Pixel's shade shows a
group: folded, a line for each of its latest five (AOSP's count for a group in the shade), or two in a popup (a
heads-up's); expanded, every one. Its header names the app once there is more than one or it is expanded, and a lone
folded notification puts its own title there.
Run with: python3 tests/run.py notification_group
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
    function notification(id) {
        return { notificationId: id, appName: "Messages", appIcon: "", summary: "Title " + (-id), body: "Body",
                 image: "", urgency: NotificationUrgency.Normal.toString(), actions: [], time: Date.now() };
    }
    function group(count) {
        const list = [];
        for (let i = 1; i <= count; i++) list.push(harness.notification(-i));
        return { appName: "Messages", appIcon: "", notifications: list, time: Date.now() };
    }
    readonly property var cases: ({
        sevenFolded: { group: group(7) },
        sevenPopup: { group: group(7), popup: true },
        sevenExpanded: { group: group(7), expanded: true },
        oneFolded: { group: group(1) },
        oneExpanded: { group: group(1), expanded: true }
    })

    FloatingWindow {
        implicitWidth: 400
        implicitHeight: 600
        Column {
            id: column
            Repeater {
                model: Object.keys(harness.cases)
                NotificationGroup {
                    required property int index
                    required property string modelData
                    objectName: modelData
                    width: 380
                    notificationGroup: harness.cases[modelData].group
                    popup: harness.cases[modelData].popup ?? false
                    expanded: harness.cases[modelData].expanded ?? false
                }
            }
        }
    }

    function find(node, test) {
        if (test(node)) return node;
        for (const child of node.data ?? []) {
            const found = harness.find(child, test);
            if (found) return found;
        }
        return null;
    }
    Timer {
        interval: 1000
        running: Config.ready
        onTriggered: {
            const groups = {};
            for (const group of column.children.filter(child => child.objectName)) {
                const list = harness.find(group, node => node instanceof ListView);
                const header = harness.find(group, node => node.objectName === "notificationHeaderName");
                // A notification folded away stays in the list at no height (expanding grows it): count those shown
                const lines = list.contentItem.children.filter(item => item.notificationObject && item.shown).length;
                groups[group.objectName] = { lines: lines, header: header.text };
            }
            console.log("TEST groups: " + JSON.stringify(groups));
            console.log("TEST load ok: true");
            Qt.quit();
        }
    }
}
'''


class NotificationGroupTest(ShellHarnessTest):
    CONFIG = {}
    SHELL = HARNESS

    def run_once(self):
        self.groups = json.loads(self.run_harness()['groups'])

    def test_a_folded_group_shows_a_line_for_each_of_its_latest_five(self):
        self.assertEqual(self.groups['sevenFolded']['lines'], 5, self.groups)

    def test_a_folded_popup_shows_two(self):
        self.assertEqual(self.groups['sevenPopup']['lines'], 2, self.groups)

    def test_an_expanded_group_shows_every_one(self):
        self.assertEqual(self.groups['sevenExpanded']['lines'], 7, self.groups)

    def test_the_header_names_the_app_for_a_group(self):
        for name in ('sevenFolded', 'sevenExpanded', 'oneExpanded'):
            self.assertEqual(self.groups[name]['header'], 'Messages', f'{name}: {self.groups}')

    def test_a_lone_folded_notification_shows_its_title_in_the_header(self):
        self.assertEqual(self.groups['oneFolded']['header'], 'Title 1', self.groups)


if __name__ == '__main__':
    unittest.main()
