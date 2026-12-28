#!/usr/bin/env python3
"""How often the shell reads where the song is (MprisController.position), in isolated, offscreen Quickshell against a
fake MPRIS player (tests/fake_mpris.py): on each of the SpinnerClock's ticks while a wave moves beside it, and once a
second otherwise, even while something else ticks the clock (a ring in the bar turns for as long as a pull request's
checks run). Skipped without dbus-daemon or python-dbus.
Run with: python3 tests/run.py playback_clock
"""
import os
import shutil
import subprocess
import sys
import time
import unittest
from pathlib import Path
from unittest import mock

from bar_fakes import private_bus
from shell_harness import ShellHarnessTest, SOURCE

HARNESS = '''//@ pragma UseQApplication
//@ pragma Env QT_QUICK_CONTROLS_STYLE=Basic
import qs.services
import qs.modules.common
import qs.modules.common.widgets
import QtQuick
import Quickshell

ShellRoot {
    id: harness
    property int step: 0
    property int reads: 0
    property int ticks: 0
    Connections {
        target: MprisController
        function onPositionChanged() { harness.reads++; }
    }
    Connections {
        target: SpinnerClock
        function onTicksChanged() { harness.ticks++; }
    }
    FloatingWindow {
        implicitWidth: 300
        implicitHeight: 100
        SpinnerRing { visible: harness.step > 0 }
        WavyLine {
            width: 300
            height: 24
            running: harness.step === 2
        }
    }
    StepTimer {
        interval: 2000
        running: Config.ready && ForkConfig.ready && MprisController.isPlaying
        onFired: {
            console.log("TEST " + ["still", "ring", "wave"][harness.step] + ": " + harness.reads + " " + harness.ticks);
            harness.reads = harness.ticks = 0;
            if (++harness.step === 3) {
                console.log("TEST load ok: true");
                Qt.quit();
            }
        }
    }
}
'''


@unittest.skipUnless(shutil.which('dbus-daemon'), 'dbus-daemon is required')
class PlaybackClockTest(ShellHarnessTest):
    SHELL = HARNESS

    def install_services(self):
        super().install_services()
        shutil.copy(SOURCE / 'services/MprisController.qml', self.config / 'services/MprisController.qml')

    def run_once(self):
        try:
            import dbus  # noqa: F401
            import gi  # noqa: F401
        except ImportError:
            self.skipTest('python-dbus and PyGObject are required for the fake player')
        bus, address = private_bus(self.scratch)
        self.addCleanup(bus.kill)
        patch = mock.patch.dict(os.environ, {'DBUS_SESSION_BUS_ADDRESS': address})
        patch.start()
        self.addCleanup(patch.stop)
        time.sleep(0.5)
        player = subprocess.Popen([sys.executable, str(Path(__file__).parent / 'fake_mpris.py'), ''], env=dict(os.environ))
        self.addCleanup(player.kill)
        time.sleep(1)
        values = self.run_harness()
        self.reads, self.ticks = ({step: int(values[step].split()[i]) for step in ('still', 'ring', 'wave')} for i in (0, 1))

    def test_a_ring_turning_doesnt_read_the_position(self):
        self.assertGreater(self.ticks['ring'], 10, 'the ring never turned')
        self.assertLessEqual(self.reads['ring'], 4, self.reads)  # One a second, and room for a late tick

    def test_a_wave_moving_reads_it_on_the_clocks_ticks(self):
        self.assertGreater(self.reads['wave'], 10, self.reads)


if __name__ == '__main__':
    unittest.main()
