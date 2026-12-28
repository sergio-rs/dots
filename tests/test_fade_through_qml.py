#!/usr/bin/env python3
"""One view giving way to another (FadeThrough), in isolated, offscreen Quickshell (tests/shell_harness.py):
what shows changes only once the last has faded out, and afterwards the target is whole again with no
transform left on it; cut(), for what typing changed, swaps at once and only fades in, and Reduce motion keeps that
fade. How it looks is motion, which offscreen can't show: check it in the running shell.
Run with: python3 tests/run.py fade_through
"""
import json
import unittest

from shell_harness import ShellHarnessTest

HARNESS = '''//@ pragma UseQApplication
import qs
import qs.modules.common
import qs.modules.common.widgets
import QtQuick
import Quickshell

ShellRoot {
    id: harness
    property var seen: ({ swaps: [] })
    FloatingWindow {
        implicitWidth: 200
        implicitHeight: 200
        Rectangle { id: page; width: 100; height: 100 }
    }
    FadeThrough {
        id: change
        target: page
        onSwap: harness.seen.swaps.push({ opacity: page.opacity, transforms: page.transform.length })
        onStopped: {
            harness.seen.after = { opacity: page.opacity, transforms: page.transform.length };
            console.log("TEST seen: " + JSON.stringify(harness.seen));
            console.log("TEST load ok: true");
            Qt.quit();
        }
    }
    Timer {
        interval: 100
        running: ForkConfig.ready
        onTriggered: {
            harness.seen.before = { opacity: page.opacity, transforms: page.transform.length };
            change.restart();
        }
    }
}
'''


class FadeThroughTest(ShellHarnessTest):
    SHELL = HARNESS

    def run_once(self):
        self.seen = json.loads(self.run_harness()['seen'])

    def test_what_shows_changes_once_the_last_has_faded_out(self):
        self.assertEqual(self.seen['swaps'], [{'opacity': 0, 'transforms': 1}])

    # A transform left on stops Qt snapping text to whole pixels, and a page left faded would be a blank tab.
    def test_the_target_is_whole_and_untransformed_before_and_after(self):
        self.assertEqual(self.seen['before'], {'opacity': 1, 'transforms': 0})
        self.assertEqual(self.seen['after'], {'opacity': 1, 'transforms': 0})


CUT_HARNESS = '''//@ pragma UseQApplication
import qs
import qs.modules.common
import qs.modules.common.widgets
import QtQuick
import Quickshell

ShellRoot {
    id: harness
    property var seen: ({ swaps: [] })
    FloatingWindow {
        implicitWidth: 200
        implicitHeight: 200
        Rectangle { id: page; width: 100; height: 100 }
    }
    FadeThrough {
        id: change
        target: page
        onSwap: harness.seen.swaps.push({ opacity: page.opacity, transforms: page.transform.length })
    }
    Timer {
        id: start
        interval: 100
        running: ForkConfig.ready
        onTriggered: {
            change.cut();
            harness.seen.swapsAtOnce = harness.seen.swaps.length;
            midway.start();
        }
    }
    Timer {
        id: midway
        interval: 20
        onTriggered: {
            harness.seen.midway = { opacity: page.opacity, transforms: page.transform.length };
            end.start();
        }
    }
    Timer {
        id: end
        interval: 400
        onTriggered: {
            harness.seen.after = { opacity: page.opacity, transforms: page.transform.length };
            console.log("TEST seen: " + JSON.stringify(harness.seen));
            console.log("TEST load ok: true");
            Qt.quit();
        }
    }
}
'''


class FadeThroughCutTest(ShellHarnessTest):
    SHELL = CUT_HARNESS
    CONFIG = {'appearance': {'reducedMotion': True}}

    def run_once(self):
        self.seen = json.loads(self.run_harness()['seen'])

    # An action from the keyboard doesn't wait on the last view's fade out.
    def test_typing_swaps_at_once_without_fading_out(self):
        self.assertEqual(self.seen['swapsAtOnce'], 1)
        self.assertEqual(self.seen['swaps'], [{'opacity': 1, 'transforms': 0}])

    # Reduce motion drops travel, not fades: 20 ms into a 150 ms fade the view is still coming in, and never rises.
    def test_the_next_fades_in_with_reduce_motion_and_no_rise(self):
        self.assertGreater(self.seen['midway']['opacity'], 0, self.seen)
        self.assertLess(self.seen['midway']['opacity'], 1, self.seen)
        self.assertEqual(self.seen['midway']['transforms'], 0)
        self.assertEqual(self.seen['after'], {'opacity': 1, 'transforms': 0})


if __name__ == '__main__':
    unittest.main()
