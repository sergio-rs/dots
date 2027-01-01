#!/usr/bin/env python3
"""The clipboard in the launcher (services/Cliphist.qml, services/LauncherSearch.qml, modules/ii/overview): Enter and a
second click paste, Shift+Enter only copies, Ctrl+P pins and unpins, Shift+Delete forgets; the pins are on top under their
heading, the search finds them, and a wipe and a restart leave them. In isolated, offscreen Quickshell, with the real
script and cliphist on a history of the test's own, and a fake wl-copy, Hyprland and notify-send (clipboard_fakes.py).
Run with: python3 tests/run.py launcher_clipboard
"""
import json
import os
import re
import shutil
import unittest
from unittest import mock

from clipboard_fakes import WINDOW, Fakes, key
from shell_harness import SOURCE
from test_clipboard import SCRIPT, picture
from test_launcher_rows_qml import LauncherHarness

HARNESS = '''//@ pragma UseQApplication
//@ pragma Env QT_QUICK_CONTROLS_STYLE=Basic

import qs
import qs.modules.ii.overview
import qs.services
import QtQuick
import QtTest
import Quickshell
import Quickshell.Io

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
            if (child.hasOwnProperty("undecoded") && child.entry !== "")
                return [child.source, child.status === Image.Ready];
            const found = harnessRoot.picture(child);
            if (found)
                return found;
        }
        return null;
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
    FileView {
        id: asked
        path: Quickshell.env("FAKES") + "/asked"
        blockLoading: true
        printErrors: false
    }
    // How many lines the fakes were asked
    function asks() {
        asked.reload();
        return asked.text().split("\\n").length - 1;
    }
    function pinned(count) {
        return Cliphist.found.pins.length === count;
    }
    function drew() {
        return harnessRoot.picture(searchWidget)?.[1] === true;
    }
    // A step is what it does, or what it waits for and then does: on a busy computer the script's answer and a picture
    // come late. After ten seconds it goes on without it, so the test says what was there instead
    property var script: SCRIPT
    property int at: 0
    property int waits: 0
    Timer {
        id: step
        running: true
        interval: 1500
        onTriggered: {
            const now = harnessRoot.script[harnessRoot.at];
            if (Array.isArray(now) && !now[0]() && harnessRoot.waits < 100) {
                harnessRoot.waits += 1;
                step.interval = 100;
                return step.start();
            }
            harnessRoot.waits = 0;
            (Array.isArray(now) ? now[1] : now)();
            harnessRoot.at += 1;
            step.interval = 700; // Past the typing's debounce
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
    [() => harnessRoot.drew(), () => { harnessRoot.log("opened"); harnessRoot.press(Qt.Key_Down); harnessRoot.press(Qt.Key_Down); harnessRoot.press(Qt.Key_P, Qt.ControlModifier); }],
    [() => harnessRoot.pinned(1) && harnessRoot.drew(), () => { harnessRoot.log("third pinned"); harnessRoot.press(Qt.Key_End); harnessRoot.press(Qt.Key_P, Qt.ControlModifier); }],
    [() => harnessRoot.pinned(2), () => { harnessRoot.log("last pinned"); searchWidget.setSearchingText(";climb"); }],
    [() => harnessRoot.rows(searchWidget, []).length === 1, () => { harnessRoot.log("searched"); searchWidget.setSearchingText("/wipe"); }],
    [() => harnessRoot.row("/wipeclipboard") !== undefined, () => { harnessRoot.log("wipe offered"); harnessRoot.press(Qt.Key_Return); }],
    [() => Cliphist.entries.length === 0, () => harnessRoot.open(";")],
    [() => harnessRoot.drew(), () => harnessRoot.log("wiped")],
]'''

RESTARTED = '''[
    () => { Cliphist.refresh(); harnessRoot.open(";"); },
    [() => harnessRoot.pinned(2), () => { harnessRoot.log("restarted"); harnessRoot.press(Qt.Key_P, Qt.ControlModifier); }],
    [() => harnessRoot.pinned(1), () => { harnessRoot.log("first unpinned"); harnessRoot.press(Qt.Key_Home); harnessRoot.press(Qt.Key_Up); harnessRoot.press(Qt.Key_Delete, Qt.ShiftModifier); }],
    [() => harnessRoot.pinned(0), () => harnessRoot.log("pin deleted")],
]'''

PASTE = '''[
    () => { Cliphist.refresh(); harnessRoot.open(";"); },
    [() => harnessRoot.row("two") !== undefined, () => { harnessRoot.press(Qt.Key_Down); harnessRoot.press(Qt.Key_Return); harnessRoot.log("entered"); }],
    [() => harnessRoot.asks() === 2, () => harnessRoot.open(";")],
    () => { const row = harnessRoot.row("two"); keys.mouseClick(row.target, 40, 20); harnessRoot.log("chosen"); keys.mouseClick(row.target, 40, 20); harnessRoot.log("clicked"); },
    [() => harnessRoot.asks() === 4, () => harnessRoot.open(";")],
    () => { harnessRoot.press(Qt.Key_Return, Qt.ShiftModifier); harnessRoot.log("copied"); },
    [() => harnessRoot.asks() === 5, () => { harnessRoot.open(";"); harnessRoot.log("over a window"); Cliphist.target = ""; }],
    () => harnessRoot.log("over none"),
]'''


# How many results are made as the clipboard opens, over one window and then another
OPENED = '''//@ pragma UseQApplication
//@ pragma Env QT_QUICK_CONTROLS_STYLE=Basic
import qs
import qs.modules.ii.overview
import qs.services
import QtQuick
import Quickshell
ShellRoot {
    id: harnessRoot
    property int made: 0
    Overview { id: overview }
    Connections {
        target: LauncherSearch
        function onResultsChanged() { harnessRoot.made += LauncherSearch.results.length; }
    }
    property var script: [["over a window", "1"], ["over another", "2"], ["over none", ""]]
    property int at: -1
    Component.onCompleted: Cliphist.refresh()
    StepTimer {
        running: true
        interval: 1200
        onFired: {
            if (harnessRoot.at >= 0)
                console.log("TEST " + harnessRoot.script[harnessRoot.at][0] + ": " + harnessRoot.made);
            GlobalStates.overviewOpen = false;
            harnessRoot.at += 1;
            if (harnessRoot.at === harnessRoot.script.length) {
                console.log("TEST load ok: true");
                return Qt.quit();
            }
            harnessRoot.made = 0;
            Cliphist.focused = harnessRoot.script[harnessRoot.at][1];
            overview.toggleClipboard();
            Cliphist.refresh(); // As Hyprland tells the launcher of the clipboard once it has the keyboard
        }
    }
}
'''


@unittest.skipUnless(shutil.which('cliphist'), 'cliphist is required')
class ClipboardHarness(LauncherHarness):
    harness = HARNESS

    def setUp(self):
        super().setUp()
        for name in ('Cliphist.qml', 'GlobalFocusGrab.qml'):
            shutil.copy(SOURCE / 'services' / name, self.config / 'services')
        self.fakes = Fakes(self.home)
        patcher = mock.patch.dict(os.environ, {name: self.fakes.env[name] for name in ('PATH', 'FAKES')})
        patcher.start()
        self.addCleanup(patcher.stop)

    def steps(self, script):
        (self.config / 'shell.qml').write_text(self.harness.replace('SCRIPT', script))
        return {name: json.loads(value) for name, value in self.run_harness().items() if name != 'load ok'}


class LauncherClipboardTest(ClipboardHarness):
    def test_pins(self):
        picture_line = 'Image · 20 × 10'
        for content in (b'Climbing at 18:30', picture(1), b'two', b'three'):
            self.fakes.cliphist('store', given=content)
        said = self.steps(PIN)
        self.assertEqual(said['opened']['rows'], ['[Clipboard] three', 'two', picture_line, 'Climbing at 18:30'])
        self.assertEqual(said['opened']['buttons'], ['Copy (Shift+Enter)', 'Pin (Ctrl+P)', 'Delete (Shift+Delete)'])
        self.assertEqual(said['third pinned']['rows'], ['[Pinned] ' + picture_line, '[Clipboard] three', 'two', 'Climbing at 18:30'])
        self.assertEqual(said['third pinned']['current'], picture_line, 'the one pinned stays selected, where it went')
        self.assertEqual(said['third pinned']['buttons'], ['Copy (Shift+Enter)', 'Unpin (Ctrl+P)', 'Delete (Shift+Delete)'])
        self.assertEqual(said['last pinned']['rows'], ['[Pinned] ' + picture_line, 'Climbing at 18:30', '[Clipboard] three', 'two'])
        self.assertEqual(said['searched']['rows'], ['[Pinned] Climbing at 18:30'])
        self.assertIn("[Actions] /wipeclipboard (What's pinned stays)", said['wipe offered']['rows'])
        self.assertEqual(said['wiped']['rows'], ['[Pinned] ' + picture_line, 'Climbing at 18:30'])
        pins = str(self.home / 'state/quickshell/user/clipboard/')
        self.assertEqual([said[name]['picture'][1] for name in ('opened', 'third pinned', 'wiped')], [True] * 3, 'it draws')
        self.assertTrue(said['wiped']['picture'][0].startswith(pins), said['wiped']['picture'])

        said = self.steps(RESTARTED)
        self.assertEqual(said['restarted']['rows'], ['[Pinned] ' + picture_line, 'Climbing at 18:30'])
        self.assertEqual(said['restarted']['current'], picture_line, 'with nothing else to select, the first pin')
        self.assertEqual(said['first unpinned']['rows'], ['[Pinned] Climbing at 18:30', '[Clipboard] ' + picture_line])
        self.assertEqual(said['pin deleted']['rows'], ['[Clipboard] ' + picture_line])

    def test_enter_and_a_second_click_paste_and_shift_enter_only_copies(self):
        for content in (b'one', b'two', b'three'):
            self.fakes.cliphist('store', given=content)
        said = self.steps(PASTE)
        self.assertEqual([said[name]['open'] for name in ('entered', 'clicked', 'copied')], [False] * 3, 'each closes it')
        self.assertEqual((said['chosen']['current'], said['chosen']['open']), ('two', True), 'the first click shows it')
        self.assertEqual([said[name]['verb'] for name in ('over a window', 'over none')], ['Paste', 'Copy'], 'the row says which')
        self.assertEqual(self.fakes.asked(), ["copy --type text/plain b'two'", key('CTRL')] * 2 + ["copy --type text/plain b'three'"])

    # Past the rows shown while typing (SearchWidget's typingResultLimit), so the latest copy is far under the pins
    def test_the_latest_copy_is_selected_as_it_opens_and_the_first_match_in_a_search(self):
        contents = [f'entry {number}' for number in range(40)]
        for content in contents:
            self.fakes.cliphist('store', given=content.encode())
        for number in range(1, 21):
            self.fakes.script(SCRIPT, str(self.home / 'state/quickshell/user/clipboard'), 'pin', str(number))
        said = self.steps('''[
            () => { Cliphist.refresh(); harnessRoot.open(";"); },
            () => { harnessRoot.log("opened"); harnessRoot.press(Qt.Key_Up); harnessRoot.log("up"); searchWidget.setSearchingText(";entry 1"); },
            () => { harnessRoot.log("searched"); harnessRoot.open(";"); harnessRoot.log("opened again, at once"); },
        ]''')
        self.assertEqual([said[name]['current'] for name in ('opened', 'up', 'opened again, at once')], ['entry 39', 'entry 19', 'entry 39'])
        self.assertEqual(said['searched']['rows'][0], '[Pinned] ' + said['searched']['current'])

    def test_the_latest_copy_is_selected_when_it_is_a_pinned_one(self):
        store = str(self.home / 'state/quickshell/user/clipboard')
        for content in (b'first pin', b'pinned'):
            self.fakes.cliphist('store', given=content)
        for number in ('1', '2'):
            self.fakes.script(SCRIPT, store, 'pin', number)
        for content in (b'another', b'pinned'):
            self.fakes.cliphist('store', given=content)
        said = self.steps('[() => { Cliphist.refresh(); harnessRoot.open(";"); }, () => harnessRoot.log("opened")]')
        self.assertEqual(said['opened']['rows'], ['[Pinned] first pin', 'pinned', '[Clipboard] another'])
        self.assertEqual(said['opened']['current'], 'pinned')

    # What `OPENED` said of each opening, for 60 entries
    def openings(self):
        for number in range(60):
            self.fakes.cliphist('store', given=f'entry {number}'.encode())
        shutil.copy(SOURCE / 'services/WindowLayouts.qml', self.config / 'services')  # Super+O's, which the overview asks for its first answer
        overview = (self.config / 'modules/ii/overview/Overview.qml').read_text()
        # Offscreen there is no layer to put it in, so in a window
        for layer, window in ((r'\bPanelWindow \{', 'FloatingWindow {'), (r'(?m)^ +WlrLayershell\..*\n', ''), (r'\n        mask: Region \{.*?\n        \}', ''),
                              (r'\n        anchors \{.*?\n        \}', '')):
            overview, found = re.subn(layer, window, overview, count=0 if 'Wlr' in layer else 1, flags=re.S if 'mask' in layer or 'anchors' in layer else 0)
            self.assertTrue(found, layer)
        (self.config / 'modules/ii/overview/Overview.qml').write_text(overview)
        (self.config / 'modules/ii/overview/OverviewWidget.qml').write_text('import QtQuick\nItem { property var screen }\n')  # The workspaces, Hyprland's
        service = self.config / 'services/Cliphist.qml'  # The window with the focus, which offscreen no compositor says
        service.write_text(re.sub(r'readonly (property string focused): .*', r'\1', service.read_text()))
        (self.config / 'shell.qml').write_text(OPENED)
        return {name: json.loads(value) for name, value in self.run_harness().items() if name != 'load ok'}

    def test_opening_makes_no_result_twice(self):
        said = self.openings()
        self.assertEqual(said['over a window'], 60, 'each entry once')
        self.assertEqual(said['over another'], 0, 'and none again, as they say the same over any window')
        self.assertEqual(said['over none'], 60, 'where they say Copy')

    # Each row takes some 25 ms to make, so one for each pin above the latest copy would hold the launcher for seconds
    def test_opening_makes_only_the_rows_near_the_latest_copy(self):
        row = self.config / 'modules/common/widgets/SearchItem.qml'
        row.write_text(row.read_text().rstrip().removesuffix('}') + '    property var made: QtObject { Component.onCompleted: console.log("A row made") }\n}\n')
        store = self.home / 'state/quickshell/user/clipboard'
        store.mkdir(parents=True)
        (store / 'index').write_text(''.join(f'{number:064x}\tpin {number}\n' for number in range(50)))
        self.assertEqual(self.openings()['over a window'], 110)
        made = self.last_output.partition('TEST over a window')[0].count('A row made')
        self.assertTrue(0 < made < 50, f'{made} rows')

    def test_a_paste_that_fails_says_so(self):
        self.fakes.cliphist('store', given=b'one')
        self.fakes.set('refuses', 'send_shortcut')
        self.steps('''[() => { Cliphist.refresh(); harnessRoot.open(";"); }, [() => harnessRoot.row("one") !== undefined, () => harnessRoot.press(Qt.Key_Return)],
            [() => harnessRoot.asks() === 4, () => {}]]''')
        self.assertEqual(self.fakes.asked()[-1], 'notice Copied, but not pasted')
        self.assertEqual(self.fakes.clipboard(), b'one')


if __name__ == '__main__':
    unittest.main()
