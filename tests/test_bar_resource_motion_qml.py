#!/usr/bin/env python3
"""A resource of the bar shown or hidden (the CPU's, when media starts or stops), in isolated,
offscreen Quickshell (tests/shell_harness.py): it starts growing the moment it's shown, and comes
to its whole width, rather than waiting for its row's slide to end first.
Run with: python3 tests/run.py bar_resource_motion
"""
import json
import unittest

from shell_harness import ShellHarnessTest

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
        implicitWidth: 400
        implicitHeight: 40
        Row {
            Resource { id: resource; iconName: "planner_review"; percentage: 0.42; shown: false }
        }
    }
    property var widths: []
    // Hidden, then shown, its width read 200 ms in (of the 500 ms the motion takes) and once it's settled.
    StepTimer {
        interval: 100
        running: Config.ready
        property int tick: 0
        onFired: {
            tick += 1;
            if (tick === 3) {
                harnessRoot.widths.push(resource.implicitWidth);
                resource.shown = true;
            } else if (tick === 5 || tick === 15) {
                harnessRoot.widths.push(resource.implicitWidth);
            } else if (tick > 15) {
                console.log("TEST widths: " + JSON.stringify(harnessRoot.widths));
                console.log("TEST load ok: true");
                Qt.quit();
            }
        }
    }
}
'''


class BarResourceMotionTest(ShellHarnessTest):
    SHELL = HARNESS

    def setUp(self):
        super().setUp()
        self.stub_bar_popups()

    def test_a_shown_resource_grows_from_the_start(self):
        hidden, early, settled = json.loads(self.run_harness()['widths'])
        self.assertEqual(hidden, 0)
        self.assertGreater(settled, 20)
        self.assertGreater(early, 0, 'still 0 px 200 ms after being shown')


if __name__ == '__main__':
    unittest.main()
