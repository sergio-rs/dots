#!/usr/bin/env python3
"""The sidebars' own slide (common/SidebarSlide.qml), in isolated, offscreen Quickshell (tests/shell_harness.py): it
comes in decelerating on the Pixel's shade's curve in about 240 ms and goes out on its own in about 180, the window
staying up until it's at its edge; opened while going (or closed while coming) it turns back from where it is, without a jump, taking only the way left; and with Reduce motion it is
there, and gone, at once. How it looks is by eye.
Run with: python3 tests/run.py sidebar_slide
"""
import json
import unittest

from shell_harness import ShellHarnessTest

HARNESS = '''//@ pragma UseQApplication
//@ pragma Env QT_QUICK_CONTROLS_STYLE=Basic
import qs
import qs.modules.common
import QtQuick
import QtTest
import Quickshell

ShellRoot {
    id: harness
    property bool open: false
    SidebarSlide { id: slide; open: harness.open }
    TestCase { id: test; when: false }
    function log(key, value) {
        console.log("TEST " + key + ": " + JSON.stringify(value));
    }
    // Milliseconds until `done` holds, polled every 5
    function timeUntil(done) {
        const start = Date.now();
        while (!done() && Date.now() - start < 2000)
            test.wait(5);
        return Date.now() - start;
    }
    function sample() {
        open = true;
        test.wait(60);
        const coming = slide.progress;
        const inTime = 60 + timeUntil(() => slide.progress === 1);
        open = false;
        test.wait(60);
        const going = slide.progress;
        const outTime = 60 + timeUntil(() => !slide.shown);
        // Back while going: from where it is, then in again
        open = true;
        timeUntil(() => slide.progress === 1);
        open = false;
        test.wait(100);
        const before = slide.progress;
        open = true;
        const turned = slide.progress;
        test.wait(30);
        const after = slide.progress;
        const backTime = 30 + timeUntil(() => slide.progress === 1);
        open = false;
        timeUntil(() => !slide.shown);
        return { coming, inTime, going, outTime, before, turned, after, backTime };
    }
    Timer {
        interval: 300
        running: Config.ready && ForkConfig.ready
        onTriggered: {
            log("motion", sample());
            ForkConfig.options.appearance.reducedMotion = true;
            test.wait(50);
            open = true;
            test.wait(20);
            const reducedIn = slide.progress;
            open = false;
            test.wait(20);
            log("reduced", { reducedIn, reducedOut: slide.shown });
            log("load ok", true);
            Qt.quit();
        }
    }
}
'''


class SidebarSlideTest(ShellHarnessTest):
    SHELL = HARNESS

    def run_once(self):
        values = self.run_harness()
        self.motion = json.loads(values['motion'])
        self.reduced = json.loads(values['reduced'])

    # In about 240 ms, quicker than the Pixel 10a's shade (380) as a desktop's sidebar must feel immediate (DESIGN.md,
    # "Motion"), on the shade's curve, which starts slow: 60 ms in is under a quarter of the way
    def test_it_comes_in_at_a_desktops_pace(self):
        self.assertTrue(0 < self.motion['coming'] < 0.25, self.motion)
        self.assertTrue(200 <= self.motion['inTime'] <= 330, self.motion)

    # Out in about 180 ms (the shade's 320 was slower), and the window up until it's at its edge
    def test_it_goes_out_at_a_desktops_pace(self):
        self.assertTrue(0 < self.motion['going'] < 1, self.motion)
        self.assertTrue(150 <= self.motion['outTime'] <= 260, self.motion)

    def test_opened_while_going_it_turns_back_from_where_it_is(self):
        before, turned, after = self.motion['before'], self.motion['turned'], self.motion['after']
        self.assertTrue(0 < before < 1, self.motion)
        self.assertAlmostEqual(turned, before, delta=0.02, msg=self.motion)
        self.assertGreater(after, turned, self.motion)

    # Turned back a quarter of the way from its place, it takes a fraction of the full time back, not all of it
    def test_turned_back_it_takes_only_the_way_left(self):
        self.assertLess(self.motion['backTime'], 210, self.motion)

    def test_reduce_motion_puts_it_there_and_takes_it_away_at_once(self):
        self.assertEqual((self.reduced['reducedIn'], self.reduced['reducedOut']), (1, False), self.reduced)


if __name__ == '__main__':
    unittest.main()
