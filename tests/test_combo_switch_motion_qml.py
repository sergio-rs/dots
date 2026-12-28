#!/usr/bin/env python3
"""The combo box's menu and the switch's thumb on the fork's motion, in isolated, offscreen Quickshell
(tests/shell_harness.py). The menu grows out of its control from 95% as it fades in, leaves on a fade only and
quicker than it came, turns round from where it is when asked back on its way out, and with Reduce motion keeps its
fade and drops the grow. The thumb grows while held and lets go quicker, its middle still as it grows, and with
Reduce motion it is instant. How either looks is by eye.
Run with: python3 tests/run.py combo_switch_motion
"""
import json
import unittest

from shell_harness import ShellHarnessTest

HARNESS = '''//@ pragma UseQApplication
//@ pragma Env QT_QUICK_CONTROLS_STYLE=Basic
import qs
import qs.modules.common
import qs.modules.common.widgets
import QtQuick
import QtTest
import Quickshell

ShellRoot {
    FloatingWindow {
        implicitWidth: 400
        implicitHeight: 400
        StyledComboBox { id: combo; width: 240; model: ["Inbox", "Dots", "Homeserver"]; currentIndex: 1 }
        StyledSwitch { id: toggle; y: 300 }
    }
    TestCase { id: test; when: false }
    function log(key, value) {
        console.log("TEST " + key + ": " + JSON.stringify(value));
    }
    function menu() {
        return { opacity: combo.popup.opacity, scale: combo.popup.scale, visible: combo.popup.visible };
    }
    function thumb() {
        const t = toggle.indicator;
        return { width: t.width, middle: t.x + t.width / 2 };
    }
    // Milliseconds until `done` holds, polled every 5
    function timeUntil(done) {
        const start = Date.now();
        while (!done() && Date.now() - start < 2000)
            test.wait(5);
        return Date.now() - start;
    }
    function sample() {
        combo.popup.open();
        test.wait(40);
        const opening = menu();
        const openTime = 40 + timeUntil(() => combo.popup.opacity === 1 && combo.popup.scale === 1);
        combo.popup.close();
        test.wait(40);
        const closing = menu();
        const closeTime = 40 + timeUntil(() => !combo.popup.visible);
        combo.popup.open();
        test.wait(40);
        const reopening = menu(); // A cold open again, after the last one ended
        combo.popup.close();
        test.wait(20); // Well inside the exit, so the menu is still on its way out
        const before = menu();
        combo.popup.open();
        test.wait(5);
        const turned = menu();
        timeUntil(() => combo.popup.opacity === 1);
        combo.popup.close();
        timeUntil(() => !combo.popup.visible);

        const rest = thumb();
        toggle.down = true;
        test.wait(40);
        const growing = thumb();
        const pressTime = 40 + timeUntil(() => Math.abs(toggle.indicator.width - 28 * toggle.scale) < 0.01);
        toggle.down = false;
        const releaseTime = timeUntil(() => Math.abs(toggle.indicator.width - rest.width) < 0.01);
        return { opening, openTime, closing, closeTime, reopening, before, turned, rest, growing, pressTime, releaseTime };
    }
    Timer {
        interval: 300
        running: Config.ready && ForkConfig.ready
        onTriggered: {
            log("motion", sample());
            ForkConfig.options.appearance.reducedMotion = true;
            test.wait(50);
            log("reduced", sample());
            log("load ok", true);
            Qt.quit();
        }
    }
}
'''


class ComboSwitchMotionTest(ShellHarnessTest):
    SHELL = HARNESS

    def run_once(self):
        values = self.run_harness()
        self.motion = json.loads(values['motion'])
        self.reduced = json.loads(values['reduced'])

    def test_the_menu_grows_from_95_percent_as_it_fades_in(self):
        for opening in self.motion['opening'], self.motion['reopening']:
            self.assertTrue(0 < opening['opacity'] < 1, opening)
            self.assertTrue(0.95 <= opening['scale'] < 1, opening)

    def test_the_menu_leaves_on_a_fade_only_quicker_than_it_came(self):
        closing = self.motion['closing']
        self.assertEqual(closing['scale'], 1)
        self.assertTrue(0 < closing['opacity'] < 1, closing)
        self.assertLess(self.motion['closeTime'], self.motion['openTime'])

    def test_the_menu_asked_back_on_its_way_out_turns_round(self):
        before, turned = self.motion['before'], self.motion['turned']
        self.assertGreater(before['opacity'], 0)
        self.assertGreaterEqual(turned['opacity'], before['opacity'])  # Not from nothing again
        self.assertGreaterEqual(turned['scale'], before['scale'])  # Nor from 95%

    def test_reduce_motion_keeps_the_menus_fade_and_drops_its_grow(self):
        for opening in self.reduced['opening'], self.reduced['reopening']:
            self.assertTrue(0 < opening['opacity'] < 1, opening)
            self.assertEqual(opening['scale'], 1)

    def test_the_thumb_grows_while_held_with_its_middle_still(self):
        rest, growing = self.motion['rest'], self.motion['growing']
        self.assertGreater(growing['width'], rest['width'])
        self.assertAlmostEqual(growing['middle'], rest['middle'], delta=0.5)

    def test_the_thumb_lets_go_quicker_than_it_grows(self):
        self.assertLess(self.motion['releaseTime'], self.motion['pressTime'])

    def test_reduce_motion_makes_the_thumb_instant(self):
        self.assertAlmostEqual(self.reduced['growing']['width'], 28, delta=0.01)  # Held at once
        self.assertLess(self.reduced['releaseTime'], 30)


if __name__ == '__main__':
    unittest.main()
