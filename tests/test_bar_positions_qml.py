#!/usr/bin/env python3
"""The bar (CalmBar), in isolated, offscreen Quickshell (tests/shell_harness.py): a 1920 px row with the worst
case's content (QS_FIXTURE=worst: four apps in the tray, CPU past its warning, the updates waiting, twenty-one pull
requests open) and a laptop's
battery. It loads with no QML error; its groups are apart and on the bar, along it and across it; and every pill is
inside its group. A config from when the bar could be vertical (bar.vertical, the Left and Right positions) gets the
same bar.
Run with: python3 tests/run.py bar_positions
"""
import json
import os
import shutil
import unittest
from unittest import mock

from bar_fakes import RESOURCE_USAGE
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
    id: harness
    readonly property Item bar: loader.item
    FloatingWindow {
        implicitWidth: 1920
        implicitHeight: Appearance.sizes.barHeight
        Loader { // As the shell's PanelLoader, once the config is read
            id: loader
            active: Config.ready
            sourceComponent: CalmBar {
                width: 1920
                height: Appearance.sizes.barHeight
            }
        }
    }
    function typeName(item) {
        return String(item).split(/_QML|\\(/)[0];
    }
    // Each shown group, and the pills in it, as [start, end] along the bar and across it, in the bar's coordinates.
    function span(item) {
        const at = item.mapToItem(harness.bar, 0, 0);
        return [[Math.round(at.x), Math.round(at.x + item.width)], [Math.round(at.y), Math.round(at.y + item.height)]];
    }
    function groups(item, found) {
        for (const child of item.children) {
            if (child.hoverTarget !== undefined || !child.visible || child.width <= 0)
                continue;
            if (harness.typeName(child) === "BarGroup") {
                const grid = child.children.find(inner => inner.columns !== undefined);
                found.push({ span: harness.span(child), pills: grid.children.filter(pill => pill.visible && pill.width > 0)
                    .map(pill => [harness.typeName(pill), ...harness.span(pill)]) });
                continue;
            }
            harness.groups(child, found);
        }
        return found;
    }
    property int ticks: 0
    property string last: ""
    // Read every 250 ms until two reads agree (a group fades in and a pill's width eases, and a loaded machine builds
    // the bar late: CI once read it with three groups still to come), no sooner than 2.5 s in and at most ten.
    StepTimer {
        interval: 250
        running: Config.ready && Fixture.started
        onFired: {
            const bar = harness.bar;
            const seen = JSON.stringify({ length: bar.width, thickness: bar.height, groups: harness.groups(bar, []) });
            const settled = harness.ticks >= 9 && seen === harness.last;
            harness.last = seen;
            if (!settled && ++harness.ticks < 40)
                return;
            console.log("TEST bar: " + seen);
            console.log("TEST load ok: true");
            Qt.quit();
        }
    }
}
'''

# A laptop's battery, which makes the status pill its longest: the harness's shell has no system bus to read one from
# (nor has CI), and the bar this test was written for overlapped only on a laptop.
BATTERY_STUB = '''pragma Singleton
import QtQuick
import Quickshell
Singleton {
    property bool available: true
    property real percentage: 0.42
    property int chargeState: 0
    property bool isCharging: false
    property bool isPluggedIn: false
    property bool isLow: false
    property bool isLowAndNotCharging: false
    property bool isCriticalAndNotCharging: false
    property real energyRate: 12
    property real timeToEmpty: 5400
    property real timeToFull: 0
    property real health: 90
}
'''


class BarPositionHarness(ShellHarnessTest):
    SHELL = HARNESS
    SCREEN_WIDTH = 1920
    PLACE = None  # What the config says of the bar's place
    MODE = 'worst'

    @classmethod
    def setUpClass(cls):
        if cls.PLACE is None:
            raise unittest.SkipTest('a place is set by the subclasses')
        cls.CONFIG = {'updates': {'enableCheck': False},
                      'bar': {**cls.PLACE, 'updates': {'enable': True}, 'bitwarden': {'enable': True},
                              'github': {'enable': True},
                              'homeserver': {'enable': True, 'statusUrl': '', 'backrestUrl': ''},
                              'resources': {'cpuWarningThreshold': 0 if cls.MODE == 'worst' else 101}}}
        super().setUpClass()

    def install_services(self):
        super().install_services()
        services = self.config / 'services'
        shutil.copytree(SOURCE / 'services', services, dirs_exist_ok=True,
                        ignore=shutil.ignore_patterns('IdleInhibit.qml', 'KeyringStorage.qml', 'Translation.qml'))
        (services / 'ResourceUsage.qml').write_text(RESOURCE_USAGE)  # The island's figures, the same at each read
        (services / 'TrayService.qml').write_text(TRAY_STUB)
        (services / 'Battery.qml').write_text(BATTERY_STUB)
        for name in ('SysTray.qml', 'SysTrayItem.qml'):
            path = self.config / 'modules/ii/bar' / name
            path.write_text(path.read_text().replace('required property SystemTrayItem', 'required property var'))

    def assert_no_qml_errors(self, output):
        super().assert_no_qml_errors('\n'.join(line for line in output.splitlines()
                                               if not ('JSON.parse' in line and '@services/Hyprland' in line)))

    def run_once(self):
        self.stub_bar_popups()
        with mock.patch.dict(os.environ, {'QS_FIXTURE': self.MODE}):
            self.bar = json.loads(self.run_harness()['bar'])

    def test_the_groups_are_apart_and_on_the_bar(self):
        spans = sorted(group['span'][0] for group in self.bar['groups'])
        self.assertGreaterEqual(len(spans), 6, spans)
        for (_, end), (start, _) in zip(spans, spans[1:]):
            self.assertLessEqual(end, start, spans)
        self.assertGreaterEqual(spans[0][0], 0, spans)
        self.assertLessEqual(spans[-1][1], self.bar['length'], spans)
        for group in self.bar['groups']:
            across = group['span'][1]
            self.assertGreaterEqual(across[0], 0, group)
            self.assertLessEqual(across[1], self.bar['thickness'], group)

    def test_github_and_the_updates_are_on_it_with_the_rest(self):
        pills = [pill[0] for group in self.bar['groups'] for pill in group['pills']]
        self.assertIn('GithubBar', pills)
        self.assertIn('UpdatesBar', pills)

    def test_every_pill_is_inside_its_group(self):
        for group in self.bar['groups']:
            (start, end), (top, bottom) = group['span']
            for name, along, across in group['pills']:
                with self.subTest(pill=name):
                    self.assertGreaterEqual(along[0], start - 1, group)
                    self.assertLessEqual(along[1], end + 1, group)
                    self.assertGreaterEqual(across[0], top - 1, group)
                    self.assertLessEqual(across[1], bottom + 1, group)


class TopBar(BarPositionHarness):
    PLACE = {'bottom': False}


class BarOfAConfigThatSaysLeft(BarPositionHarness):
    # Written by a shell that still had the vertical bar: it gets the horizontal one, whole, and no error
    PLACE = {'vertical': True, 'bottom': False}


if __name__ == '__main__':
    unittest.main()
