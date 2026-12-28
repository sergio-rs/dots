#!/usr/bin/env python3
"""The secondary tab button (the To Do widget's project tabs, in the Tasks popup and the sidebar), in isolated,
offscreen Quickshell (tests/shell_harness.py): a count past 99 shows as 99+ in the count's room, a title
longer than the tab the bar gives it elides inside its own tab rather than running into the next one, and a short
title beside a count stays whole where the count's spare room would have cut it.
Run with: python3 tests/run.py tab_button
"""
import json
import unittest

from shell_harness import ShellHarnessTest

HARNESS = '''//@ pragma UseQApplication
//@ pragma Env QT_QUICK_CONTROLS_STYLE=Basic
import qs
import qs.modules.common
import qs.modules.common.widgets
import QtQuick
import QtTest
import Quickshell

ShellRoot {
    id: harnessRoot
    function texts(button, item, found) {
        for (const child of item.children) {
            if (child.font !== undefined && typeof child.text === "string" && child.text.length > 0 && child.iconSize === undefined)
                found.push({ text: child.text, truncated: child.truncated, right: child.mapToItem(button, child.width, 0).x,
                            width: child.width, implicitWidth: child.implicitWidth });
            harnessRoot.texts(button, child, found);
        }
        return found;
    }
    FloatingWindow {
        implicitWidth: 600
        implicitHeight: 100
        Row {
            SecondaryTabButton { id: many; width: 200; buttonText: "All"; buttonIcon: "list"; buttonCount: 1001 }
            SecondaryTabButton { id: long; width: 200; buttonText: "International Infrastructure Disaster Recovery and Compliance Program"; buttonIcon: "folder"; buttonCount: 3 }
            SecondaryTabButton { id: counted; width: 400; buttonText: "Unfinished"; buttonIcon: "list"; buttonCount: 12 }
        }
    }
    TestCase { id: test; when: false }
    Timer {
        interval: 1500
        running: Config.ready
        onTriggered: {
            console.log("TEST many: " + JSON.stringify(harnessRoot.texts(many, many, [])));
            console.log("TEST long: " + JSON.stringify(harnessRoot.texts(long, long, [])));
            console.log("TEST long width: " + JSON.stringify(long.width));
            // As wide as its content with the count at its own width: short only by the count's spare room (the
            // rest of "99+"), measured in this font
            const count = harnessRoot.texts(counted, counted, [])[1];
            counted.width = Math.ceil(counted.implicitWidth - (count.width - count.implicitWidth));
            test.wait(50);
            console.log("TEST counted: " + JSON.stringify(harnessRoot.texts(counted, counted, [])));
            console.log("TEST load ok: true");
            Qt.quit();
        }
    }
}
'''


class TabButtonTest(ShellHarnessTest):
    SHELL = HARNESS

    def run_once(self):
        self.values = {key: json.loads(value) for key, value in self.run_harness().items() if key != 'load ok'}

    def test_a_count_past_99_shows_as_99_plus(self):
        self.assertEqual([part['text'] for part in self.values['many']], ['All', '99+'])

    def test_a_long_title_elides_inside_its_tab(self):
        title, count = self.values['long']
        self.assertTrue(title['truncated'])
        self.assertEqual(count['text'], '3')
        self.assertLessEqual(count['right'], self.values['long width'])

    def test_a_count_leaves_a_short_title_whole(self):
        title, count = self.values['counted']
        self.assertFalse(title['truncated'])
        self.assertEqual(count['text'], '12')


if __name__ == '__main__':
    unittest.main()
