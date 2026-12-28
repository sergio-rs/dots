#!/usr/bin/env python3
"""The bar's vault pill in isolated, offscreen Quickshell (tests/shell_harness.py): locked, unlocked and with a problem
are told apart by what the pill shows, never by the colour of its dot alone, and while it works its spinner is all it
shows. The vault is off and its state set by hand: no `bw` runs.
Run with: python3 tests/run.py vault_pill
"""
import json
import unittest

from shell_harness import ShellHarnessTest
from test_bar_popup_window_qml import offscreen_popup_window

HARNESS = '''//@ pragma UseQApplication
//@ pragma Env QT_QUICK_CONTROLS_STYLE=Basic
import qs
import qs.services
import qs.modules.common
import qs.modules.ii.bar.bitwarden
import QtQuick
import Quickshell

ShellRoot {
    id: harness
    FloatingWindow {
        implicitWidth: 600
        implicitHeight: 40
        BitwardenBar { id: vault; x: 300 }
    }
    function find(item, test) {
        for (const child of item.children) {
            const found = test(child) ? child : harness.find(child, test);
            if (found)
                return found;
        }
        return null;
    }
    // What is on the screen: the glyph unless it's clear, the spinner in its place, the dot
    function pill() {
        const icon = harness.find(vault, item => item.slotted !== undefined);
        const spinner = harness.find(vault, item => item.colPrimary !== undefined);
        const dot = harness.find(vault, item => item.objectName === "statusDot");
        const colour = Qt.colorEqual(dot.color, Tokens.color.error) ? "red" : Qt.colorEqual(dot.color, Tokens.color.success) ? "green" : String(dot.color);
        return { glyph: icon.color.a > 0 ? icon.icon : null, spinner: spinner.visible, dot: dot.visible ? colour : null };
    }

    // Each state's name, the vault's status, its last error and whether it syncs
    readonly property var states: [["locked", "locked", "", false], ["unlocked", "unlocked", "", false],
        ["syncing", "unlocked", "", true], ["failed", "unlocked", "Sync failed", false],
        ["trying again", "unlocked", "Sync failed", true], ["not signed in", "unauthenticated", "", false]]
    property int step: 0
    StepTimer {
        interval: 400 // Past the dot's fade
        running: Config.ready && ForkConfig.ready
        onFired: {
            if (harness.step > 0)
                console.log("TEST " + harness.states[harness.step - 1][0] + ": " + JSON.stringify(harness.pill()));
            if (harness.step === harness.states.length) {
                console.log("TEST load ok: true");
                Qt.quit();
                return;
            }
            [, Bitwarden.status, Bitwarden.lastError, Bitwarden.syncing] = harness.states[harness.step++];
        }
    }
}
'''


class VaultPillTest(ShellHarnessTest):
    SHELL = HARNESS
    KEPT_SERVICES = ShellHarnessTest.KEPT_SERVICES + ('Bitwarden.qml',)
    CONFIG = {'bar': {'bitwarden': {'enable': False}}}

    def run_once(self):
        offscreen_popup_window(self.config)
        values = self.run_harness()
        self.states = {name: json.loads(values[name])
                       for name in ('locked', 'unlocked', 'syncing', 'failed', 'trying again', 'not signed in')}

    def test_at_rest_each_state_has_a_glyph_of_its_own(self):
        rest = {name: self.states[name] for name in ('locked', 'unlocked', 'failed', 'not signed in')}
        self.assertEqual({name: (pill['spinner'], pill['dot']) for name, pill in rest.items()},
                         {'locked': (False, None), 'unlocked': (False, 'green'), 'failed': (False, 'red'), 'not signed in': (False, 'red')})
        self.assertEqual(rest['failed'], rest['not signed in'])
        self.assertEqual(len({pill['glyph'] for pill in rest.values()} - {None}), 3, rest)

    def test_no_two_states_differ_only_by_the_dots_colour(self):
        dots = {}
        for pill in self.states.values():
            dots.setdefault((pill['glyph'], pill['spinner'], pill['dot'] is not None), set()).add(pill['dot'])
        self.assertEqual({shape: colours for shape, colours in dots.items() if len(colours) > 1}, {})

    def test_while_it_works_the_spinner_is_all_it_shows(self):
        spinner = {'glyph': None, 'spinner': True, 'dot': None}
        self.assertEqual((self.states['syncing'], self.states['trying again']), (spinner, spinner))


if __name__ == '__main__':
    unittest.main()
