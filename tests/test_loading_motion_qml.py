#!/usr/bin/env python3
"""The music slider's wave and the loading indicator move on the shared SpinnerClock, in isolated, offscreen
Quickshell (tests/shell_harness.py): the clock ticks only while something on screen moves (a playing wave, a
shown indicator), so a paused player or a hidden indicator never keeps the sidebar redrawing, the indicator
draws its shape on the clock's ticks, and the clock runs at 60 ticks a second only while a loading indicator or the
indeterminate progress bar shows, whose bars run along on it. How the wave and the morph look is motion: check them in the running shell.
Run with: python3 tests/run.py loading_motion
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
import Quickshell

ShellRoot {
    id: harness
    property var users: []
    property var rates: []
    property var barAt: []
    property int paints: 0
    property int shownPaints: 0
    FloatingWindow {
        implicitWidth: 300
        implicitHeight: 100
        Column {
            width: 300
            StyledSlider {
                id: slider
                width: 300
                configuration: StyledSlider.Configuration.Wavy
                animateWave: false
                value: 0.5
            }
            LoadingIndicator {
                id: indicator
                visible: false
                onPainted: harness.paints++
            }
            StyledIndeterminateProgressBar {
                id: bar
                width: 300
                visible: false
            }
        }
    }
    StepTimer {
        id: steps
        property int step: 0
        interval: 300
        running: ForkConfig.ready
        onFired: {
            harness.users.push(SpinnerClock.users);
            harness.rates.push(SpinnerClock.ticksPerSecond);
            switch (step++) {
            case 0: slider.animateWave = true; break;
            case 1: slider.animateWave = false; indicator.visible = true; harness.paints = 0; break;
            case 2: harness.shownPaints = harness.paints; indicator.visible = false; bar.visible = true; break;
            case 3: harness.barAt.push(bar.ms); break;
            case 4: harness.barAt.push(bar.ms); bar.visible = false; break;
            default:
                console.log("TEST seen: " + JSON.stringify({ users: harness.users, rates: harness.rates,
                    shownPaints: harness.shownPaints, barAt: harness.barAt }));
                console.log("TEST load ok: true");
                Qt.quit();
            }
        }
    }
}
'''


class LoadingMotionTest(ShellHarnessTest):
    SHELL = HARNESS

    def run_once(self):
        self.seen = json.loads(self.run_harness()['seen'])

    def test_the_clock_ticks_only_while_a_wave_plays_or_an_indicator_shows(self):
        # Paused and hidden, playing, paused with the indicator shown, the bar shown (twice), all gone.
        self.assertEqual(self.seen['users'], [0, 1, 1, 1, 1, 0])

    # 20 a second steps the morph and the bars' slide; 60 all the time would redraw a playing wave's sidebar 3x as often.
    def test_the_clock_ticks_60_only_while_an_indicator_or_the_bar_shows(self):
        self.assertEqual(self.seen['rates'], [20, 20, 60, 60, 60, 20])

    def test_the_indeterminate_bar_runs_on_the_clock(self):
        self.assertNotEqual(self.seen['barAt'][0], self.seen['barAt'][1], self.seen)

    def test_the_indicator_draws_on_the_clock(self):
        # Shown for 300 ms, about six of the clock's ticks: more than the first show's paint, with room for a busy CI runner.
        self.assertGreaterEqual(self.seen['shownPaints'], 3, self.seen)


if __name__ == '__main__':
    unittest.main()
