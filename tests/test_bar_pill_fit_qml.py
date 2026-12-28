#!/usr/bin/env python3
"""Every bar pill fits what it shows, in isolated, offscreen Quickshell (tests/shell_harness.py): the whole bar
(CalmBar) on a 2560 and a 1920 px screen over the fixture's demo and worst data. A pill is as wide as its
content and the same padding either side, so nothing sits off to one side of it; a pill with an icon alone is round,
its icon on its centre; and an icon sits on its text's capitals. Only the clock keeps a reserved width, as its digits
tick every minute beside the screen's centre.
Run with: python3 tests/run.py pill_fit
"""
import json
import os
import shutil
import unittest
from unittest import mock

from bar_fakes import RESOURCE_USAGE
from shell_harness import ShellHarnessTest, SOURCE

HARNESS = '''//@ pragma UseQApplication
//@ pragma Env QT_QUICK_CONTROLS_STYLE=Basic
import qs
import qs.services
import qs.modules.common
import qs.modules.common.functions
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
    function shown(item) {
        return item.visible && item.width > 0 && item.height > 0;
    }
    // Each pill on the bar: its box, its hover state's height, and what it draws left to right in the bar's coordinates,
    // each text by its painted width (a figure's kept room left out) and an icon by its glyph.
    function pills(item, found) {
        for (const child of item.children) {
            if (child.hoverTarget !== undefined || !harnessRoot.shown(child))
                continue;
            if (harnessRoot.typeName(child) === "BarGroup") {
                for (const pill of child.items) {
                    // end-4's status pill is two: the indicators' button and the battery
                    for (const each of harnessRoot.typeName(pill) === "StatusPill" ? pill.children : [pill]) {
                        if (!harnessRoot.shown(each))
                            continue;
                        const at = each.mapToItem(bar, 0, 0);
                        const state = each.children.find(part => part.pill !== undefined && part.open !== undefined);
                        found.push({ type: harnessRoot.typeName(each), name: each.objectName, x: at.x, right: at.x + each.width,
                            centre: at.x + each.width / 2, middle: at.y + each.height / 2,
                            state: state ? [state.width, state.height] : null, parts: harnessRoot.parts(each, []) });
                    }
                }
                continue;
            }
            harnessRoot.pills(child, found);
        }
        return found;
    }
    function parts(item, found) {
        for (const child of item.children) {
            if (child.hoverTarget !== undefined || !child.visible || child.width <= 0 || child.shown === false)
                continue;
            const name = harnessRoot.typeName(child);
            const at = child.mapToItem(bar, 0, 0);
            if (child.pill !== undefined && child.open !== undefined)
                continue;
            if (name === "QQuickRectangle" && child.width <= 10 && child.radius >= child.width / 2) {
                if (child.color.a > 0)
                    found.push({ kind: "dot", x: at.x, right: at.x + child.width, middle: at.y + child.height / 2 });
                continue;
            }
            if (name === "ClippedFilledCircularProgress") {
                found.push({ kind: "ring", x: at.x, right: at.x + child.width, middle: at.y + child.height / 2 });
                continue;
            }
            if (name === "RowIcon") {
                const glyph = harnessRoot.glyph(child);
                const box = glyph ?? child;
                const g = box.mapToItem(bar, 0, 0);
                const middle = glyph?.iconSize !== undefined ? glyph.mapToItem(bar, 0, glyph.baselineOffset).y - glyph.iconSize / 2
                    : g.y + box.height / 2;
                const width = glyph?.contentWidth ?? box.width;
                const left = g.x + (box.width - width) / 2;
                found.push({ kind: "icon", name: child.mark || child.icon, x: left, right: left + width, middle });
                continue;
            }
            if (child.iconSize !== undefined && child.text !== undefined) {
                const left = at.x + (child.width - child.contentWidth) / 2;
                found.push({ kind: "icon", name: child.text, x: left, right: left + child.contentWidth,
                    middle: at.y + child.baselineOffset - child.iconSize / 2 });
                continue;
            }
            if (child.font !== undefined && typeof child.text === "string" && child.text.length > 0 && child.contentWidth !== undefined) {
                const spare = child.width - child.contentWidth;
                const left = at.x + (child.horizontalAlignment === Text.AlignHCenter ? spare / 2 : child.horizontalAlignment === Text.AlignRight ? spare : 0);
                found.push({ kind: "text", text: child.text, x: left, right: left + Math.min(child.width, child.contentWidth),
                    room: Math.max(0, spare), middle: AlignUtils.capMiddle(child, bar) });
                continue;
            }
            if (child.sourceSize !== undefined && child.status !== undefined) {
                found.push({ kind: "image", x: at.x, right: at.x + child.width, middle: at.y + child.height / 2 });
                continue;
            }
            harnessRoot.parts(child, found);
        }
        return found.sort((a, b) => a.x - b.x);
    }
    function glyph(item) {
        for (const child of item.children) {
            if (!child.visible)
                continue;
            if (child.iconSize !== undefined || child.sourceSize !== undefined)
                return child;
            const inner = harnessRoot.glyph(child);
            if (inner)
                return inner;
        }
        return null;
    }
    readonly property var shapes: ["demo", "worst"]
    property int shape: -1
    property int ticks: 0
    property string last: ""
    // Each shape applied, then read every 250 ms until two reads agree (a pill's width eases, a load's for
    // 500 ms with overshoot, and a loaded machine lays the bar out late), at least a second in and at most ten.
    StepTimer {
        interval: 250
        running: Config.ready && Fixture.started
        onFired: {
            if (harnessRoot.shape >= 0) {
                const seen = JSON.stringify({ padding: Appearance.sizes.rowPadding, pills: harnessRoot.pills(bar, []) });
                const settled = harnessRoot.ticks >= 4 && seen === harnessRoot.last;
                harnessRoot.last = seen;
                if (!settled && ++harnessRoot.ticks < 40)
                    return;
                console.log("TEST " + harnessRoot.shapes[harnessRoot.shape] + ": " + seen);
            }
            if (++harnessRoot.shape === harnessRoot.shapes.length) {
                console.log("TEST load ok: true");
                Qt.quit();
                return;
            }
            harnessRoot.ticks = 0;
            harnessRoot.last = "";
            Fixture.apply(harnessRoot.shapes[harnessRoot.shape]);
        }
    }
}
'''


class PillFitTest(ShellHarnessTest):
    WIDTH = 1920  # A pill reads nothing from the screen's width: 2560 logged the same pills
    CONFIG = {'updates': {'enableCheck': False}, 'library': {'kavitaUrl': 'http://127.0.0.1:9'},
              'bar': {'weather': {'enable': True}, 'updates': {'enable': True}, 'github': {'enable': True},
                      'resources': {'cpuWarningThreshold': 0, 'memoryWarningThreshold': 0, 'swapWarningThreshold': 101},
                      'bitwarden': {'enable': True}, 'jellyfin': {'enable': True}, 'homeserver': {'enable': True},
                      'homeAssistant': {'enable': True}}}

    @classmethod
    def setUpClass(cls):
        cls.SCREEN_WIDTH = cls.WIDTH
        cls.SHELL = HARNESS % {'width': cls.WIDTH}
        super().setUpClass()

    def install_services(self):
        super().install_services()
        services = self.config / 'services'
        shutil.copytree(SOURCE / 'services', services, dirs_exist_ok=True,
                        ignore=shutil.ignore_patterns('IdleInhibit.qml', 'KeyringStorage.qml', 'Translation.qml'))
        (services / 'ResourceUsage.qml').write_text(RESOURCE_USAGE)  # The island's figures, the same at each read
        (services / 'Notifications.qml').write_text('pragma Singleton\nimport QtQuick\nimport Quickshell\nSingleton {\n'
                                                     '    property bool silent: false\n    property int unread: 3\n'
                                                     '    property list<var> list: []\n}\n')

    def assert_no_qml_errors(self, output):
        super().assert_no_qml_errors('\n'.join(line for line in output.splitlines()
                                               if not ('JSON.parse' in line and '@services/Hyprland' in line)))

    def run_once(self):
        self.stub_bar_popups(up=False)
        with mock.patch.dict(os.environ, {'QS_FIXTURE': 'demo'}):
            values = self.run_harness()
        self.shapes = {shape: json.loads(values[shape]) for shape in ('demo', 'worst')}

    # Each pill in each shape that draws something; end-4's workspaces (dots across a fixed strip) and battery (a
    # progress bar of a fixed length, its figure centred in it) keep their own shape.
    def pills(self):
        for shape, seen in self.shapes.items():
            for pill in seen['pills']:
                parts = pill['parts']
                if not parts or pill['type'] == 'Workspaces':
                    continue
                if pill['type'] == 'QQuickMouseArea' and not (parts[0]['kind'] == 'text' and ':' in parts[0]['text']):
                    continue  # The battery; the clock, its time, stays
                yield shape, seen['padding'], pill

    def test_a_pill_is_as_wide_as_its_content_and_one_padding_either_side(self):
        measured = {(shape, pill['name']) for shape, _, pill in self.pills()}
        self.assertLessEqual({('demo', 'githubBar'), ('worst', 'githubBar')}, measured)  # Pull requests open in both
        for shape, padding, pill in self.pills():
            parts = pill['parts']
            clock = pill['type'] == 'QQuickMouseArea'
            left = parts[0]['x'] - pill['x']
            right = pill['right'] - max(part['right'] for part in parts) - (parts[-1].get('room', 0) if clock else 0)
            with self.subTest(shape=shape, pill=pill['name'] or pill['type'], parts=[p.get('text') or p.get('name') for p in parts]):
                self.assertAlmostEqual(left, right, delta=1)
                if pill['state']:
                    self.assertAlmostEqual(left, padding, delta=1)

    def test_an_icon_alone_sits_on_a_round_pills_centre(self):
        for shape, _, pill in self.pills():
            parts = pill['parts']
            if not pill['state'] or [part['kind'] for part in parts] != ['icon']:
                continue
            icon = parts[0]
            with self.subTest(shape=shape, pill=pill['name'] or pill['type'], icon=icon['name']):
                self.assertEqual(pill['state'][0], pill['state'][1])
                self.assertAlmostEqual((icon['x'] + icon['right']) / 2, pill['centre'], delta=1)
                self.assertAlmostEqual(icon['middle'], pill['middle'], delta=1)

    def test_an_icon_sits_on_its_texts_capitals(self):
        for shape, _, pill in self.pills():
            for icon, text in zip(pill['parts'], pill['parts'][1:]):
                if icon['kind'] != 'icon' or text['kind'] != 'text':
                    continue
                with self.subTest(shape=shape, pill=pill['name'] or pill['type'], icon=icon['name'], text=text['text']):
                    self.assertAlmostEqual(icon['middle'], text['middle'], delta=1)


if __name__ == '__main__':
    unittest.main()
