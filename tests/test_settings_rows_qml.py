#!/usr/bin/env python3
"""The settings app's sections (modules/common/widgets/ContentSection.qml, SettingsGroup.qml) in isolated, offscreen
Quickshell, against a Pixel settings page (Pixel 10a, docs/design-system/pixel-reference.md): each row in a container
of its own, 2 apart, the group's ends rounded 20 and the corners between rows 4; a switch row is its whole container,
the list item at the desktop's compact density (48 tall), with the 52 by 32 switch; a subsection among the rows ends
the group above it and starts its own.
Run with: python3 tests/run.py settings_rows
"""
import json
import unittest

from shell_harness import ShellHarnessTest

HARNESS = '''//@ pragma UseQApplication
//@ pragma Env QT_QUICK_CONTROLS_STYLE=Basic
import qs.modules.common
import qs.modules.common.widgets
import QtQuick
import QtQuick.Layouts
import Quickshell

ShellRoot {
    id: harness

    // The containers a section drew, top to bottom, in the window's coordinates
    function containers(item, found) {
        for (const child of item.children) {
            if (child.visible && child.topRadius !== undefined && child.modelData !== undefined) {
                const at = child.mapToItem(page, 0, 0);
                found.push({ y: Math.round(at.y), x: Math.round(at.x), width: Math.round(child.width),
                    height: Math.round(child.height), top: child.topLeftRadius, bottom: child.bottomLeftRadius });
            }
            harness.containers(child, found);
        }
        return found.sort((a, b) => a.y - b.y);
    }
    function box(item) {
        const at = item.mapToItem(page, 0, 0);
        return { x: Math.round(at.x), y: Math.round(at.y), width: Math.round(item.width), height: Math.round(item.height) };
    }

    FloatingWindow {
        implicitWidth: 600
        implicitHeight: 800
        ColumnLayout {
            id: page
            width: 600
            ContentSection {
                id: section
                title: "Display"
                ConfigSwitch { id: first; text: "Adaptive brightness" }
                ConfigSwitch { id: second; text: "Dark theme" }
                ConfigSpinBox { id: number; text: "Screen timeout"; value: 2 }
                ConfigSwitch { text: "Hidden"; visible: false } // Takes no container, and leaves the group's end to the row above
                ContentSubsection {
                    id: subsection
                    title: "Lock display"
                    ConfigSwitch { id: inSubsection; text: "Always-on display" }
                }
                ConfigSwitch { id: after; text: "Tap to wake" }
            }
        }
    }

    Timer {
        interval: 600
        running: Config.ready && ForkConfig.ready
        onTriggered: {
            const switchOf = row => row.contentItem.children.find(item => item.indicator !== undefined);
            console.log("TEST rows: " + JSON.stringify({
                containers: harness.containers(section, []),
                first: harness.box(first), number: harness.box(number), inSubsection: harness.box(inSubsection),
                switch: harness.box(switchOf(first))
            }));
            console.log("TEST load ok: true");
            Qt.quit();
        }
    }
}
'''


class SettingsRowsTest(ShellHarnessTest):
    SHELL = HARNESS

    def run_once(self):
        self.rows = json.loads(self.run_harness()['rows'])
        self.containers = self.rows['containers']

    def test_each_row_has_a_container_of_its_own_two_apart(self):
        # The section's three rows, the subsection's one, and the row after it
        self.assertEqual(len(self.containers), 5, self.containers)
        top = self.containers[:3]
        for upper, lower in zip(top, top[1:]):
            self.assertEqual(lower['y'] - (upper['y'] + upper['height']), 2, top)
        self.assertEqual({c['width'] for c in self.containers}, {600})

    def test_the_groups_ends_are_round_and_the_rows_between_them_are_not(self):
        corners = [(c['top'], c['bottom']) for c in self.containers]
        # Display's group of three, then the subsection's group of one, then the row after it, a group of one
        self.assertEqual(corners, [(20, 4), (4, 4), (4, 20), (20, 20), (20, 20)])

    def test_a_subsection_sets_its_group_apart(self):
        _, _, number, in_subsection, after = self.containers
        self.assertGreater(in_subsection['y'] - (number['y'] + number['height']), 2 + 12)  # its heading between
        self.assertEqual(after['y'] - (in_subsection['y'] + in_subsection['height']), 12)

    def test_a_switch_row_is_its_container_at_list_height(self):
        self.assertEqual(self.rows['first'], {k: self.containers[0][k] for k in ('x', 'y', 'width', 'height')})
        self.assertEqual(self.rows['first']['height'], 48)
        self.assertEqual(self.rows['inSubsection']['width'], 600)

    def test_the_switch_is_the_pixels_and_sits_16_in(self):
        switch = self.rows['switch']
        self.assertEqual((switch['width'], switch['height']), (52, 32))
        self.assertEqual(600 - (switch['x'] + switch['width']), 16)

    def test_other_rows_sit_16_and_8_inside_their_container(self):
        number, container = self.rows['number'], self.containers[2]
        self.assertEqual(number['x'] - container['x'], 16)
        self.assertEqual(number['y'] - container['y'], 8)


if __name__ == '__main__':
    unittest.main()
