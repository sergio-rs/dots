"""Which shortcuts have something to open (services/ShellKeys.qml), in isolated, offscreen Quickshell
(tests/shell_harness.py) with a stand-in for hyprctl: the file Hyprland's config binds by names the modules that are on
and screen translation while there is its Google key, and Hyprland reloads when that changes and only then.
Run with: python3 tests/run.py shell_keys
"""
import os
import unittest
from unittest import mock

from shell_harness import ShellHarnessTest

HARNESS = '''//@ pragma UseQApplication
//@ pragma Env QT_QUICK_CONTROLS_STYLE=Basic
import qs.services
import qs.modules.common
import QtQuick
import Quickshell

ShellRoot {
    id: harness
    readonly property var steps: [
        () => {},
        () => ForkConfig.options.library.music = false,
        () => ForkConfig.options.library.kavitaUrl = "https://kavita.example.com", // Read was on without it
        () => KeyringStorage.keyringData = { googleCloud: { serviceAccountKey: { project_id: "p" } } },
        () => KeyringStorage.loaded = false, // Locked: what it said stands
        () => ForkConfig.options.library.read = false
    ]
    property int step: 0
    Component.onCompleted: ShellKeys.load()
    StepTimer {
        interval: 500
        running: Config.ready && ForkConfig.ready
        onFired: {
            if (harness.step > 0)
                console.log(`TEST ${harness.step - 1}: ` + ShellKeys.written.trim().split("\\n").join(" "));
            if (harness.step === harness.steps.length) {
                console.log("TEST load ok: true");
                Qt.quit();
                return;
            }
            harness.steps[harness.step++]();
        }
    }
}
'''


class ShellKeysTest(ShellHarnessTest):
    SHELL = HARNESS
    CONFIG = {'library': {'read': True, 'music': True}}
    KEPT_SERVICES = ShellHarnessTest.KEPT_SERVICES + ('LeftSidebar.qml', 'ShellKeys.qml')

    def run_once(self):
        stand_in = self.home / 'bin/hyprctl'
        stand_in.parent.mkdir()
        stand_in.write_text(f'#!/bin/sh\necho "$*" >> "{self.home}/hyprctl.log"\n')
        stand_in.chmod(0o755)
        with mock.patch.dict(os.environ, PATH=f'{stand_in.parent}:{os.environ["PATH"]}'):
            values = self.run_harness()
        self.on = [set(values[str(i)].split()) for i in range(6)]
        self.reloads = (self.home / 'hyprctl.log').read_text().splitlines()
        self.file = next(self.home.glob('state/**/shell-keys')).read_text().split()

    def test_the_modules_that_are_on_are_named_and_one_turned_off_goes(self):
        self.assertEqual(self.on[0], {'sidebar', 'read', 'music'})
        self.assertEqual(self.on[1], {'sidebar', 'read'})

    def test_translation_is_named_once_the_keyring_has_its_key_and_stays_while_it_is_locked(self):
        self.assertEqual(self.on[3], {'sidebar', 'read', 'translate'})
        self.assertEqual(self.on[4], self.on[3])

    def test_with_no_tab_left_the_sidebar_has_no_key_either(self):
        self.assertEqual(self.on[5], {'translate'})
        self.assertEqual(self.file, ['translate'])

    def test_hyprland_reloads_once_for_each_change_and_not_for_another_setting(self):
        self.assertEqual(self.reloads, ['reload'] * 4)


if __name__ == '__main__':
    unittest.main()
