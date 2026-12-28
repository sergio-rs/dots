#!/usr/bin/env python3
"""A bar card's rows (modules/ii/bar/PopupRow.qml in a PopupSection) in isolated, offscreen Quickshell, against the
Pixel's list item: its 16 px title and 14 px summary (Settings on a Pixel 10a, docs/design-system/pixel-reference.md),
at the desktop's compact density, two 4 px steps under the phone's 56 and 72 dp rows: 48 for one line, 64 for two. A row outside a
segmented group (a plain list) keeps the shell's denser row.
Run with: python3 tests/run.py popup_row_metrics
"""
import json
import unittest

from shell_harness import ShellHarnessTest

HARNESS = '''//@ pragma UseQApplication
//@ pragma Env QT_QUICK_CONTROLS_STYLE=Basic
import qs.modules.common
import qs.modules.ii.bar
import QtQuick
import Quickshell

ShellRoot {
    id: harness

    function textOf(item, text) {
        if (item.text === text && item.font !== undefined && item.iconSize === undefined)
            return item;
        for (const child of item.children) {
            const found = harness.textOf(child, text);
            if (found)
                return found;
        }
        return null;
    }
    function measure(row) {
        return {
            height: Math.round(row.implicitHeight),
            title: harness.textOf(row, row.label).font.pixelSize,
            summary: row.subtitle.length > 0 ? harness.textOf(row, row.subtitle).font.pixelSize : null
        };
    }

    PopupSection {
        label: "Card"
        PopupRow { id: oneLine; icon: "wifi"; label: "Network and Internet" }
        PopupRow { id: twoLine; icon: "wifi"; label: "Network and Internet"; subtitle: "Mobile, Wi-Fi, hotspot" }
    }
    PopupSection {
        segmented: false
        PopupRow { id: plainRow; icon: "wifi"; label: "Network and Internet"; subtitle: "Mobile, Wi-Fi, hotspot" }
    }

    Timer {
        interval: 300
        running: Config.ready && ForkConfig.ready
        onTriggered: {
            console.log("TEST rows: " + JSON.stringify({
                oneLine: harness.measure(oneLine), twoLine: harness.measure(twoLine), plain: harness.measure(plainRow)
            }));
            console.log("TEST load ok: true");
            Qt.quit();
        }
    }
}
'''


class PopupRowMetricsTest(ShellHarnessTest):
    SHELL = HARNESS

    def run_once(self):
        self.rows = json.loads(self.run_harness()['rows'])

    def test_a_cards_rows_are_the_pixels_list_items(self):
        self.assertEqual(self.rows['oneLine'], {'height': 48, 'title': 16, 'summary': None})
        self.assertEqual(self.rows['twoLine'], {'height': 64, 'title': 16, 'summary': 14})

    def test_a_row_outside_a_group_stays_dense(self):
        plain = self.rows['plain']
        self.assertLess(plain['height'], 64)
        self.assertLess(plain['title'], 16)


if __name__ == '__main__':
    unittest.main()
