#!/usr/bin/env python3
"""The bar's Updates pill in isolated, offscreen Quickshell (tests/shell_harness.py): there only while updates wait or
are being applied, how many, neutral, amber or red by how much they press (SystemUpdates.severity), and gone when turned
off in Settings. A click pins its card, a right click checks again. No package manager is asked.
Run with: python3 tests/run.py updates_pill
"""
import json
import unittest

from shell_harness import ShellHarnessTest

HARNESS = '''//@ pragma UseQApplication
//@ pragma Env QT_QUICK_CONTROLS_STYLE=Basic
import qs.services
import qs.modules.common
import qs.modules.ii.bar.updates
import QtQuick
import Quickshell

ShellRoot {
    id: harness
    FloatingWindow {
        implicitWidth: 600
        implicitHeight: 40
        UpdatesBar { id: pill }
    }
    readonly property var card: pill.children.find(child => child.hoverTarget !== undefined)
    function find(item, name) {
        for (const child of item.children) {
            const found = child.objectName === name ? child : harness.find(child, name);
            if (found)
                return found;
        }
        return null;
    }
    function say(key) {
        const colour = item => ["error", "warning", "onSurfaceVariant"].find(name => String(item.color) === String(Tokens.color[name])) ?? String(item.color);
        const count = harness.find(pill, "updates:count");
        console.log("TEST " + key + ": " + JSON.stringify({ visible: pill.visible, ring: harness.find(pill, "updates:ring").visible, count: count.text, icon: colour(harness.find(pill, "updates:icon")),
            text: colour(count) }));
    }
    function updates(names) {
        return names.map(name => ({ name, oldVer: "1-1", newVer: "2-1" }));
    }
    function many(count) {
        return harness.updates(Array.from({ length: count }, (_, i) => "pkg" + i));
    }

    property int step: 0
    StepTimer {
        interval: 400 // Past the pill's own ease as it comes and goes
        running: Config.ready && ForkConfig.ready
        onFired: {
            const step = harness.step++;
            if (step === 0) {
                harness.say("none");
                SystemUpdates.pacman.succeed(harness.many(3));
            } else if (step === 1) {
                harness.say("a few");
                SystemUpdates.aur.succeed(harness.updates(["aur-one"]));
            } else if (step === 2) {
                harness.say("one from the AUR");
                SystemUpdates.pacman.succeed(harness.updates(["linux"]));
            } else if (step === 3) {
                harness.say("a kernel");
                SystemUpdates.applying = true;
                SystemUpdates.pacman.succeed([]);
                SystemUpdates.aur.succeed([]);
            } else if (step === 4) {
                harness.say("being applied, none left to list");
                SystemUpdates.step = { kind: "installing", name: "linux", done: 12, total: 53 };
                harness.say("installing the twelfth of 53");
                SystemUpdates.applying = false;
            } else if (step === 5) {
                harness.say("applied");
                SystemUpdates.pacman.succeed(harness.many(1200));
            } else if (step === 6) {
                harness.say("many");
                pill.clicked();
                const pinned = [harness.card.pinned];
                pill.clicked();
                pinned.push(harness.card.pinned);
                console.log("TEST pinned: " + JSON.stringify(pinned));
                pill.altAction();
                console.log("TEST checks asked: " + SystemUpdates.asked);
                ForkConfig.options.bar.updates.enable = false; // Settings → Bar → System updates
            } else if (step === 7) {
                harness.say("turned off");
                console.log("TEST load ok: true");
                Qt.quit();
            }
        }
    }
}
'''


class UpdatesPillTest(ShellHarnessTest):
    SHELL = HARNESS
    CONFIG = {'updates': {'enableCheck': False}, 'bar': {'updates': {'enable': True}}}
    KEPT_SERVICES = ShellHarnessTest.KEPT_SERVICES + ('SystemUpdates.qml',)

    def run_once(self):
        # Nothing here may upgrade or ask this machine: applying is a plain flag, and a check only counts
        service = self.config / 'services/SystemUpdates.qml'
        text = service.read_text()
        for old, new in (('property alias applying: applyProc.running', 'property bool applying: false\n    property int asked: 0'),
                         ('        root.refreshPacman();\n        root.refreshAur();\n    }\n\n    // Runs the actual', '        root.asked++;\n    }\n\n    // Runs the actual')):
            self.assertEqual(text.count(old), 1, old)
            text = text.replace(old, new)
        service.write_text(text)
        self.stub_bar_popups(up=False)
        self.values = {key: json.loads(value) for key, value in self.run_harness().items()}

    def test_with_none_waiting_it_is_not_there(self):
        self.assertFalse(self.values['none']['visible'])

    def test_how_many_wait_coloured_by_how_much_they_press(self):
        for state, count, colour in (('a few', '3', 'onSurfaceVariant'), ('one from the AUR', '4', 'warning'), ('a kernel', '2', 'error')):
            with self.subTest(state):
                self.assertEqual(self.values[state], {'visible': True, 'ring': False, 'count': count, 'icon': colour, 'text': colour})

    def test_it_stays_while_they_are_applied_and_goes_once_done(self):
        applying = self.values['being applied, none left to list']
        self.assertEqual((applying['visible'], applying['count']), (True, '1'))  # The last left, the AUR's
        self.assertFalse(self.values['applied']['visible'])

    def test_while_they_are_applied_a_ring_turns_and_it_says_how_far(self):
        self.assertTrue(self.values['being applied, none left to list']['ring'])
        step = self.values['installing the twelfth of 53']
        self.assertEqual((step['ring'], step['count'], step['text']), (True, '12/53', 'onSurfaceVariant'))
        self.assertFalse(self.values['applied']['ring'])

    def test_past_999_it_says_999_plus(self):
        self.assertEqual(self.values['many']['count'], '999+')

    def test_a_click_pins_its_card_and_the_next_closes_it(self):
        self.assertEqual(self.values['pinned'], [True, False])

    def test_a_right_click_checks_again(self):
        self.assertEqual(self.values['checks asked'], 1)

    def test_turned_off_it_is_not_there(self):
        self.assertFalse(self.values['turned off']['visible'])


if __name__ == '__main__':
    unittest.main()
