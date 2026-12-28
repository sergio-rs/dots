#!/usr/bin/env python3
"""The dock's app buttons (DockAppButton on DockButton), in isolated, offscreen Quickshell: in the dock's list, a
ListView that gives a delegate only its implicit size, each app keeps its 50 px round plate inside the dock's insets.
When DockButton moved onto PopupButton, whose height comes from its content, an app there was 0 wide and 20 high.
How it looks is by eye.
Run with: python3 tests/run.py dock_buttons
"""
import json
import unittest

from shell_harness import ShellHarnessTest
from test_gallery_qml import APP_SEARCH_STUB

HARNESS = '''//@ pragma UseQApplication
//@ pragma Env QT_QUICK_CONTROLS_STYLE=Basic
import qs.modules.common
import qs.modules.ii.dock
import QtQuick
import Quickshell

ShellRoot {
    QtObject { id: dockList; property Item lastHoveredButton: null; property bool buttonHovered: false }
    FloatingWindow {
        implicitWidth: 300
        implicitHeight: 120
        ListView {
            id: apps
            orientation: ListView.Horizontal
            width: 300
            height: 120
            model: 2
            delegate: DockAppButton {
                appToplevel: ({ appId: "org.kde.dolphin", toplevels: [{ activated: true }] })
                appListRoot: dockList
                altAction: null
                launchAction: null
                topInset: 10
                bottomInset: 10
            }
        }
    }
    Timer {
        interval: 500
        running: Config.ready && ForkConfig.ready
        onTriggered: {
            const app = apps.itemAtIndex(0);
            console.log("TEST size: " + JSON.stringify({ width: app.width, height: app.height }));
            console.log("TEST load ok: true");
            Qt.quit();
        }
    }
}
'''


class DockButtonsTest(ShellHarnessTest):
    SHELL = HARNESS

    def install_services(self):  # The app's icon reads AppSearch, which the harness takes out
        super().install_services()
        (self.config / 'services/AppSearch.qml').write_text(APP_SEARCH_STUB)

    def run_once(self):
        self.size = json.loads(self.run_harness()['size'])

    def test_an_app_in_the_dock_list_keeps_its_round_plate(self):
        self.assertEqual(self.size, {'width': 50, 'height': 70}, 'its 50 plate wide and tall, the 10 insets above and below')


if __name__ == '__main__':
    unittest.main()
