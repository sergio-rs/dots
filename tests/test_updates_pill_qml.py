#!/usr/bin/env python3
"""The bar's Updates pill in isolated, offscreen Quickshell (tests/shell_harness.py): there only while updates wait or
are being applied, how many, neutral, amber or red by how much they press (SystemUpdates.severity), and gone when turned
off in Settings. It says too what an update left behind: a key while it waits for the password, a failure, a restart, and
a check until its card has shown what was updated. A click pins its card, a right click checks again. No package manager is asked.
Run with: python3 tests/run.py updates_pill
"""
import json
import unittest

from shell_harness import ShellHarnessTest

HARNESS = '''//@ pragma UseQApplication
//@ pragma Env QT_QUICK_CONTROLS_STYLE=Basic
import qs.services
import qs.modules.common
import qs.modules.common.functions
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
        console.log("TEST " + key + ": " + JSON.stringify({ visible: pill.visible, ring: harness.find(pill, "updates:ring").visible, symbol: harness.find(pill, "updates:icon").icon, count: count.visible ? count.text : "", icon: colour(harness.find(pill, "updates:icon")),
            text: colour(count) }));
    }
    function updates(names) {
        return names.map(name => ({ name, oldVer: "1-1", newVer: "2-1" }));
    }
    function end(kind, seen) {
        SystemUpdates.outcome = { kind, seen, at: 1, packages: [], left: [], why: { kind: "", name: "", other: "" } };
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
                SystemUpdates.run = { at: 1, packages: [], checked: {} };
                SystemUpdates.alive = true;
                SystemUpdates.pacman.succeed([]);
                SystemUpdates.aur.succeed([]);
            } else if (step === 4) {
                harness.say("being applied, none left to list");
                SystemUpdates.step = Object.assign({}, UpdateLog.start, { kind: "installing", name: "linux", done: 12, total: 53 });
                harness.say("installing the twelfth of 53");
                SystemUpdates.run = null;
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
                SystemUpdates.pacman.succeed([]);
                harness.end("failed", false);
            } else if (step === 7) {
                harness.say("failed");
                harness.end("unknown", false);
                harness.say("cut off");
                SystemUpdates.outcome = null;
                SystemUpdates.run = { at: 1, packages: [], checked: {} };
                PolkitService.flow = { message: "Authentication is needed to run `/usr/bin/pacman' as the super user" };
                PolkitService.active = true;
                harness.say("waiting for the password");
                PolkitService.active = false;
                SystemUpdates.run = null;
                SystemUpdates.restart = { kind: "kernel", running: "1", installed: "" };
            } else if (step === 8) {
                harness.say("a restart needed");
                SystemUpdates.pacman.succeed(harness.many(2));
                harness.say("a restart needed with updates waiting");
                SystemUpdates.pacman.succeed([]);
                SystemUpdates.restart = null;
                harness.end("done", false);
            } else if (step === 9) {
                harness.say("done");
                harness.card.active = true;
                SystemUpdates.outcome = null;
            } else if (step === 10) {
                harness.say("nothing left, its card still open");
                harness.card.active = false;
                harness.end("done", true);
            } else if (step === 11) {
                harness.say("done and seen");
                SystemUpdates.settingsFiles = ["/etc/a.pacnew"];
                SystemUpdates.pacman.clear();
                SystemUpdates.pacman.fail("unreachable", "");
            } else if (step === 12) {
                harness.say("only settings files and a failed check");
                SystemUpdates.settingsFiles = [];
                SystemUpdates.pacman.succeed(harness.many(3));
                ForkConfig.options.bar.updates.enable = false; // Settings → Bar → System updates
            } else if (step === 13) {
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
        # Nothing here may ask this machine: a check only counts
        service = self.config / 'services/SystemUpdates.qml'
        text = service.read_text()
        for old, new in (('    function refresh() {\n', '    property int asked: 0\n    function refresh() {\n        root.asked++;\n        return;\n'),):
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
                self.assertEqual(self.values[state], {'visible': True, 'ring': False, 'symbol': 'deployed_code_update', 'count': count, 'icon': colour, 'text': colour})

    def test_it_stays_while_they_are_applied_and_goes_once_done(self):
        applying = self.values['being applied, none left to list']
        self.assertEqual((applying['visible'], applying['count']), (True, '1'))  # The last left, the AUR's
        self.assertFalse(self.values['applied']['visible'])

    def test_while_they_are_applied_a_ring_turns_and_it_says_how_far(self):
        self.assertTrue(self.values['being applied, none left to list']['ring'])
        step = self.values['installing the twelfth of 53']
        self.assertEqual((step['ring'], step['count'], step['text']), (True, '12/53', 'onSurfaceVariant'))
        self.assertFalse(self.values['applied']['ring'])

    def test_with_none_waiting_it_says_what_an_update_left(self):
        for state, symbol, colour in (('failed', 'deployed_code_alert', 'error'), ('cut off', 'deployed_code_alert', 'warning'), ('a restart needed', 'restart_alt', 'warning'), ('done', 'check', 'onSurfaceVariant'),
                                      ('nothing left, its card still open', 'deployed_code_update', 'onSurfaceVariant')):
            with self.subTest(state):
                self.assertEqual({key: self.values[state][key] for key in ('visible', 'symbol', 'icon', 'count')}, {'visible': True, 'symbol': symbol, 'icon': colour, 'count': ''})

    def test_a_key_takes_the_rings_place_while_it_waits_for_the_password(self):
        state = self.values['waiting for the password']
        self.assertEqual({key: state[key] for key in ('visible', 'symbol', 'icon', 'ring')}, {'visible': True, 'symbol': 'key', 'icon': 'onSurfaceVariant', 'ring': False})

    def test_updates_waiting_go_before_a_restart(self):
        state = self.values['a restart needed with updates waiting']
        self.assertEqual((state['symbol'], state['count']), ('deployed_code_update', '2'))

    def test_it_goes_with_nothing_left_to_say(self):
        for state in ('done and seen', 'only settings files and a failed check'):
            with self.subTest(state):
                self.assertFalse(self.values[state]['visible'])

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
