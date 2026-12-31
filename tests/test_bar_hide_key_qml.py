#!/usr/bin/env python3
"""What Super+Shift+B does to the bar: it hides until the pointer reaches its edge, or stays shown, and a bar that was
closed (the `bar` IPC) comes back, as it has no edge to come back from. On the real Bar with its windows cut off: a
PanelWindow can't exist offscreen, so the hiding itself is seen in the running shell.
Run with: python3 tests/run.py bar_hide_key
"""
import unittest

from shell_harness import ShellHarnessTest

HARNESS = '''//@ pragma UseQApplication
//@ pragma Env QT_QUICK_CONTROLS_STYLE=Basic
import qs
import qs.modules.common
import qs.modules.ii.bar
import QtQuick
import Quickshell

ShellRoot {
    id: root
    Bar { id: bar }
    function now() {
        return [GlobalStates.barOpen, Config.options.bar.autoHide.enable];
    }
    Timer {
        interval: 100
        running: Config.ready
        onTriggered: {
            const seen = [root.now()];
            const press = () => { bar.toggleAutoHide(); seen.push(root.now()); };
            press();
            press();
            GlobalStates.barOpen = false;
            press();
            press();
            console.log("TEST seen: " + JSON.stringify(seen));
            console.log("TEST load ok: true");
            Qt.quit();
        }
    }
}
'''


class BarHideKeyTest(ShellHarnessTest):
    SHELL = HARNESS

    def setUp(self):
        super().setUp()
        path = self.config / 'modules/ii/bar/Bar.qml'
        before, rest = path.read_text().split('    Variants {')
        path.write_text(before + '    IpcHandler {' + rest.split('    IpcHandler {')[1])

    def test_it_hides_and_shows_and_brings_a_closed_bar_back(self):
        self.assertEqual(self.run_harness()['seen'], '[[true,false],[true,true],[true,false],[true,false],[true,true]]')


if __name__ == '__main__':
    unittest.main()
