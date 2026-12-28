#!/usr/bin/env python3
"""The shell harness keeps its offscreen shells off the desktop: they don't get its display; and it fails a shell on a QML
error it logs, but not on the undefined its teardown assigns after the harness's last line. A harness's StepTimer starts
no step inside another, even one whose clicks run the event loop for longer than its interval.
Run with: python3 tests/run.py shell_harness
"""
import json
import os
import unittest
from unittest import mock

from shell_harness import ShellHarnessTest, before_teardown, qml_errors

HARNESS = '''//@ pragma UseQApplication
import QtQuick
import Quickshell

ShellRoot {
    Timer {
        interval: 100
        running: true
        onTriggered: {
            for (const name of ["WAYLAND_DISPLAY", "DISPLAY", "HYPRLAND_INSTANCE_SIGNATURE"])
                console.log("TEST " + name + ": [" + (Quickshell.env(name) ?? "") + "]");
            console.log("TEST load ok: true");
            Qt.quit();
        }
    }
}
'''


class HarnessEnvironmentTest(ShellHarnessTest):
    SHELL = HARNESS

    def test_the_shell_never_sees_the_desktops_display(self):
        desktop = {'WAYLAND_DISPLAY': 'wayland-1', 'DISPLAY': ':0', 'HYPRLAND_INSTANCE_SIGNATURE': 'abc'}
        with mock.patch.dict(os.environ, desktop):
            values = self.run_harness()
        for name in desktop:
            self.assertEqual(values[name], '[]')


# Each step waits (as a click does, the event loop running) six times the clock's interval, and the clock runs while
# fewer than four steps have ended
STEPS = '''//@ pragma UseQApplication
import QtQuick
import QtTest
import Quickshell

ShellRoot {
    id: harness
    property var log: []
    property int ended: 0
    TestCase { id: events; when: false }
    StepTimer {
        interval: 50
        running: harness.ended < 4
        onFired: {
            harness.log.push(["start", Date.now()]);
            events.wait(300);
            harness.ended += 1;
            harness.log.push(["end", Date.now()]);
        }
    }
    Timer {
        interval: 2000
        running: true
        onTriggered: {
            console.log("TEST log: " + JSON.stringify(harness.log));
            console.log("TEST load ok: true");
            Qt.quit();
        }
    }
}
'''


# Another Timer started as a step ends, and again a moment later, before Qt's animation clock ticks: Qt then gives the
# step's Timer the time from before its restart as well, and its next tick comes at once
RESTARTS = '''//@ pragma UseQApplication
import QtQuick
import QtTest
import Quickshell

ShellRoot {
    id: harness
    property var gaps: []
    property real ended: 0
    TestCase { id: events; when: false }
    function startAnother() {
        events.sleep(5);
        other.restart();
    }
    Timer { id: other; interval: 5000 }
    StepTimer {
        interval: 400
        running: true
        onFired: {
            if (harness.ended > 0)
                harness.gaps.push(Date.now() - harness.ended);
            if (harness.gaps.length === 4) {
                console.log("TEST gaps: " + JSON.stringify(harness.gaps));
                console.log("TEST load ok: true");
                return Qt.quit();
            }
            other.restart();
            Qt.callLater(harness.startAnother);
            harness.ended = Date.now();
        }
    }
}
'''


class StepTimerTest(ShellHarnessTest):
    SHELL = STEPS

    def run_once(self):
        self.log = json.loads(self.run_harness()['log'])

    def test_a_step_never_starts_inside_another(self):
        self.assertEqual([kind for kind, _ in self.log], ['start', 'end'] * 4)

    def test_the_next_step_waits_a_whole_interval_from_the_last_ones_end(self):
        gaps = [start - end for (_, end), (_, start) in zip(self.log[1::2], self.log[2::2])]
        self.assertEqual(len(gaps), 3)
        self.assertTrue(all(gap >= 45 for gap in gaps), gaps)  # Qt's timers may come a few ms early


class StepIntervalTest(ShellHarnessTest):
    SHELL = RESTARTS

    def run_once(self):
        self.gaps = json.loads(self.run_harness()['gaps'])

    def test_a_step_waits_its_interval_whatever_else_starts_meanwhile(self):
        self.assertTrue(all(gap >= 395 for gap in self.gaps), self.gaps)


class TimeoutTest(ShellHarnessTest):
    TIMEOUT = 3
    SHELL = '''import QtQuick
import Quickshell
ShellRoot { Component.onCompleted: console.log("TEST waiting: for good") }
'''

    def test_a_harness_that_never_ends_fails_with_what_it_logged(self):
        with self.assertRaisesRegex(AssertionError, 'still running after 3 s(.|\n)*TEST waiting: for good'):
            self.run_harness()


class TeardownTest(unittest.TestCase):
    def test_an_error_after_the_last_test_line_is_the_teardowns(self):
        output = '\n'.join([
            '  WARN scene: @services/Weather.qml[3:5]: Unable to assign [undefined] to QString',
            ' DEBUG qml: TEST load ok: true',
            '  WARN scene: @services/DateTime.qml[26:5]: Unable to assign [undefined] to QString',
        ])
        self.assertEqual(qml_errors(before_teardown(output)),
                         ['  WARN scene: @services/Weather.qml[3:5]: Unable to assign [undefined] to QString'])

    def test_any_other_error_after_the_last_test_line_still_counts(self):
        error = '  WARN scene: @shell.qml[9:5]: ReferenceError: foo is not defined'
        self.assertEqual(qml_errors(before_teardown(' DEBUG qml: TEST load ok: true\n' + error)), [error])

    def test_a_shell_that_logs_no_test_line_is_checked_whole(self):
        output = '  WARN scene: @shell.qml[3:5]: ReferenceError: foo is not defined'
        self.assertEqual(qml_errors(before_teardown(output)), [output])


if __name__ == '__main__':
    unittest.main()
