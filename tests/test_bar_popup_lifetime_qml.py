#!/usr/bin/env python3
"""Bar popups keep their QML-declared members for as long as they live.

A bar popup (PopupFrame) is a LazyLoader that nothing refers to from JavaScript but its own content's
`root`, and the garbage collector then frees its functions and var properties while the object stays:
on the live shell the content's `root.week()`, `root.gigabytes()` or `root.entries` failed some
seconds after start. Every popup is held in GlobalStates.barPopups, which this loads with the real
PopupFrame (its window cut off: a PanelWindow can't exist offscreen), collects garbage and then
calls the popups' own functions.
Run with: python3 tests/run.py bar_popup_lifetime
"""
import unittest

from shell_harness import ShellHarnessTest

HARNESS = '''//@ pragma UseQApplication
//@ pragma Env QT_QUICK_CONTROLS_STYLE=Basic
import qs
import qs.services
import qs.modules.common
import qs.modules.common.widgets
import qs.modules.ii.bar
import QtQuick
import Quickshell

ShellRoot {
    ResourcesPopup { id: first }
    ResourcesPopup { id: second }
    ClockUser { id: clock; running: true }
    Timer {
        interval: 1500
        running: Config.ready
        onTriggered: {
            gc();
            gc();
            const held = GlobalStates.barPopups ?? [];
            console.log("TEST held: " + JSON.stringify([held.length, held.indexOf(first) >= 0, held.indexOf(second) >= 0]));
            console.log("TEST gigabytes: " + JSON.stringify([first, second].map(popup => popup.gigabytes(1048576))));
            clock.running = false;
            console.log("TEST clock users: " + SpinnerClock.users);
            console.log("TEST load ok: true");
            Qt.quit();
        }
    }
}
'''


class BarPopupLifetimeTest(ShellHarnessTest):
    SHELL = HARNESS
    KEPT_SERVICES = ShellHarnessTest.KEPT_SERVICES + ('ResourceUsage.qml',)

    def setUp(self):
        super().setUp()
        path = self.config / 'modules/ii/bar/PopupFrame.qml'
        path.write_text(path.read_text().split('    component: PanelWindow {')[0] + '    component: Item { readonly property bool hovered: false }\n}\n')

    def test_popups_are_held_and_keep_their_functions(self):
        values = self.run_harness()
        self.assertEqual(values['held'], '[2,true,true]')
        self.assertEqual(values['gigabytes'], '["1.0","1.0"]')
        self.assertEqual(values['clock users'], '0')


if __name__ == '__main__':
    unittest.main()
