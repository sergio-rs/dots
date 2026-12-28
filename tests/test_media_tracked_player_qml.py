#!/usr/bin/env python3
"""Which player the music card and the island show (MprisController.activePlayer), in isolated, offscreen Quickshell
against two fake MPRIS players on a bus of their own (tests/fake_mpris.py): mpv playing the music, and a browser with
paused tabs beside it. A browser tab that stops or pauses doesn't take the card from the music; one that starts
playing does. A paused player's hold (30 s) is shortened here; tests/test_steady_player_qml.py has it. Skipped without dbus-daemon or python-dbus.
Run with: python3 tests/run.py media_tracked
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

# Each step does one thing to a player, and the next logs which player the card shows after it.
HARNESS = '''//@ pragma UseQApplication
//@ pragma Env QT_QUICK_CONTROLS_STYLE=Basic
import qs
import qs.services
import qs.modules.common
import QtQuick
import Quickshell
import Quickshell.Services.Mpris

ShellRoot {
    id: harnessRoot
    function named(name) {
        return Mpris.players.values.find(player => player.dbusName === "org.mpris.MediaPlayer2." + name) ?? null;
    }
    function shown() {
        return MprisController.activePlayer?.dbusName?.replace("org.mpris.MediaPlayer2.", "") ?? "none";
    }
    property int step: 0
    readonly property var steps: [
        ["at start", () => harnessRoot.named("brave").stop()],
        ["browser stopped", () => harnessRoot.named("brave").play()],
        ["browser played", () => harnessRoot.named("brave").pause()],
        ["browser paused", () => harnessRoot.named("mpv").pause()],
        ["music paused", () => harnessRoot.named("mpv").play()],
        ["music played", () => harnessRoot.named("brave").play()],
        ["browser played again", () => harnessRoot.named("brave").quit()],
        ["browser quit", () => {}],
    ]
    StepTimer {
        interval: 500
        // Once all three are on the bus: one quits on the way
        running: harnessRoot.step > 0 || (Config.ready && ForkConfig.ready && ["firefox", "mpv", "brave"].every(name => harnessRoot.named(name) !== null))
        onFired: {
            const [name, act] = harnessRoot.steps[harnessRoot.step];
            MprisController.holdTime = 100; // Its player, paused, is let go before the next step
            console.log("TEST " + name + ": " + harnessRoot.shown());
            act();
            if (++harnessRoot.step === harnessRoot.steps.length) {
                console.log("TEST load ok: true");
                Qt.quit();
            }
        }
    }
}
'''


@unittest.skipUnless(shutil.which('dbus-daemon'), 'dbus-daemon is required')
class TrackedPlayerTest(ShellHarnessTest):
    SHELL = HARNESS

    def install_services(self):
        super().install_services()
        shutil.copytree(SOURCE / 'services', self.config / 'services', dirs_exist_ok=True,
                        ignore=shutil.ignore_patterns('IdleInhibit.qml', 'KeyringStorage.qml', 'Translation.qml'))

    def run_once(self):
        try:
            import dbus  # noqa: F401
            import gi  # noqa: F401
        except ImportError:
            self.skipTest('python-dbus and PyGObject are required for the fake players')
        bus, address = private_bus(self.scratch)
        self.addCleanup(bus.kill)
        patch = mock.patch.dict(os.environ, {'DBUS_SESSION_BUS_ADDRESS': address})
        patch.start()
        self.addCleanup(patch.stop)
        time.sleep(0.5)
        # A paused Firefox first on the bus, where the card used to fall back to when its player quit
        for name, status in (('firefox', 'Paused'), ('mpv', 'Playing'), ('brave', 'Paused')):
            player = subprocess.Popen([sys.executable, str(Path(__file__).parent / 'fake_mpris.py'), '', status],
                                      env=dict(os.environ, FAKE_MPRIS_NAME=name))
            self.addCleanup(player.kill)
            time.sleep(0.3)
        time.sleep(1.5)
        self.values = self.run_harness()

    def test_the_card_shows_the_music_that_plays(self):
        self.assertEqual(self.values['at start'], 'mpv', self.values)

    def test_a_paused_browser_tab_that_stops_doesnt_take_the_card(self):
        self.assertEqual(self.values['browser stopped'], 'mpv', self.values)

    def test_a_player_that_starts_playing_takes_the_card(self):
        self.assertEqual(self.values['browser played'], 'brave', self.values)

    def test_the_cards_player_pausing_hands_it_to_one_still_playing(self):
        self.assertEqual(self.values['browser paused'], 'mpv', self.values)

    def test_the_cards_player_pausing_with_nothing_else_playing_keeps_it(self):
        self.assertEqual(self.values['music paused'], 'mpv', self.values)

    def test_play_on_the_cards_own_player_keeps_it(self):
        self.assertEqual(self.values['music played'], 'mpv', self.values)

    def test_the_cards_player_quitting_hands_it_to_one_still_playing(self):
        self.assertEqual((self.values['browser played again'], self.values['browser quit']), ('brave', 'mpv'), self.values)


if __name__ == '__main__':
    unittest.main()
