#!/usr/bin/env python3
"""The clipboard in the launcher (services/Cliphist.qml, services/LauncherSearch.qml, modules/ii/overview): Enter and a
click paste, Shift+Enter only copies, Ctrl+P pins and unpins, Shift+Delete forgets; the pins are on top under their
heading, the search finds them, and a wipe and a restart leave them. In isolated, offscreen Quickshell, with the real
script and cliphist on a history of the test's own, and a fake wl-copy, Hyprland and notify-send (clipboard_fakes.py).
Run with: python3 tests/run.py launcher_clipboard
"""
import json
import os
import shutil
import unittest
from unittest import mock

from clipboard_fakes import WINDOW, Fakes, key
from shell_harness import SOURCE
from test_clipboard import picture
from test_launcher_rows_qml import LauncherHarness

HARNESS = '''//@ pragma UseQApplication
//@ pragma Env QT_QUICK_CONTROLS_STYLE=Basic

import qs
import qs.modules.ii.overview
import qs.services
import QtQuick
import QtTest
import Quickshell

ShellRoot {
    id: harnessRoot
    TestCase { id: keys; when: false }
    FloatingWindow {
        visible: true
        implicitWidth: 600
        implicitHeight: 1400
        SearchWidget { id: searchWidget }
    }
    function rows(item, out) {
        for (const child of item.children ?? []) {
            if (child.hasOwnProperty("startsGroup") && child.index >= 0 && child.visible)
                out.push(child);
            harnessRoot.rows(child, out);
        }
        return out.sort((a, b) => a.index - b.index);
    }
    function row(name) {
        return harnessRoot.rows(searchWidget, []).find(row => row.modelData.name.includes(name));
    }
    // The picture a row draws: its file, and whether it could be read
    function picture(item) {
        for (const child of item.children ?? []) {
            if (child.hasOwnProperty("imageDecodePath"))
                return [child.source, harnessRoot.drawn(child)];
            const found = harnessRoot.picture(child);
            if (found)
                return found;
        }
        return null;
    }
    function drawn(item) {
        return [...item.children].some(child => child.status === Image.Ready && child.sourceSize.width > 0);
    }
    function log(name) {
        const rows = harnessRoot.rows(searchWidget, []);
        console.log("TEST " + name + ": " + JSON.stringify({
            rows: rows.map(row => (row.heading ? `[${row.heading}] ` : "") + row.modelData.name + (row.target.subtitle ? ` (${row.target.subtitle})` : "")),
            current: rows.find(row => row.target.current)?.modelData.name ?? null, verb: rows[0]?.modelData.verb, open: GlobalStates.overviewOpen,
            picture: harnessRoot.picture(searchWidget), buttons: rows[0]?.modelData.actions.map(action => action.name) ?? []}));
    }
    function open(text) {
        GlobalStates.overviewOpen = true;
        Cliphist.target = "WINDOW"; // Offscreen, no Hyprland says which it was
        searchWidget.setSearchingText(text);
        searchWidget.focusFirstItem(); // As the overview does
        searchWidget.focusSearchInput();
    }
    function press(key, modifiers) {
        keys.keyClick(key, modifiers ?? Qt.NoModifier);
    }
    property var script: SCRIPT
    property int at: 0
    Timer {
        id: step
        running: true
        interval: 1500
        onTriggered: {
            harnessRoot.script[harnessRoot.at]();
            harnessRoot.at += 1;
            step.interval = 700; // Past the typing's debounce, and the script's answer
            if (harnessRoot.at < harnessRoot.script.length)
                return step.start();
            console.log("TEST load ok: true");
            Qt.quit();
        }
    }
}
'''.replace('WINDOW"', f'{WINDOW}"')

PIN = '''[
    () => { Cliphist.refresh(); harnessRoot.open(";"); },
    () => { harnessRoot.log("opened"); harnessRoot.press(Qt.Key_Down); harnessRoot.press(Qt.Key_Down); harnessRoot.press(Qt.Key_P, Qt.ControlModifier); },
    () => { harnessRoot.log("third pinned"); harnessRoot.press(Qt.Key_End); harnessRoot.press(Qt.Key_P, Qt.ControlModifier); },
    () => { harnessRoot.log("last pinned"); searchWidget.setSearchingText(";climb"); },
    () => { harnessRoot.log("searched"); searchWidget.setSearchingText("/wipe"); },
    () => { harnessRoot.log("wipe offered"); harnessRoot.press(Qt.Key_Return); },
    () => harnessRoot.open(";"),
    () => harnessRoot.log("wiped"),
]'''

RESTARTED = '''[
    () => { Cliphist.refresh(); harnessRoot.open(";"); },
    () => { harnessRoot.log("restarted"); harnessRoot.press(Qt.Key_P, Qt.ControlModifier); },
    () => { harnessRoot.log("first unpinned"); harnessRoot.press(Qt.Key_Home); harnessRoot.press(Qt.Key_Up); harnessRoot.press(Qt.Key_Delete, Qt.ShiftModifier); },
    () => harnessRoot.log("pin deleted"),
]'''

PASTE = '''[
    () => { Cliphist.refresh(); harnessRoot.open(";"); },
    () => { harnessRoot.press(Qt.Key_Down); harnessRoot.press(Qt.Key_Return); harnessRoot.log("entered"); },
    () => harnessRoot.open(";"),
    () => { const row = harnessRoot.row("two"); keys.mouseClick(row.target, 40, 20); harnessRoot.log("clicked"); },
    () => harnessRoot.open(";"),
    () => { harnessRoot.press(Qt.Key_Return, Qt.ShiftModifier); harnessRoot.log("copied"); },
    () => { harnessRoot.open(";"); harnessRoot.log("over a window"); Cliphist.target = ""; },
    () => harnessRoot.log("over none"),
]'''


@unittest.skipUnless(shutil.which('cliphist'), 'cliphist is required')
class LauncherClipboardTest(LauncherHarness):
    def setUp(self):
        super().setUp()
        (self.config / 'services/Cliphist.qml').write_text((SOURCE / 'services/Cliphist.qml').read_text())
        self.fakes = Fakes(self.home)
        patcher = mock.patch.dict(os.environ, {name: self.fakes.env[name] for name in ('PATH', 'FAKES')})
        patcher.start()
        self.addCleanup(patcher.stop)

    def steps(self, script):
        (self.config / 'shell.qml').write_text(HARNESS.replace('SCRIPT', script))
        return {name: json.loads(value) for name, value in self.run_harness().items() if name != 'load ok'}

    def test_pins(self):
        picture_line = '[[ binary data {} B png 20x10 ]]'.format(len(picture(1)))
        for content in (b'Climbing at 18:30', picture(1), b'two', b'three'):
            self.fakes.cliphist('store', given=content)
        said = self.steps(PIN)
        self.assertEqual(said['opened']['rows'], ['[Clipboard] three', 'two', picture_line, 'Climbing at 18:30'])
        self.assertEqual(said['opened']['buttons'], ['Copy (Shift+Enter)', 'Pin (Ctrl+P)', 'Delete'])
        self.assertEqual(said['third pinned']['rows'], ['[Pinned] ' + picture_line, '[Clipboard] three', 'two', 'Climbing at 18:30'])
        self.assertEqual(said['third pinned']['current'], picture_line, 'the one pinned stays selected, where it went')
        self.assertEqual(said['third pinned']['buttons'], ['Copy (Shift+Enter)', 'Unpin (Ctrl+P)', 'Delete'])
        self.assertEqual(said['last pinned']['rows'], ['[Pinned] ' + picture_line, 'Climbing at 18:30', '[Clipboard] three', 'two'])
        self.assertEqual(said['searched']['rows'], ['[Pinned] Climbing at 18:30'])
        self.assertIn("[Actions] /wipeclipboard (What's pinned stays)", said['wipe offered']['rows'])
        self.assertEqual(said['wiped']['rows'], ['[Pinned] ' + picture_line, 'Climbing at 18:30'])
        pins = str(self.home / 'state/quickshell/user/clipboard/')
        self.assertEqual([said[name]['picture'][1] for name in ('opened', 'third pinned', 'wiped')], [True] * 3, 'it draws')
        self.assertTrue(said['wiped']['picture'][0].startswith(pins), said['wiped']['picture'])

        said = self.steps(RESTARTED)
        self.assertEqual(said['restarted']['rows'], ['[Pinned] ' + picture_line, 'Climbing at 18:30'])
        self.assertEqual(said['first unpinned']['rows'], ['[Pinned] Climbing at 18:30', '[Clipboard] ' + picture_line])
        self.assertEqual(said['pin deleted']['rows'], ['[Clipboard] ' + picture_line])

    def test_enter_and_a_click_paste_and_shift_enter_only_copies(self):
        for content in (b'one', b'two', b'three'):
            self.fakes.cliphist('store', given=content)
        said = self.steps(PASTE)
        self.assertEqual([said[name]['open'] for name in ('entered', 'clicked', 'copied')], [False] * 3, 'each closes it')
        self.assertEqual([said[name]['verb'] for name in ('over a window', 'over none')], ['Paste', 'Copy'], 'the row says which')
        self.assertEqual(self.fakes.asked(), ["copy --type text/plain b'two'", key('CTRL')] * 2 + ["copy --type text/plain b'three'"])

    def test_a_paste_that_fails_says_so(self):
        self.fakes.cliphist('store', given=b'one')
        self.fakes.set('refuses', 'send_shortcut')
        self.steps('''[() => { Cliphist.refresh(); harnessRoot.open(";"); }, () => harnessRoot.press(Qt.Key_Return), () => {}]''')
        self.assertEqual(self.fakes.asked()[-1], 'notice Copied, but not pasted')
        self.assertEqual(self.fakes.clipboard(), b'one')


if __name__ == '__main__':
    unittest.main()
