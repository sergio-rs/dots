#!/usr/bin/env python3
"""The bar's workspaces with Super held, in isolated, offscreen Quickshell (tests/shell_harness.py): at rest each
occupied workspace shows its app's icon centred in its slot; held, its number takes the slot and the icon goes, so the
two never overlap (end-4's shrank the icon into the slot's corner, past it, over the digit); released, the icons are
back. With no Hyprland offscreen, the monitor is null (workspace 1 shown) and the harness gives HyprlandData's windows.
Run with: python3 tests/run.py workspaces_super
"""
import json
import shutil
import unittest

from shell_harness import ShellHarnessTest, SOURCE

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
    FloatingWindow {
        implicitWidth: 200
        implicitHeight: 40
        Workspaces {
            id: workspaces
            height: 40
            width: implicitWidth
        }
    }
    function walk(item, found) {
        for (const child of item.children) {
            found.push(child);
            harness.walk(child, found);
        }
        return found;
    }
    // Each shown slot's centre, and what shows in it: the number's box and the icon's, in the strip's coordinates
    function state() {
        const all = harness.walk(workspaces, []);
        const box = item => { const p = item.mapToItem(workspaces, 0, 0); return [p.x, p.y, item.width, item.height]; };
        const shown = item => item.visible && item.opacity > 0 && item.parent.visible && item.parent.opacity > 0;
        const numbers = all.filter(item => String(item).startsWith("StyledText") && item.text !== "" && shown(item))
            .map(item => ({ text: item.text, box: box(item) }));
        const icons = all.filter(item => String(item).startsWith("Colorizer") && item.parent instanceof Loader && shown(item))
            .map(item => box(item));
        return { numbers: numbers, icons: icons };
    }
    property var states: ({})
    property int step: 0
    StepTimer {
        interval: 500
        running: Config.ready
        onFired: {
            if (harness.step === 0) {
                // Windows on 1 to 3; 4 is the free one
                HyprlandData.windowList = [1, 2, 3].map(id => ({ workspace: { id: id }, class: "kitty", size: [800, 600] }));
            } else if (harness.step === 1) {
                harness.states.rest = harness.state();
                GlobalStates.superDown = true;
            } else if (harness.step === 2) {
                harness.states.held = harness.state();
                GlobalStates.superDown = false;
            } else {
                harness.states.released = harness.state();
                console.log("TEST button: " + Appearance.sizes.workspaceButtonSize);
                console.log("TEST states: " + JSON.stringify(harness.states));
                console.log("TEST load ok: true");
                Qt.quit();
            }
            harness.step++;
        }
    }
}
'''

HYPRLAND_DATA = ('pragma Singleton\nimport QtQuick\nimport Quickshell\nSingleton {\n'
                 '    property var windowList: []\n    property var monitors: []\n'
                 '    function biggestWindowForWorkspace(id) { return windowList.find(window => window.workspace.id === id) ?? null; }\n'
                 '    function workspaceGroup(monitor, id, size) { return { first: 1, last: size, offset: 0 }; }\n}\n')


def centre(box):
    x, y, width, height = box
    return x + width / 2, y + height / 2


class WorkspacesSuperTest(ShellHarnessTest):
    SHELL = HARNESS
    CONFIG = {'bar': {'workspaces': {'showAppIcons': True, 'alwaysShowNumbers': False},
                      'autoHide': {'showWhenPressingSuper': {'enable': True, 'delay': 100}}}}

    def install_services(self):
        super().install_services()
        shutil.copytree(SOURCE / 'services', self.config / 'services', dirs_exist_ok=True,
                        ignore=shutil.ignore_patterns('IdleInhibit.qml', 'KeyringStorage.qml', 'Translation.qml'))
        (self.config / 'services/HyprlandData.qml').write_text(HYPRLAND_DATA)

    def run_once(self):
        values = self.run_harness()
        self.button = float(values['button'])
        self.states = json.loads(values['states'])

    def assert_centred_in_its_slot(self, box):
        x, y = centre(box)
        slot_centre = (int(x // self.button) + 0.5) * self.button
        self.assertAlmostEqual(x, slot_centre, delta=1, msg=box)

    def test_at_rest_each_occupied_workspace_shows_its_icon_centred(self):
        rest = self.states['rest']
        self.assertEqual(len(rest['icons']), 3)
        self.assertEqual(rest['numbers'], [])
        for box in rest['icons']:
            self.assert_centred_in_its_slot(box)

    def test_held_the_numbers_take_the_slots_and_the_icons_go(self):
        held = self.states['held']
        self.assertEqual([number['text'] for number in held['numbers']], ['1', '2', '3', '4'])
        for number in held['numbers']:
            self.assert_centred_in_its_slot(number['box'])
        self.assertEqual(held['icons'], [])  # So none can overlap a number

    def test_released_the_icons_are_back(self):
        self.assertEqual(self.states['released'], self.states['rest'])


if __name__ == '__main__':
    unittest.main()
