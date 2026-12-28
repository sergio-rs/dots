#!/usr/bin/env python3
"""The settings Hyprland reads, the motion scheme and the keyboard layout (fork.json's appearance.motionScheme and
keyboardLayout), in isolated, offscreen Quickshell (tests/shell_harness.py). Hyprland reads them off fork.json only as
it loads its config (hypr/custom/general.lua), so the shell asks it to reload once a new one is saved, and at no other
time. A stand-in `hyprctl` on the PATH notes each call and what is on disk at that moment.
Run with: python3 tests/run.py motion_scheme
"""
import json
import os
import unittest
from unittest import mock

from shell_harness import ShellHarnessTest

HARNESS = '''
import qs.modules.common
import QtQuick
import Quickshell

ShellRoot {
    id: harness
    readonly property var steps: [
        () => {},
        () => ForkConfig.options.appearance.motionScheme = "standard",
        () => ForkConfig.options.appearance.shrinkOnPress = true,
        () => ForkConfig.options.keyboardLayout = "es",
        () => {}
    ]
    property int step: 0
    StepTimer {
        interval: 400
        running: ForkConfig.ready
        onFired: {
            if (harness.step === harness.steps.length) {
                console.log("TEST load ok: true");
                Qt.quit();
                return;
            }
            Quickshell.execDetached(["hyprctl", "step", String(harness.step)]);
            harness.steps[harness.step++]();
        }
    }
}
'''
HYPRCTL = '''#!/bin/sh
echo "$* $(jq -r '.appearance.motionScheme + " " + .keyboardLayout' "{fork_json}")" >> "{calls}"
'''


class MotionSchemeSettingTest(ShellHarnessTest):
    SHELL = HARNESS
    CONFIG = {'appearance': {'motionScheme': 'calm'}, 'keyboardLayout': 'fr'}

    def run_once(self):
        bin_dir = self.home / 'bin'
        bin_dir.mkdir()
        calls = self.home / 'hyprctl-calls'
        hyprctl = bin_dir / 'hyprctl'
        hyprctl.write_text(HYPRCTL.format(fork_json=self.home / 'config/illogical-impulse/fork.json', calls=calls))
        hyprctl.chmod(0o755)
        with mock.patch.dict(os.environ, PATH=f'{bin_dir}{os.pathsep}{os.environ["PATH"]}'):
            self.run_harness()
        self.calls = calls.read_text().splitlines()
        self.reloads = [call for call in self.calls if call.startswith('reload')]

    # The reload comes with the save, not with the change: 50 ms sooner, Hyprland would load the old scheme again.
    def test_hyprland_reloads_once_a_new_scheme_or_layout_is_saved(self):
        self.assertEqual(self.reloads, ['reload standard fr', 'reload standard es'])
        self.assertEqual(self.calls.index('reload standard fr'), self.calls.index('step 1 calm fr') + 1, self.calls)
        self.assertEqual(self.calls.index('reload standard es'), self.calls.index('step 3 standard fr') + 1, self.calls)

    # Not for the ones it started with, which Hyprland loaded by itself, nor for any other setting saved.
    def test_nothing_else_reloads_hyprland(self):
        self.assertEqual([call.split()[0] for call in self.calls], ['step', 'step', 'reload', 'step', 'step', 'reload', 'step'], self.calls)


if __name__ == '__main__':
    unittest.main()
