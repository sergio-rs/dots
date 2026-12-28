#!/usr/bin/env python3
"""Reduce motion (Tokens.motion.reduced) against what the system asks for and what is chosen in Settings > General >
Accessibility, in isolated, offscreen Quickshell (tests/shell_harness.py) with a stand-in `gsettings` that answers from
two files in the test's own home: the system's preference is followed by default, in either of its keys and as it
changes, a choice made in Settings wins either way, and a fork.json from when it was a switch keeps it on.
Run with: python3 tests/run.py reduce_motion
"""
import json
import os
import unittest
from unittest import mock

from shell_harness import ShellHarnessTest

HARNESS = '''//@ pragma UseQApplication
//@ pragma Env QT_QUICK_CONTROLS_STYLE=Basic
import qs
import qs.modules.common
import qs.modules.common.widgets
import qs.modules.settings
import QtQuick
import Quickshell
import Quickshell.Io

ShellRoot {
    id: harness
    property var seen: ({})
    function all(item, test, out) {
        out = out ?? [];
        for (const child of item.children) {
            if (test(child))
                out.push(child);
            harness.all(child, test, out);
        }
        return out;
    }
    readonly property Item choice: harness.all(page, c => c.about === "Reduce motion" && c.currentValue !== undefined)[0] ?? null
    function pick(label) {
        harness.all(harness.choice, c => c.label === label && c.clicked !== undefined)[0].clicked();
        return [harness.choice.currentValue, Tokens.motion.reduced];
    }
    FloatingWindow {
        implicitWidth: 700
        implicitHeight: 900
        GeneralConfig { id: page; anchors.fill: parent }
    }
    Process { // As GNOME's Settings does it: the key changes, and dconf writes its file
        id: system
        command: ["sh", "-c", 'echo "$1" > "$HOME/reduced-motion"; date +%N > "$XDG_CONFIG_HOME/dconf/user"', "sh", "'reduce'"]
    }
    property int step: 0
    readonly property var steps: [
        () => SystemMotion.reduced === (Quickshell.env("ASKS_FOR_LESS") === "1"), // The system has answered
        () => {
            harness.seen.atFirst = [harness.choice.currentValue, Tokens.motion.reduced];
            if (Quickshell.env("ASKS_FOR_LESS") === "1")
                return;
            system.running = true;
        },
        () => SystemMotion.reduced,
        () => {
            harness.seen.systemChanged = [harness.choice.currentValue, Tokens.motion.reduced];
            harness.seen.off = harness.pick("Off");
            harness.seen.on = harness.pick("On");
            harness.seen.system = harness.pick("System");
            ForkConfig.options.appearance.shrinkOnPress = true; // Any other setting, which writes the file
            harness.pick(harness.seen.atFirst[0] === "on" ? "On" : "Off");
        },
        () => {
            console.log("TEST seen: " + JSON.stringify(harness.seen));
            console.log("TEST load ok: true");
            Qt.quit();
        }
    ]
    StepTimer {
        interval: 200
        running: Config.ready && ForkConfig.ready
        onFired: {
            if (harness.steps[harness.step]() !== false)
                harness.step++;
        }
    }
}
'''


class ReduceMotionTest(ShellHarnessTest):
    SHELL = HARNESS
    LANGUAGE = 'en_US'  # The page lists the languages there are
    TIMEOUT = 30
    REDUCED_MOTION = "'no-preference'"
    ANIMATIONS = 'true'
    ASKS_FOR_LESS = False

    def run_once(self):
        tools = self.home / 'bin'
        tools.mkdir()
        (tools / 'gsettings').write_text('#!/bin/sh\n[ "$1" = get ] && cat "$HOME/$3"\n')
        (tools / 'gsettings').chmod(0o755)
        (self.home / 'reduced-motion').write_text(self.REDUCED_MOTION + '\n')
        (self.home / 'enable-animations').write_text(self.ANIMATIONS + '\n')
        (self.home / 'config/dconf').mkdir()
        (self.home / 'config/dconf/user').write_text('0')
        with mock.patch.dict(os.environ, {'PATH': f'{tools}:{os.environ["PATH"]}', 'ASKS_FOR_LESS': '1' if self.ASKS_FOR_LESS else '0'}):
            self.seen = json.loads(self.run_harness()['seen'])
        self.written = json.loads((self.home / 'config/illogical-impulse/fork.json').read_text())['appearance']

    def test_it_follows_the_system_by_default(self):
        self.assertEqual(self.seen['atFirst'], ['system', self.ASKS_FOR_LESS])

    def test_a_change_of_the_systems_shows_while_the_shell_runs(self):
        self.assertEqual(self.seen['systemChanged'], ['system', True])

    def test_a_choice_made_here_wins(self):
        self.assertEqual(self.seen['off'], ['off', False], 'with the system asking for less')
        self.assertEqual(self.seen['on'], ['on', True])
        self.assertEqual(self.seen['system'], ['system', True])

    def test_the_choice_is_kept(self):
        self.assertEqual((self.written['reducedMotion'], self.written['motionFromSystem']), (False, False))


class ReducedByTheSystemTest(ReduceMotionTest):
    REDUCED_MOTION = "'reduce'"
    ASKS_FOR_LESS = True


class ReducedByTheOlderKeyTest(ReduceMotionTest):
    ANIMATIONS = 'false'
    ASKS_FOR_LESS = True


class OldSwitchTest(ReduceMotionTest):
    """A fork.json from when Reduce motion was a switch, with it on: every key the shell knew then, and no other."""
    CONFIG = {'appearance': {'reducedMotion': True, 'shrinkOnPress': False, 'motionScheme': 'expressive'}}

    def test_it_follows_the_system_by_default(self):
        self.assertEqual(self.seen['atFirst'], ['on', True], 'turned on before, it stays on')

    def test_a_change_of_the_systems_shows_while_the_shell_runs(self):
        self.assertEqual(self.seen['systemChanged'], ['on', True])

    def test_the_choice_is_kept(self):
        self.assertEqual((self.written['reducedMotion'], self.written['shrinkOnPress']), (True, True))


if __name__ == '__main__':
    unittest.main()
