#!/usr/bin/env python3
"""A floating toolbar's tabs and its paired FAB, in isolated, offscreen Quickshell (tests/shell_harness.py), as the
region selector uses them: a ToolbarTabBar whose index is bound to a setting its own change writes back follows the binding, a click and
its wheel's steps, and a ToolbarPairedFab with its shadow loads without the shadow failing to
anchor to the button. The region selector's binding loop on the tabs' index showed only in the running shell.
Run with: python3 tests/run.py toolbar_warnings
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
import Quickshell

ShellRoot {
    id: harness
    property int mode: 1
    FloatingWindow {
        implicitWidth: 400
        implicitHeight: 200
        Row {
            ToolbarTabBar {
                id: tabs
                tabButtonList: [{ "icon": "activity_zone", "name": "Rect" }, { "icon": "gesture", "name": "Circle" }]
                currentIndex: harness.mode === 0 ? 0 : 1
                onCurrentIndexChanged: harness.mode = currentIndex
            }
            ToolbarPairedFab { iconText: "check" }
        }
    }
    Timer {
        interval: 300
        running: Config.ready
        onTriggered: {
            const loaded = { index: tabs.currentIndex, mode: harness.mode };
            tabs.setCurrentIndex(0);
            const clicked = { index: tabs.currentIndex, mode: harness.mode };
            tabs.incrementCurrentIndex();
            tabs.incrementCurrentIndex(); // Past the last stays on it
            console.log("TEST tabs: " + JSON.stringify({ loaded, clicked, end: tabs.currentIndex }));
            console.log("TEST load ok: true");
            Qt.quit();
        }
    }
}
'''


class ToolbarWarningsTest(ShellHarnessTest):
    SHELL = HARNESS

    def run_once(self):
        values = self.run_harness()
        self.tabs = json.loads(values['tabs'])

    def test_the_tabs_follow_their_binding_and_a_click(self):
        self.assertEqual(self.tabs['loaded'], {'index': 1, 'mode': 1})
        self.assertEqual(self.tabs['clicked'], {'index': 0, 'mode': 0})
        self.assertEqual(self.tabs['end'], 1)


if __name__ == '__main__':
    unittest.main()
