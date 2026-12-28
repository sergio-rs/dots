#!/usr/bin/env python3
"""Every row of the button table (modules/common/widgets/ButtonVariants.qml), in isolated, offscreen Quickshell
(tests/shell_harness.py): each variant at each size, with and without a label, toggled and disabled, loads without a
QML error (most rows have no caller in the shell, so nothing else loads them), and a held button and bar pill square
off to Material 3's pressed corner (androidx's PressedContainerShape for XSmall and Small: CornerSmall, 8 dp).
Run with: python3 tests/run.py button_variants
"""
import json
import unittest

from shell_harness import ShellHarnessTest

HARNESS = '''//@ pragma UseQApplication
//@ pragma Env QT_QUICK_CONTROLS_STYLE=Basic
import qs
import qs.modules.common
import qs.modules.ii.bar
import qs.modules.common.widgets
import QtQuick
import Quickshell

ShellRoot {
    id: harness
    readonly property var variants: ["filled", "tonal", "outlined", "text", "icon", "destructive"]
    readonly property var sizes: ["xsmall", "small"]
    readonly property var cases: {
        const out = [];
        for (const variant of harness.variants)
            for (const size of harness.sizes)
                for (const [label, toggled, enabled] of [["", false, true], ["Label", false, true], ["", true, true], ["Label", false, false]])
                    out.push({ variant, size, label, toggled, enabled });
        return out;
    }
    FloatingWindow {
        implicitWidth: 900
        implicitHeight: 900
        Flow {
            anchors.fill: parent
            Repeater {
                id: buttons
                model: harness.cases
                PopupButton {
                    required property var modelData
                    variant: modelData.variant
                    size: modelData.size
                    label: modelData.label
                    toggled: modelData.toggled
                    enabled: modelData.enabled
                    symbol: "add"
                }
            }
            BarPill { id: pill; implicitWidth: 30; implicitHeight: 30 }
        }
    }
    function shapes() {
        const out = [];
        for (let i = 0; i < buttons.count; i++) {
            const b = buttons.itemAt(i);
            out.push([b.variant, b.size, b.label, Math.round(b.shape), Math.round(b.height)]);
        }
        out.push(["pill", "", "", Math.round(pill.background.children[0].radius), Math.round(pill.background.children[0].height)]);
        return out;
    }
    property var seen: ({})
    property int step: 0
    StepTimer {
        interval: 400 // Past the press's 155 ms
        running: true
        onFired: {
            if (harness.step === 0) {
                harness.seen.rest = harness.shapes();
                for (let i = 0; i < buttons.count; i++)
                    buttons.itemAt(i).down = true;
                pill.down = true;
            } else if (harness.step === 1) {
                harness.seen.held = harness.shapes();
            } else {
                console.log("TEST seen: " + JSON.stringify(harness.seen));
                console.log("TEST load ok: true");
                Qt.quit();
            }
            harness.step++;
        }
    }
}
'''


class ButtonVariantsTest(ShellHarnessTest):
    SHELL = HARNESS

    def run_once(self):
        self.stub_bar_popups()
        self.seen = json.loads(self.run_harness()['seen'])

    def test_every_variant_and_size_is_round_at_rest(self):
        self.assertEqual(len(self.seen['rest']), 6 * 2 * 4 + 1)
        not_round = [row for row in self.seen['rest'] if row[3] != row[4] // 2]
        self.assertEqual(not_round, [])

    def test_a_held_button_or_pill_squares_off_to_the_small_corner(self):
        not_small = [row for row in self.seen['held'] if row[3] != 8]
        self.assertEqual(not_small, [])


if __name__ == '__main__':
    unittest.main()
