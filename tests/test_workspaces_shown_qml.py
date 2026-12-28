#!/usr/bin/env python3
"""The bar's workspaces in isolated, offscreen Quickshell (tests/shell_harness.py): this monitor's first three,
those with windows and the one it shows, and an empty one at the end once the last is taken; and each by its number on this monitor, the second one's 11 a 1. With no Hyprland offscreen, a stand-in hyprctl says nothing is open,
and the harness gives the monitor and HyprlandData's windows and monitors; which monitor has which workspaces is read
from the file hypr/custom/workspaces.lua writes. The overview's grid numbers them the same.
Run with: python3 tests/run.py workspaces_shown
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
import qs.modules.common.models
import QtQuick
import Quickshell

ShellRoot {
    id: harness
    FloatingWindow {
        implicitWidth: 100
        implicitHeight: 40
    }
    // This monitor (the bar's), as Quickshell's HyprlandMonitor gives it: its id and the workspace it shows
    QtObject {
        id: screen
        readonly property int id: 1
        property string name: "SECOND"
        property var activeWorkspace: ({ id: 1 })
    }
    WorkspaceModel {
        id: model
        monitor: screen
    }
    // Each case: the workspaces with a window on them, the one this monitor shows, and what HyprlandData says each
    // monitor shows (the laptop's is monitor 2; this one's own entry there can lag the live one)
    readonly property var cases: ({
        "nothing open": [[], 1, []],
        "on the first": [[1], 1, []],
        "one between": [[2], 1, []],
        "empty below the used ones": [[1, 2, 5], 3, []],
        "the next group": [[12], 1, []],
        "on the last, empty": [[2], 3, []],
        "on the last, a window there": [[2, 3], 3, []],
        "the last taken, on the first": [[1, 3], 1, []],
        "on the free one": [[2, 3], 4, []],
        "past the free one": [[2], 5, []],
        "another screen's": [[2], 2, [[2, 4]]],
        "a named one": [[2], -1337, []],
        "this monitor's entry lagging": [[2], 2, [[1, 3], [2, 1]]] })
    // The same with each monitor's workspaces its own, and the monitor whose bar it is
    readonly property var ownCases: ({
        "the second's own": ["SECOND", [1, 2, 11, 13], 11, [[2, 1]]],
        "the first's own": ["FIRST", [1, 2, 11, 13], 2, [[2, 11]]],
        "the first's last": ["FIRST", [10, 11], 10, []],
        "the first's eleventh": ["FIRST", [1, 11, 21], 21, []] })
    property var read
    function set(name, windows, active, monitors) {
        HyprlandData.windowList = windows.map(id => ({ workspace: { id: id }, size: [800, 600] }));
        HyprlandData.monitors = monitors.map(([id, workspace]) => ({ id: id, activeWorkspace: { id: workspace } }));
        screen.name = name;
        screen.activeWorkspace = { id: active };
    }
    Timer {
        interval: 500
        running: Config.ready
        onTriggered: {
            const shown = {};
            harness.read = HyprlandData.workspaceScreens;
            HyprlandData.workspaceScreens = [];
            for (const name in harness.cases) {
                const [windows, active, monitors] = harness.cases[name];
                harness.set("SECOND", windows, active, monitors);
                shown[name] = model.shownIds.map(id => id);
            }
            HyprlandData.workspaceScreens = harness.read;
            for (const name in harness.ownCases) {
                harness.set(...harness.ownCases[name]);
                shown[name] = [model.shownIds.map(id => id), model.shownIds.map((id, index) => model.getNumberAt(index))];
            }
            Config.options.bar.workspaces.shown = 4; // Fours of its own: 11 to 14, 15 to 18, 19 and 20
            harness.set("SECOND", [11, 15, 19, 21], 16, []);
            shown["fours"] = [model.shownIds.map(id => id), model.shownIds.map((id, index) => model.getNumberAt(index))];
            harness.set("SECOND", [19, 20, 21], 20, []);
            shown["the last fours"] = model.shownIds.map(id => id);
            console.log("TEST shown: " + JSON.stringify(shown));
            console.log("TEST load ok: true");
            Qt.quit();
        }
    }
}
'''

OVERVIEW = '''//@ pragma UseQApplication
//@ pragma Env QT_QUICK_CONTROLS_STYLE=Basic
import qs
import qs.services
import qs.modules.common
import qs.modules.ii.overview
import QtQuick
import Quickshell

ShellRoot {
    id: harness
    FloatingWindow {
        implicitWidth: 1200
        implicitHeight: 500
        OverviewWidget {
            id: grid
            screen: null
            monitor: ({ id: 1, name: "SECOND", width: 1920, height: 1080, scale: 1, activeWorkspace: { id: 12 } })
            monitorData: ({ id: 1, transform: 0, reserved: [0, 0, 0, 0] })
        }
    }
    function cells(item) { // Each one's text and the workspace a click goes to
        if (item.workspaceValue !== undefined)
            return item.enabled ? [[[...item.children].find(child => child.text !== undefined).text, item.workspaceValue]] : [];
        return [...item.children].reduce((found, child) => found.concat(harness.cells(child)), []);
    }
    function named(item, name) {
        return item.Accessible.name === name ? item : [...item.children].map(child => harness.named(child, name)).find(found => found) ?? null;
    }
    function buttons(item) { // What a screen reader is told of what a click acts on
        return (item.Accessible.role === Accessible.Button && item.visible && item.width > 0 ? [item.Accessible.name] : []).concat(...[...item.children].map(harness.buttons));
    }
    Timer {
        interval: 500
        running: Config.ready
        onTriggered: {
            const seen = { own: harness.cells(grid) };
            HyprlandData.monitors = [Object.assign({ id: 1, x: 0, y: 0, width: 1920, height: 1080, scale: 1 }, grid.monitorData)];
            grid.windowByAddress = {
                "0xa": { address: "0xa", title: "Notes", class: "org.example.Notes", workspace: { id: 11 }, monitor: 1, at: [0, 0], size: [900, 900] },
                "0xb": { address: "0xb", title: "~", class: "kitty", workspace: { id: 13 }, monitor: 1, at: [0, 0], size: [900, 900] }
            };
            grid.toplevels = { values: ["a", "b"].map(address => ({ HyprlandToplevel: { address: address } })) };
            seen.buttons = harness.buttons(grid);
            const pressed = name => {
                GlobalStates.overviewOpen = true;
                harness.named(grid, name).Accessible.pressAction();
                return !GlobalStates.overviewOpen;
            };
            seen.pressed = [pressed("Workspace, 2"), pressed("~, kitty, Workspace, 3")];
            grid.toplevels = { values: [] };
            grid.monitor = Object.assign({}, grid.monitor, { name: "FIRST", activeWorkspace: { id: 2 } });
            seen.first = harness.cells(grid);
            Config.options.overview.rows = 3; // Fifteen, more than a screen has
            grid.monitor = Object.assign({}, grid.monitor, { name: "SECOND", activeWorkspace: { id: 12 } });
            seen.larger = harness.cells(grid);
            console.log("TEST cells: " + JSON.stringify(seen));
            console.log("TEST load ok: true");
            Qt.quit();
        }
    }
}
'''

BAR = '''//@ pragma UseQApplication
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
        implicitWidth: 400
        implicitHeight: 40
        Workspaces {
            id: bar
            monitor: ({ id: 1, name: "SECOND", activeWorkspace: { id: 13 } })
        }
    }
    Timer {
        interval: 500
        running: Config.ready
        onTriggered: {
            const said = { second: bar.Accessible.name };
            bar.monitor = { id: 2, name: "FIRST", activeWorkspace: { id: 3 } };
            said.first = bar.Accessible.name;
            console.log("TEST said: " + JSON.stringify(said));
            console.log("TEST load ok: true");
            Qt.quit();
        }
    }
}
'''


class TwoScreens(ShellHarnessTest):
    def install_services(self):
        super().install_services()
        shutil.copytree(SOURCE / 'services', self.config / 'services', dirs_exist_ok=True,
                        ignore=shutil.ignore_patterns('IdleInhibit.qml', 'KeyringStorage.qml', 'Translation.qml'))
        hyprctl = self.home / 'bin/hyprctl'
        hyprctl.parent.mkdir()
        hyprctl.write_text('#!/bin/sh\necho "[]"\n')
        hyprctl.chmod(0o755)
        session = self.runtime_dir() / 'hypr' / self.home.name
        session.mkdir(parents=True)
        (session / 'workspace-screens').write_text('on\t1\t10\tFIRST\tPanel\non\t11\t20\tSECOND\tBig one\naway\t3\t1\tGone\n')
        self.COMMAND_PREFIX = ('env', f'PATH={hyprctl.parent}:/usr/local/bin:/usr/bin:/bin', f'HYPRLAND_INSTANCE_SIGNATURE={self.home.name}')

    def given_monitor(self, name, asked):
        """The widget's monitor is the harness's to give, as offscreen there is none."""
        widget = self.config / 'modules/ii' / name
        asked = f'readonly property HyprlandMonitor monitor: {asked}'
        text = widget.read_text()
        self.assertIn(asked, text)
        widget.unlink()  # The checkout's own may be linked here
        widget.write_text(text.replace(asked, 'property var monitor'))


class WorkspacesShownTest(TwoScreens):
    SHELL = HARNESS

    def run_once(self):
        self.shown = json.loads(self.run_harness()['shown'])

    def test_the_first_three_always_show(self):
        self.assertEqual(self.shown['nothing open'], [1, 2, 3])
        self.assertEqual(self.shown['on the first'], [1, 2, 3])
        self.assertEqual(self.shown['one between'], [1, 2, 3])

    def test_one_with_windows_past_them_shows_and_a_gap_stays_out(self):
        self.assertEqual(self.shown['empty below the used ones'], [1, 2, 3, 5, 6])

    def test_an_empty_one_follows_the_last_once_it_has_windows(self):
        self.assertEqual(self.shown['the last taken, on the first'], [1, 2, 3, 4])
        self.assertEqual(self.shown['on the last, a window there'], [1, 2, 3, 4])

    def test_moving_to_an_empty_last_one_adds_nothing(self):
        self.assertEqual(self.shown['on the last, empty'], [1, 2, 3])
        self.assertEqual(self.shown['on the free one'], [1, 2, 3, 4])
        self.assertEqual(self.shown['past the free one'], [1, 2, 3, 5])

    def test_a_named_one_brings_no_numbers_that_arent_there(self):
        self.assertEqual(self.shown['a named one'], [-1337])

    def test_with_shared_numbers_the_one_another_screen_shows_is_in(self):
        self.assertEqual(self.shown["another screen's"], [1, 2, 3, 4, 5])  # Its 4 is taken

    def test_another_groups_windows_are_left_out(self):
        self.assertEqual(self.shown['the next group'], [1, 2, 3])

    def test_each_screen_shows_only_its_own_from_1(self):
        self.assertEqual(self.shown["the second's own"], [[11, 12, 13, 14], [1, 2, 3, 4]])
        self.assertEqual(self.shown["the first's own"], [[1, 2, 3], [1, 2, 3]])
        self.assertEqual(self.shown["the first's last"], [[1, 2, 3, 10], [1, 2, 3, 10]])  # The next is the other screen's
        self.assertEqual(self.shown["the first's eleventh"], [[21, 22, 23], [21, 22, 23]])

    def test_a_shorter_group_counts_from_the_screens_first(self):
        self.assertEqual(self.shown['fours'], [[15, 16, 17], [5, 6, 7]])
        self.assertEqual(self.shown['the last fours'], [19, 20])


class OverviewTest(TwoScreens):
    SHELL = OVERVIEW

    def install_services(self):
        super().install_services()
        self.given_monitor('overview/OverviewWidget.qml', 'Hyprland.monitorFor(screen)')
        widget = self.config / 'modules/ii/overview/OverviewWidget.qml'  # Its windows are the compositor's: the harness gives them
        widget.write_text(widget.read_text().replace('readonly property var toplevels: ToplevelManager.toplevels', 'property var toplevels: ({ values: [] })', 1)
                          .replace('ToplevelManager.toplevels.values', 'root.toplevels.values'))
        preview = self.config / 'modules/ii/overview/OverviewWindow.qml'
        preview.write_text(preview.read_text().replace('captureSource: GlobalStates.overviewOpen ? root.toplevel : null', 'captureSource: null', 1))

    def run_once(self):
        self.cells = json.loads(self.run_harness()['cells'])

    def test_a_screens_grid_has_its_own_from_1(self):
        self.assertEqual(self.cells['own'], [[str(n), 10 + n] for n in range(1, 11)])
        self.assertEqual(self.cells['first'], [[str(n), n] for n in range(1, 11)])

    def test_a_screen_reader_hears_each_workspace_and_each_window_in_it(self):
        self.assertEqual(self.cells['buttons'], [f'Workspace, {n}' for n in range(1, 11)]
                         + ['Notes, org.example.Notes, Workspace, 1', '~, kitty, Workspace, 3'])
        self.assertEqual(self.cells['pressed'], [True, True], 'a press goes there, which closes the overview')

    def test_a_larger_grid_stops_at_the_screens_last(self):
        self.assertEqual(self.cells['larger'], self.cells['own'])


class BarNameTest(TwoScreens):
    SHELL = BAR

    def install_services(self):
        super().install_services()
        self.given_monitor('bar/Workspaces.qml', 'Hyprland.monitorFor(root.QsWindow.window?.screen)')

    def run_once(self):
        self.said = json.loads(self.run_harness()['said'])

    def test_a_screen_reader_hears_the_number_shown(self):
        self.assertEqual(self.said, {'second': 'Workspace, 3', 'first': 'Workspace, 3'})


del TwoScreens

if __name__ == '__main__':
    unittest.main()
