#!/usr/bin/env python3
"""Text changes in isolated, offscreen Quickshell (tests/shell_harness.py).
Opted-in StyledText updates immediately with reduced motion, and the keyboard layout indicator
updates immediately even with motion enabled.
Run with: python3 tests/run.py styled_text_motion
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
    id: harnessRoot
    FloatingWindow {
        implicitWidth: 200
        implicitHeight: 40
        StyledText { id: label; animateChange: true; text: "us" }
    }
    property var seen: []
    // The text changed, and read 50 ms later.
    StepTimer {
        interval: 50
        running: Config.ready
        property int tick: 0
        onFired: {
            tick += 1;
            if (tick === 4) {
                label.text = "es";
            } else if (tick === 5) {
                harnessRoot.seen = [label.text, label.opacity, label.y];
                console.log("TEST seen: " + JSON.stringify(harnessRoot.seen));
                console.log("TEST load ok: true");
                Qt.quit();
            }
        }
    }
}
'''


class StyledTextMotionTest(ShellHarnessTest):
    SHELL = HARNESS
    CONFIG = {'appearance': {'reducedMotion': True}}

    def test_reduced_motion_shows_a_changed_text_at_once(self):
        text, opacity, y = json.loads(self.run_harness()['seen'])
        self.assertEqual(text, 'es')
        self.assertEqual(opacity, 1)
        self.assertEqual(y, 0)


class KeyboardLayoutIndicatorTest(ShellHarnessTest):
    CONFIG = {'appearance': {'reducedMotion': False}}
    SHELL = '''//@ pragma UseQApplication
//@ pragma Env QT_QUICK_CONTROLS_STYLE=Basic
import qs.modules.common
import qs.modules.ii.bar
import qs.services
import QtQuick
import Quickshell

ShellRoot {
    FloatingWindow {
        implicitWidth: 200
        implicitHeight: 40
        HyprlandXkbIndicator { id: indicator }
    }
    Timer {
        interval: 0
        running: Config.ready
        onTriggered: {
            const label = indicator.item.children[0];
            const before = label.text;
            HyprlandXkb.currentLayoutCode = "es";
            console.log("TEST labels: " + JSON.stringify([before, label.text]));
            console.log("TEST load ok: true");
            Qt.quit();
        }
    }
}
'''

    def setUp(self):
        super().setUp()
        (self.config / 'services/HyprlandXkb.qml').write_text('''pragma Singleton
import QtQuick
import Quickshell

Singleton {
    property list<string> layoutCodes: ["us", "es"]
    property string currentLayoutCode: "us"
}
''')

    def test_layout_switch_shows_new_label_without_waiting(self):
        self.assertEqual(json.loads(self.run_harness()['labels']), ['us', 'es'])


if __name__ == '__main__':
    unittest.main()
