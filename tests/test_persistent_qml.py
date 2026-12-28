#!/usr/bin/env python3
"""The shell's kept state (modules/common/Persistent.qml) in isolated, offscreen Quickshell: what changes as an earlier
change is being written stays, and is what the file ends up with.
Run with: python3 tests/run.py persistent
"""
import json
import unittest

from shell_harness import ShellHarnessTest

HARNESS = '''//@ pragma UseQApplication
import qs.modules.common
import QtQuick
import Quickshell

ShellRoot {
    id: harness
    readonly property var kept: Persistent.states.sidebar.bottomGroup
    property var shown: []
    property bool changed: false
    Timer { // As long as Persistent waits before it writes, and started just after its wait: it fires with the write begun
        id: during
        interval: 100
        onTriggered: harness.kept.tab = 0
    }
    StepTimer {
        interval: 700
        running: Config.ready && Persistent.ready
        onFired: {
            harness.changed = !harness.changed;
            if (harness.changed) {
                harness.kept.tab = 1;
                return during.restart();
            }
            harness.shown.push(harness.kept.tab);
            if (harness.shown.length < 5)
                return;
            console.log("TEST shown: " + JSON.stringify(harness.shown));
            console.log("TEST load ok: true");
            Qt.quit();
        }
    }
}
'''


class PersistentTest(ShellHarnessTest):
    SHELL = HARNESS

    def run_once(self):
        self.shown = json.loads(self.run_harness()['shown'])
        self.files = [json.loads(path.read_text()) for path in self.home.rglob('states.json')]

    def test_a_change_during_a_write_stays(self):
        self.assertEqual(self.shown, [0] * 5)
        self.assertEqual([file['sidebar']['bottomGroup']['tab'] for file in self.files], [0])


if __name__ == '__main__':
    unittest.main()
