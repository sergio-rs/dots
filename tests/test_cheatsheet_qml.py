#!/usr/bin/env python3
"""The cheatsheet's panel, in isolated, offscreen Quickshell (tests/shell_harness.py), with a stand-in for hyprctl that
answers with the shortcuts the repo's Hyprland files bind (tests/test_shortcuts.py loads them): every one they describe
is on the sheet, in words, with the keys that do the same on one row; the vault's own keys show only while the vault is
on; the panel holds what it shows, and Escape asks to close it. How it looks is by eye.
Run with: python3 tests/run.py cheatsheet
"""
import json
import os
import shutil
import unittest
from unittest import mock

import test_shortcuts
from shell_harness import ShellHarnessTest

MASKS = {'SHIFT': 1, 'CTRL': 4, 'ALT': 8, 'SUPER': 64}
HARNESS = '''//@ pragma UseQApplication
//@ pragma Env QT_QUICK_CONTROLS_STYLE=Basic
import qs
import qs.services
import qs.modules.common
import qs.modules.common.widgets
import qs.modules.ii.cheatsheet
import QtQuick
import QtTest
import Quickshell

ShellRoot {
    id: harness

    function all(item, test, out) {
        out = out ?? [];
        for (const child of item.children) {
            if (test(child))
                out.push(child);
            harness.all(child, test, out);
        }
        return out;
    }
    // Each row as it reads: its caps, then what it does
    function rows() {
        return harness.all(content, c => c.modelData?.text !== undefined).map(row => ({
            keys: harness.all(row, c => c instanceof KeyboardKey).map(cap => cap.key),
            text: harness.all(row, c => c instanceof StyledText).pop().text
        }));
    }

    TestCase { id: keys; when: false }

    FloatingWindow {
        implicitWidth: 1400
        implicitHeight: 900
        CheatsheetContent {
            id: content
            anchors.centerIn: parent
            onHideRequested: console.log("TEST closes: true")
        }
    }

    StepTimer {
        interval: 300
        running: Config.ready && ForkConfig.ready && HyprlandKeybinds.groups.length > 0
        onFired: {
            const sheet = harness.all(content, c => c.innerGroups !== undefined)[0];
            console.log("TEST rows: " + JSON.stringify(harness.rows()));
            console.log("TEST headings: " + JSON.stringify(harness.all(content, c => c.group !== undefined).map(c => c.group.name)));
            console.log("TEST panel: " + JSON.stringify({ width: content.width, height: content.height,
                                                          sheetWidth: sheet.width, sheetHeight: sheet.height }));
            keys.keyClick(Qt.Key_Escape);
            console.log("TEST load ok: true");
            Qt.quit();
        }
    }
}
'''


def as_hyprland_says(binds):
    """The binds as `hyprctl binds -j` prints them: one by its key's place has a keycode and no key."""
    said = []
    for mods, key, _, description, _ in binds:
        by_place = key.startswith('code:')
        mods = mods | {'SUPER'} if key.startswith('SUPER_') else mods  # The key is its own modifier
        said.append({'modmask': sum(MASKS[mod] for mod in mods), 'description': description,
                     'key': '' if by_place else key, 'keycode': int(key[5:]) if by_place else 0})
    return said


@unittest.skipUnless(shutil.which('lua'), 'needs lua')
class CheatsheetTest(ShellHarnessTest):
    SHELL = HARNESS
    KEPT_SERVICES = ShellHarnessTest.KEPT_SERVICES + ('HyprlandKeybinds.qml',)

    def run_once(self):
        self.binds = as_hyprland_says(test_shortcuts.written(test_shortcuts.BindsTest.ALL))
        self.binds.append({'modmask': 64, 'key': 'Z', 'keycode': 0, 'description': 'Water the plants'})
        (self.home / 'binds.json').write_text(json.dumps(self.binds))
        stand_in = self.home / 'bin/hyprctl'
        stand_in.parent.mkdir()
        stand_in.write_text(f'#!/bin/sh\ncat "{self.home}/binds.json"\n')
        stand_in.chmod(0o755)
        with mock.patch.dict(os.environ, PATH=f'{stand_in.parent}:{os.environ["PATH"]}'):
            values = self.run_harness()
        self.closes = values.pop('closes', None)
        self.values = {key: json.loads(value) for key, value in values.items() if key != 'load ok'}
        self.rows = [(' '.join(row['keys']), row['text']) for row in self.values['rows']]

    def test_every_shortcut_described_is_on_the_sheet(self):
        texts = [text for _, text in self.rows]
        described = {bind['description'] for bind in self.binds if bind['description']}
        self.assertGreater(len(described), 50)
        for description in described:
            group, text = description.split(': ', 1) if ': ' in description else ('Other', description)
            self.assertIn(group, self.values['headings'], description)
            self.assertIn(text, texts, description)

    def test_keys_that_do_the_same_share_a_row(self):
        super_key = next(keys for keys, text in self.rows if text.startswith('Launcher'))
        self.assertIn((f'{super_key} 1 … 0', 'Go to a workspace'), self.rows)
        self.assertIn((f'{super_key} Shift ← → ↑ ↓', 'Move to that side'), self.rows)
        self.assertIn((f'{super_key} Shift Page Up/Down Wheel', 'Send to the workspace beside'), self.rows)
        self.assertIn((f'{super_key} = +', 'Zoom in'), self.rows)
        self.assertEqual(len(self.rows), len(set(self.rows)))

    def test_no_key_shows_by_the_name_hyprland_has_for_it(self):
        for keys, text in self.rows:
            self.assertTrue(keys.strip(), text)
            self.assertNotRegex(keys, r'<|_|mouse|code|Left$|Right$|Minus|Equal|Period|Return', text)

    def test_the_vaults_keys_show_only_while_it_is_on(self):
        self.assertIn('Typed in the launcher', self.values['headings'])
        self.assertEqual('In the vault' in self.values['headings'], self.VAULT)

    VAULT = False

    def test_the_panel_holds_the_sheet(self):
        panel = self.values['panel']
        self.assertGreater(panel['sheetWidth'], 0, panel)
        self.assertGreater(panel['sheetHeight'], 0, panel)
        self.assertGreater(panel['width'], panel['sheetWidth'], panel)
        self.assertGreater(panel['height'], panel['sheetHeight'], panel)

    def test_escape_asks_to_close_it(self):
        self.assertEqual(self.closes, 'true')


class CheatsheetWithTheVaultTest(CheatsheetTest):
    CONFIG = {'bar': {'bitwarden': {'enable': True}}}
    VAULT = True


if __name__ == '__main__':
    unittest.main()
