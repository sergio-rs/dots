#!/usr/bin/env python3
"""Tooltips (StyledToolTipContent) in isolated, offscreen Quickshell (tests/shell_harness.py), as Emil Kowalski's rule
has them: the first of a run waits, so a pointer passing over shows none, then grows from 96% as it fades in; the next,
shown while one is up or a moment after, is there at once; long after, the first of a new run waits again.
Run with: python3 tests/run.py tooltip_run
"""
import json
import unittest

from shell_harness import ShellHarnessTest

HARNESS = '''//@ pragma UseQApplication
import qs
import qs.modules.common
import qs.modules.common.widgets
import QtQuick
import QtTest
import Quickshell

ShellRoot {
    FloatingWindow {
        implicitWidth: 400
        implicitHeight: 200
        StyledToolTipContent { id: first; text: "Play" }
        StyledToolTipContent { id: second; y: 60; text: "Next" }
        StyledToolTipContent { id: held; y: 120; text: "42%"; waits: false }
        StyledToolTipContent { id: under; x: 200; text: "Tray"; below: true }
    }
    TestCase { id: test; when: false }
    function drawn(tip) {
        return tip.children[0].opacity;
    }
    function scale(tip) {
        return tip.children[0].transform[0].xScale;
    }
    function log(key, value) {
        console.log("TEST " + key + ": " + JSON.stringify(value));
    }
    Timer {
        interval: 100
        running: ForkConfig.ready
        onTriggered: {
            first.shown = true;
            const atOnce = drawn(first);
            test.wait(Tokens.motion.tooltipDelay - 100);
            const beforeDelay = drawn(first);
            while (!first.drawn)
                test.wait(5);
            log("first", {atOnce, beforeDelay, starting: [drawn(first), scale(first)]});
            test.wait(400);
            log("first settled", [drawn(first), scale(first)]);
            first.shown = false;
            test.wait(30);
            log("first leaving", drawn(first));
            test.wait(20);
            second.shown = true;
            log("next", [drawn(second), scale(second)]);
            second.shown = false;
            test.wait(1000);

            first.shown = true;
            test.wait(Tokens.motion.tooltipDelay + 300);
            second.shown = true; // The next one's hover comes before the last one's ends
            first.shown = false;
            log("overlapping", drawn(second));
            second.shown = false;
            test.wait(1000);

            first.shown = true; // A pointer passing over the first on its way to the second
            test.wait(100);
            second.shown = true;
            first.shown = false;
            log("passing over", drawn(second));
            second.shown = false;
            test.wait(1000);

            first.shown = true;
            log("cold", drawn(first));
            first.shown = false;
            test.wait(1000);

            held.shown = true;
            log("held", [held.drawn, drawn(held)]);
            held.shown = false;
            test.wait(1000);
            const grow = under.children[0].transform[0];
            log("origin", {under: grow.origin.y, over: first.children[0].transform[0].origin.y, height: under.children[0].height});
            console.log("TEST load ok: true");
            Qt.quit();
        }
    }
}
'''


class TooltipRunTest(ShellHarnessTest):
    SHELL = HARNESS

    def run_once(self):
        self.values = {key: json.loads(value) for key, value in self.run_harness().items() if key != 'load ok'}

    def test_the_first_waits_then_grows_and_fades_in(self):
        first = self.values['first']
        self.assertEqual([first['atOnce'], first['beforeDelay']], [0, 0], 'nothing shows before the delay')
        self.assertEqual(first['starting'], [0, 0.96], 'once drawn, it starts from 96% and clear')
        self.assertEqual(self.values['first settled'], [1, 1])

    def test_the_next_of_a_run_is_there_at_once(self):
        self.assertEqual(self.values['next'], [1, 1], 'a moment after the last one went')
        self.assertEqual(self.values['overlapping'], 1, 'shown before the last one has gone')

    def test_the_first_fades_out_quicker(self):
        self.assertTrue(0 < self.values['first leaving'] < 1, self.values['first leaving'])

    def test_one_its_own_gesture_shows_is_drawn_at_once(self):
        self.assertEqual(self.values['held'], [True, 1], "a slider's value while it's held doesn't wait")

    def test_it_grows_from_the_side_its_trigger_is_on(self):
        origin = self.values['origin']
        self.assertEqual([origin['under'], origin['over']], [0, origin['height']], 'top edge under its trigger, bottom edge over it')

    def test_a_pointer_passing_over_starts_no_run(self):
        self.assertEqual(self.values['passing over'], 0, 'the first was never drawn, so the next still waits')
        self.assertEqual(self.values['cold'], 0, 'long after, the first of a new run waits again')


if __name__ == '__main__':
    unittest.main()
