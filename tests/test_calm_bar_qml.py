#!/usr/bin/env python3
"""The bar's content (CalmBar), in isolated, offscreen Quickshell (tests/shell_harness.py), on a 2560 and a
1920 px screen and with end-4's Float corners. It loads with no QML error; its groups are apart and on the
screen, its background follows the corner style (Hug,
Float); and CPU past its warning, which the island tells, neither moves nor adds a group. On a 1920 px screen with
the worst case (QS_FIXTURE=worst: every resource and the updates past their warning,
twenty-one pull requests open, four apps in the tray, a 12-hour clock), the groups still don't run into each other.
Run with: python3 tests/run.py calm_bar
"""
import json
import os
import shutil
import subprocess
import sys
import time
import unittest
from pathlib import Path
from unittest import mock

from bar_fakes import RESOURCE_USAGE, private_bus
from shell_harness import ShellHarnessTest, SOURCE
from test_bar_regroup_qml import TRAY_STUB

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
        implicitWidth: %(width)d
        implicitHeight: Appearance.sizes.barHeight
        CalmBar {
            id: bar
            width: %(width)d
            height: Appearance.sizes.barHeight
        }
    }
    function typeName(item) {
        return String(item).split(/_QML|\\(/)[0];
    }
    // Each group shown on the bar, in the bar's coordinates, not counting popups (their own windows).
    function groups(item, found) {
        for (const child of item.children) {
            if (child.hoverTarget !== undefined || !child.visible || child.width <= 0)
                continue;
            if (harnessRoot.typeName(child) === "BarGroup") {
                const at = child.mapToItem(bar, 0, 0);
                found.push([Math.round(at.x), Math.round(at.x + child.width)]);
                continue;
            }
            harnessRoot.groups(child, found);
        }
        return found;
    }
    function find(item, name) { // The first shown item of a type, or with an objectName
        for (const child of item.children) {
            if (child.hoverTarget !== undefined || !child.visible)
                continue;
            if (harnessRoot.typeName(child) === name || child.objectName === name)
                return child;
            const inner = harnessRoot.find(child, name);
            if (inner)
                return inner;
        }
        return null;
    }
    function record() {
        const background = harnessRoot.find(bar, "barBackground");
        return { groups: harnessRoot.groups(bar, []),
            background: background ? { x: background.x, y: background.y, width: background.width, radius: background.radius } : null };
    }
    readonly property var steps: ["quiet", "hot"]
    property int step: -1
    StepTimer {
        interval: 1500
        running: Config.ready
        onFired: {
            if (harnessRoot.step >= 0) {
                const name = harnessRoot.steps[harnessRoot.step];
                console.log("TEST " + name + ": " + JSON.stringify(harnessRoot.record()));
            }
            harnessRoot.step += 1;
            if (harnessRoot.step === harnessRoot.steps.length) {
                console.log("TEST load ok: true");
                Qt.quit();
                return;
            }
            if (harnessRoot.steps[harnessRoot.step] === "hot")
                Config.options.bar.resources.cpuWarningThreshold = 0;
        }
    }
}
'''


class CalmBarHarness(ShellHarnessTest):
    WIDTH = None
    FLOAT = False
    # The updates off: they read this machine's own pacman, and in the calm bar they'd come and go with it.
    CONFIG = {'bar': {'updates': {'enable': False}, 'bitwarden': {'enable': True},
                      'resources': {'cpuWarningThreshold': 101}}}

    @classmethod
    def setUpClass(cls):
        if cls.WIDTH is None:
            raise unittest.SkipTest('a width is set by the subclasses')
        cls.SCREEN_WIDTH = cls.WIDTH
        cls.SHELL = HARNESS % {'width': cls.WIDTH}
        if cls.FLOAT:
            cls.CONFIG = json.loads(json.dumps(cls.CONFIG))
            cls.CONFIG['bar']['cornerStyle'] = 1
        super().setUpClass()

    def install_services(self):
        super().install_services()
        services = self.config / 'services'
        shutil.copytree(SOURCE / 'services', services, dirs_exist_ok=True,
                        ignore=shutil.ignore_patterns('IdleInhibit.qml', 'KeyringStorage.qml', 'Translation.qml'))
        (services / 'ResourceUsage.qml').write_text(RESOURCE_USAGE)  # The island's figures, the same at each read
        (services / 'Notifications.qml').write_text('pragma Singleton\nimport QtQuick\nimport Quickshell\nSingleton {\n'
                                                     '    property bool silent: false\n    property int unread: 0\n'
                                                     '    property list<var> list: []\n}\n')

    def assert_no_qml_errors(self, output):
        super().assert_no_qml_errors('\n'.join(line for line in output.splitlines()
                                               if not ('JSON.parse' in line and '@services/Hyprland' in line)))

    def run_once(self):
        self.stub_bar_popups()
        values = self.run_harness()
        self.steps = {name: json.loads(values[name]) for name in ('quiet', 'hot')}

    def assert_apart(self, spans):
        spans = sorted(spans)
        self.assertGreaterEqual(len(spans), 3, spans)
        for (_, right), (left, _) in zip(spans, spans[1:]):
            self.assertLessEqual(right, left, spans)
        self.assertGreaterEqual(spans[0][0], 0, spans)
        self.assertLessEqual(spans[-1][1], self.WIDTH, spans)


class CalmBarTest(CalmBarHarness):
    def test_groups_are_apart_and_on_the_screen(self):
        for name in ('quiet', 'hot'):
            with self.subTest(step=name):
                self.assert_apart(self.steps[name]['groups'])

    def test_the_background_follows_the_corner_style(self):
        gap, radius = (5, 16) if self.FLOAT else (0, 0)  # Appearance's hyprlandGapsOut and Tokens.shape.large
        background = self.steps['quiet']['background']
        self.assertEqual((background['x'], background['y'], background['radius']), (gap, gap, radius))
        self.assertEqual(background['width'], self.WIDTH - 2 * gap)

    def test_a_warning_moves_and_adds_no_group(self):  # The island tells it: tests/test_live_island_qml.py
        self.assertEqual(self.steps['hot']['groups'], self.steps['quiet']['groups'])


class CalmBarNarrow(CalmBarTest):
    WIDTH = 1920


class CalmBarFloat(CalmBarHarness):
    """end-4's Float corners, which the bar's background follows as end-4's bar's does, its groups still apart and on
    the screen inside it."""
    WIDTH = 2560
    FLOAT = True
    test_groups_are_apart_and_on_the_screen = CalmBarTest.test_groups_are_apart_and_on_the_screen
    test_the_background_follows_the_corner_style = CalmBarTest.test_the_background_follows_the_corner_style


class CalmBarWorstAt1920(CalmBarHarness):
    """The narrowest screen the bar is used on (the laptop's 1920) with the most it can hold at once."""
    WIDTH = 1920
    CONFIG = {'time': {'format': 'hh:mm AP'}, 'updates': {'enableCheck': False},
              'bar': {'updates': {'enable': True}, 'bitwarden': {'enable': True}, 'github': {'enable': True},
                      'homeserver': {'enable': True, 'statusUrl': '', 'backrestUrl': ''},
                      'resources': {'alwaysShowSwap': True, 'alwaysShowCpu': True}}}

    def install_services(self):
        super().install_services()
        (self.config / 'services/TrayService.qml').write_text(TRAY_STUB)
        for name in ('SysTray.qml', 'SysTrayItem.qml'):
            path = self.config / 'modules/ii/bar' / name
            path.write_text(path.read_text().replace('required property SystemTrayItem', 'required property var'))

    def run_once(self):
        try:
            import dbus  # noqa: F401
            import gi  # noqa: F401
        except ImportError:
            self.skipTest('python-dbus and PyGObject are required for the fake player')
        self.enterContext(mock.patch.dict(os.environ, {'QS_FIXTURE': 'worst'}))
        # A bus of its own for the fake player (its long title, no art), as tests/test_music_player_qml.py has.
        bus, address = private_bus(self.scratch)
        self.addCleanup(bus.kill)
        self.enterContext(mock.patch.dict(os.environ, {'DBUS_SESSION_BUS_ADDRESS': address}))
        time.sleep(0.5)
        player = subprocess.Popen([sys.executable, str(Path(__file__).parent / 'fake_mpris.py'), ''])
        self.addCleanup(player.kill)
        time.sleep(1.5)
        self.stub_bar_popups()
        values = self.run_harness()
        self.steps = {name: json.loads(values[name]) for name in ('quiet', 'hot')}

    def test_groups_are_apart_and_on_the_screen(self):
        for name in ('quiet', 'hot'):
            with self.subTest(step=name):
                self.assert_apart(self.steps[name]['groups'])


if __name__ == '__main__':
    unittest.main()
