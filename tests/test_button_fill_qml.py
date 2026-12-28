#!/usr/bin/env python3
"""A button's fill (ButtonFill) in isolated, offscreen Quickshell (tests/shell_harness.py): a change of colour eases
from the one on screen, and with `cut` (a change from the keyboard, as the launcher's selection moving) it is there at
once.
Run with: python3 tests/run.py button_fill
"""
import json
import unittest

from shell_harness import ShellHarnessTest

HARNESS = '''//@ pragma UseQApplication
import qs.modules.common
import qs.modules.common.widgets
import QtQuick
import QtTest
import Quickshell

ShellRoot {
    FloatingWindow {
        implicitWidth: 100
        implicitHeight: 100
        ButtonFill { id: eased; width: 40; height: 40; goal: "#000000" }
        ButtonFill { id: cut; y: 50; width: 40; height: 40; goal: "#000000"; cut: true }
    }
    TestCase { id: test; when: false }
    Timer {
        interval: 100
        running: true
        onTriggered: {
            eased.goal = "#ffffff";
            cut.goal = "#ffffff";
            const easedAtOnce = eased.color.r;
            const cutAtOnce = cut.color.r;
            test.wait(400);
            console.log("TEST load ok: true");
            console.log("TEST fills: " + JSON.stringify({easedAtOnce, cutAtOnce, easedLater: eased.color.r}));
            Qt.quit();
        }
    }
}
'''


class ButtonFillTest(ShellHarnessTest):
    def run_once(self):
        (self.config / 'shell.qml').write_text(HARNESS)
        self.values = self.run_harness()

    def test_a_cut_fill_takes_its_goal_at_once_and_an_eased_one_gets_there(self):
        fills = json.loads(self.values['fills'])
        self.assertLess(fills['easedAtOnce'], 0.5, 'an eased fill starts from the colour on screen')
        self.assertEqual(fills['cutAtOnce'], 1, 'a cut fill is its goal at once')
        self.assertEqual(fills['easedLater'], 1, 'an eased fill reaches its goal')


if __name__ == '__main__':
    unittest.main()
