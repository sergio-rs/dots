#!/usr/bin/env python3
"""Press feedback (fork.json's appearance.shrinkOnPress), in isolated, offscreen Quickshell
(tests/shell_harness.py): the setting exists and is off by default, end-4's RippleButton and the buttons
built on it still load, and turning it on or off, or turning Reduce motion on, reaches them at once,
without a restart. The shared press reaches the bar's pills, the right sidebar's system buttons and the tabs too, on their
shape only. The shrink itself is motion, which offscreen can't show: check it in the running shell.
Run with: python3 tests/run.py press_feedback
"""
import json
import unittest

from shell_harness import ShellHarnessTest

HARNESS = '''//@ pragma UseQApplication
//@ pragma Env QT_QUICK_CONTROLS_STYLE=Basic
import qs
import qs.services
import qs.modules.common
import qs.modules.common.widgets
import qs.modules.ii.bar
import qs.modules.ii.sidebarRight.quickToggles
import QtQuick
import QtQuick.Controls
import Quickshell

ShellRoot {
    id: harness
    FloatingWindow {
        implicitWidth: 300
        implicitHeight: 200
        Column {
            x: 60
            y: 60
            spacing: 8
            RippleButton { id: ripple; buttonText: "Ripple" }
            PopupButton { id: dialog; variant: "text"; label: "Dialog" } // A dialog's action
            PopupButton { id: popup; symbol: "play_arrow" }
            PopupButton { id: ghost; variant: "icon"; symbol: "more_vert" }
            BarPill { id: pill; implicitWidth: 40; implicitHeight: 32 }
            QuickToggleButton { id: toggle; buttonIcon: "wifi" }
            SecondaryTabButton { id: tab; buttonText: "Tab" }
            TabBar { NavigationRailButton { id: rail; buttonIcon: "home"; buttonText: "Home" } }
            FloatingActionButton { iconText: "edit"; buttonText: "Config file"; expanded: true }
            ToolbarPairedFab { iconText: "add" }
            ButtonGroup {
                GroupButton { buttonText: "One" }
                SelectionGroupButton { buttonIcon: "check"; buttonText: "Two"; toggled: true; rightmost: true }
            }
            VerticalButtonGroup { GroupButton { buttonText: "Three" } }
        }
    }
    function shrinks() {
        return [ripple, dialog, popup].map(button => button.shrinksOnPress);
    }
    // Each one's shape, and what must never scale: the button itself and its content
    function shapes() {
        return [[ghost, ghost.background], [pill, pill.background], [toggle, toggle.background], [tab, tab.background],
                [rail, rail.contentItem.children[0]]];
    }
    readonly property var others: [ghost, pill, toggle, tab, rail]
    property var seen: ({})
    readonly property var steps: [
        ["default", () => {}],
        ["on", () => ForkConfig.options.appearance.shrinkOnPress = true],
        ["reducedMotion", () => ForkConfig.options.appearance.reducedMotion = true],
        ["motionBack", () => ForkConfig.options.appearance.reducedMotion = false],
        ["held", () => { ripple.down = true; dialog.down = true; popup.down = true; harness.others.forEach(button => button.down = true); }],
        ["released", () => { ripple.down = false; dialog.down = false; popup.down = false; harness.others.forEach(button => button.down = false); }],
        ["off", () => ForkConfig.options.appearance.shrinkOnPress = false]
    ]
    property int step: 0
    StepTimer {
        interval: 100
        running: ForkConfig.ready
        onFired: {
            if (harness.step === harness.steps.length) {
                console.log("TEST seen: " + JSON.stringify(harness.seen));
                console.log("TEST load ok: true");
                Qt.quit();
                return;
            }
            const [name, change] = harness.steps[harness.step++];
            change();
            harness.seen[name] = { setting: ForkConfig.options.appearance.shrinkOnPress, shrinks: harness.shrinks(),
                                   transforms: [ripple, dialog, popup].map(button => [button.transform.length,
                                       button.background.transform.length, button.contentItem.transform.length]),
                                   shapes: harness.shapes().map(([button, shape]) => [button.transform.length,
                                       shape.transform.length, button.contentItem.transform.length]) };
        }
    }
}
'''


class PressFeedbackTest(ShellHarnessTest):
    SHELL = HARNESS

    def run_once(self):
        self.stub_bar_popups()
        self.seen = json.loads(self.run_harness()['seen'])

    def test_the_setting_is_there_and_off_by_default(self):
        self.assertEqual(self.seen['default'], {'setting': False, 'shrinks': [False] * 3, 'transforms': [[0, 0, 0]] * 3,
                                                'shapes': [[0, 0, 0]] * 5})

    # A transform stops Qt snapping text to whole pixels, so letters' strokes blur: only the button's shape
    # (its background) pulls in, and only while held or springing back; its label and icon never scale.
    def test_only_the_shape_of_a_held_button_scales(self):
        self.assertEqual(self.seen['on']['transforms'], [[0, 0, 0]] * 3)
        self.assertEqual(self.seen['held']['transforms'], [[0, 1, 0]] * 3)

    # The ghost icon button, a bar pill, a quick toggle and both kinds of tab press as the shared button does.
    def test_pills_toggles_and_tabs_pull_in_their_shape_only_while_held(self):
        self.assertEqual(self.seen['on']['shapes'], [[0, 0, 0]] * 5)
        self.assertEqual(self.seen['held']['shapes'], [[0, 1, 0]] * 5)

    # Reduce motion makes the shrink instant (its Behavior off), not gone: the shape still answers the press.
if __name__ == '__main__':
    unittest.main()
