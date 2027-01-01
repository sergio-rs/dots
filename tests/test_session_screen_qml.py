#!/usr/bin/env python3
"""The session screen's buttons (SessionActionButton), in an isolated, offscreen Quickshell (tests/shell_harness.py),
with none of the session's actions behind them: the one the keys are on is round and filled and the rest aren't, the
arrows move that at once (an action from the keyboard doesn't animate), Enter clicks the one they are on once, and a press
squares it while held. And the screen's names, in English and Spanish, with its layer-shell window, which needs Wayland,
made a plain one of a small laptop's size: each button has its own under it, whole and inside the screen, a click on the
name is the button's, and both warnings fit below. How it looks is by eye.
Run with: python3 tests/run.py session_screen
"""
import json
import os
import re
import unittest
from unittest import mock

from shell_harness import SOURCE, ShellHarnessTest

HARNESS = '''//@ pragma UseQApplication
//@ pragma Env QT_QUICK_CONTROLS_STYLE=Basic
import qs
import qs.modules.common
import qs.modules.ii.sessionScreen
import QtQuick
import QtQuick.Layouts
import QtTest
import Quickshell

ShellRoot {
    id: harness
    property var clicks: []
    property var seen: ({})

    FloatingWindow {
        implicitWidth: 500
        implicitHeight: 220
        RowLayout {
            x: 100 // Off the corner, where the offscreen pointer rests and would hover the first
            y: 40
            SessionActionButton { id: first; buttonIcon: "lock"; buttonText: "First"; KeyNavigation.right: second; onClicked: harness.clicks = harness.clicks.concat(["first"]) }
            SessionActionButton { id: second; buttonIcon: "dark_mode"; buttonText: "Second"; KeyNavigation.left: first; onClicked: harness.clicks = harness.clicks.concat(["second"]) }
        }
    }
    TestCase { id: keys; name: "keys"; when: false }

    function round(button) {
        return Math.abs(button.buttonEffectiveRadius - button.height / 2) < 0.5;
    }
    function filled(button) {
        return Qt.colorEqual(button.background.color, Tokens.color.primary);
    }
    function shapes() {
        return { first: harness.round(first), second: harness.round(second), firstFilled: harness.filled(first), secondFilled: harness.filled(second) };
    }
    readonly property var steps: [
        () => first.forceActiveFocus(),
        () => harness.seen.start = harness.shapes(),
        () => { keys.keyClick(Qt.Key_Right); harness.seen.afterRight = harness.shapes(); },
        () => { keys.keyClick(Qt.Key_Return); harness.seen.clicks = harness.clicks; },
        () => second.down = true,
        () => harness.seen.held = harness.round(second),
        () => second.down = false,
        () => harness.seen.released = harness.round(second)
    ]
    property int step: 0
    StepTimer {
        interval: 300
        running: Config.ready && ForkConfig.ready
        onFired: {
            if (harness.step === harness.steps.length) {
                console.log("TEST seen: " + JSON.stringify(harness.seen));
                console.log("TEST load ok: true");
                Qt.quit();
                return;
            }
            harness.steps[harness.step++]();
        }
    }
}
'''


class SessionButtonsTest(ShellHarnessTest):
    SHELL = HARNESS

    def run_once(self):
        self.seen = json.loads(self.run_harness()['seen'])

    def test_the_button_the_keys_are_on_is_round_and_filled_and_the_rest_are_not(self):
        self.assertEqual(self.seen['start'], {'first': True, 'second': False, 'firstFilled': True, 'secondFilled': False})

    def test_an_arrow_moves_the_round_one_at_once(self):
        self.assertEqual(self.seen['afterRight'], {'first': False, 'second': True, 'firstFilled': False, 'secondFilled': True},
                         'read in the same frame as the key, so a shape or a fill that eased would still be on its way')

    def test_enter_clicks_the_button_the_keys_are_on_once(self):
        self.assertEqual(self.seen['clicks'], ['second'])

    def test_a_press_squares_the_round_button_while_held(self):
        self.assertFalse(self.seen['held'], 'held, it takes the pressed corner')
        self.assertTrue(self.seen['released'], 'let go, it is round again')


# The screen on a plain window: its layer-shell properties, its anchors to the screen's edges and its focus go
SCREEN = (SOURCE / 'modules/ii/sessionScreen/SessionScreen.qml').read_text()
SCREEN = SCREEN.replace('PanelWindow {', 'FloatingWindow {', 1)
SCREEN = re.sub(r'\n +(exclusionMode|WlrLayershell\.\w+).*', '', SCREEN)
SCREEN = re.sub(r'\n +anchors \{\n +top: true\n +left: true\n +right: true\n +\}\n', '\n', SCREEN, count=1)
SCREEN = re.sub(r'implicit(Width|Height): root\.focusedScreen.*', lambda m: f'implicit{m[1]}: {1280 if m[1] == "Width" else 720}', SCREEN)
NAMES = '''//@ pragma UseQApplication
//@ pragma Env QT_QUICK_CONTROLS_STYLE=Basic
import qs
import qs.services
import qs.modules.common
import qs.modules.common.functions
import qs.modules.common.widgets
import qs.modules.ii.sessionScreen
import QtQuick
import QtTest
import Quickshell

ShellRoot {
    id: harness
    SessionScreen { id: screen }
    TestCase { id: pointer; when: false }
    readonly property var content: DemoProbe.window?.contentItem ?? null

    function all(item, test, out) {
        out = out ?? [];
        for (const child of item.children) {
            if (test(child))
                out.push(child);
            harness.all(child, test, out);
        }
        return out;
    }
    function box(item) {
        const at = item.mapToItem(harness.content, 0, 0);
        return [at.x, at.y, at.x + item.width, at.y + item.height].map(Math.round);
    }
    property int step: 0
    readonly property var steps: [
        () => GlobalStates.sessionOpen = true,
        () => {},
        () => {
            const buttons = harness.all(harness.content, c => c.buttonIcon !== undefined);
            console.log("TEST buttons: " + JSON.stringify(buttons.map(button => {
                const name = harness.all(button, c => c.text === button.buttonText)[0] ?? null;
                return { button: harness.box(button), text: name?.text ?? "", name: name ? harness.box(name) : null,
                         cut: name ? name.truncated || name.contentWidth > name.width + 1 : false };
            })));
            console.log("TEST warnings: " + JSON.stringify(harness.all(harness.content, c => c instanceof NoticeBox).map(harness.box)));
            const name = harness.all(buttons[1], c => c.text === buttons[1].buttonText)[0] ?? buttons[1];
            pointer.mouseClick(name, name.width / 2, name.height / 2);
            console.log("TEST clicked: " + JSON.stringify([Session.asked, GlobalStates.sessionOpen]));
            console.log("TEST load ok: true");
            Qt.quit();
        }
    ]
    StepTimer {
        interval: 500
        running: Config.ready && ForkConfig.ready
        onFired: harness.steps[harness.step++]()
    }
}
'''
# What each button would do, noted instead; and both warnings on
SESSION = 'pragma Singleton\nimport Quickshell\nSingleton {\n    property var asked: []\n' + ''.join(
    f'    function {name}() {{ asked = asked.concat(["{name}"]); }}\n' for name in
    ('lock', 'suspend', 'logout', 'launchTaskManager', 'hibernate', 'poweroff', 'reboot', 'rebootToFirmware')) + '}\n'
# Where the screen gives its window away
PROBE = '''pragma Singleton
import Quickshell
Singleton {
    property var window: null
    function add(namespace, shown) { window = shown; }
}
'''
WARNINGS = '''pragma Singleton
import Quickshell
Singleton {
    property bool packageManagerRunning: true
    property bool downloadRunning: true
    function refresh() {}
}
'''


class SessionNamesTest(ShellHarnessTest):
    KEPT_SERVICES = ShellHarnessTest.KEPT_SERVICES + ('GlobalFocusGrab.qml',)
    SHELL = NAMES
    LANGUAGE = 'en_US'
    SAID = ['Lock', 'Sleep', 'Logout', 'Task Manager', 'Hibernate', 'Shutdown', 'Reboot', 'Reboot to firmware settings']

    # Nothing here may reach the real session: the actions are a stand-in over the shell's own file, and the commands
    # behind them do nothing, should one be asked anyway
    def install_services(self):
        super().install_services()
        for path, stub in (('common/functions/Session.qml', SESSION), ('common/DemoProbe.qml', PROBE), ('ii/sessionScreen/SessionScreen.qml', SCREEN)):
            self.assertTrue((self.config / 'modules' / path).is_file(), f'{path} has moved: the real one would run')
            (self.config / 'modules' / path).write_text(stub)
        (self.config / 'services/SessionWarnings.qml').write_text(WARNINGS)
        (self.home / 'bin').mkdir()
        for name in ('systemctl', 'loginctl', 'reboot', 'pkill', 'kill', 'hyprctl'):
            (self.home / 'bin' / name).write_text('#!/bin/sh\n')
            (self.home / 'bin' / name).chmod(0o755)

    def run_once(self):
        with mock.patch.dict(os.environ, PATH=f'{self.home / "bin"}:{os.environ["PATH"]}'):
            values = self.run_harness()
        self.buttons, self.warnings, self.clicked = (json.loads(values[name]) for name in ('buttons', 'warnings', 'clicked'))

    def test_each_button_has_its_name_under_it(self):
        self.assertEqual([button['text'] for button in self.buttons], self.SAID)
        for button in self.buttons:
            left, _, right, bottom = button['button']
            self.assertGreaterEqual(button['name'][1], bottom, button)
            self.assertEqual((button['name'][0], button['name'][2]), (left, right), button)
            self.assertFalse(button['cut'], button)

    def test_no_name_runs_into_the_row_below(self):
        above, below = self.buttons[:4], self.buttons[4:]
        self.assertLess(max(button['name'][3] for button in above), min(button['button'][1] for button in below))

    def test_all_of_it_fits_a_small_laptops_screen(self):
        self.assertEqual(len(self.warnings), 2)
        for left, top, right, bottom in [button['name'] for button in self.buttons] + self.warnings:
            self.assertGreaterEqual(min(left, top), 0)
            self.assertLessEqual(right, 1280)
            self.assertLessEqual(bottom, 720)
        self.assertGreater(min(box[1] for box in self.warnings), max(button['name'][3] for button in self.buttons))

    def test_a_click_on_a_name_is_its_buttons(self):
        self.assertEqual(self.clicked, [['suspend'], False])


class SessionNamesInSpanishTest(SessionNamesTest):
    LANGUAGE = 'es_ES'
    SAID = ['Bloquear', 'Suspender', 'Cerrar sesión', 'Administrador de tareas', 'Hibernar', 'Apagar', 'Reiniciar',
            'Reiniciar en los ajustes del firmware']


if __name__ == '__main__':
    unittest.main()
