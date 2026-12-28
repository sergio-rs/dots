#!/usr/bin/env python3
"""The first run's wallpaper (services/FirstRunExperience.qml) and the welcome window's cards of the shell's own
(WallpaperCard), in isolated, offscreen Quickshell, a stand-in for the switch script writing down what it's asked: with
none picked the shell's default goes on, one already picked stays, and a click on a card puts its picture on.
Run with: python3 tests/run.py own_wallpapers
"""
import json
import shutil
import unittest

from shell_harness import ShellHarnessTest, SOURCE

HARNESS = '''//@ pragma UseQApplication
//@ pragma Env QT_QUICK_CONTROLS_STYLE=Basic
import qs.services
import qs.modules.common
import qs.modules.common.widgets
import QtQuick
import QtQuick.Layouts
import QtTest
import Quickshell

ShellRoot {
    id: harness
    readonly property string folder: Directories.assetsPath + "/images/"
    TestCase { id: pointer; when: false }
    FloatingWindow {
        implicitWidth: 700
        implicitHeight: 300
        RowLayout {
            anchors.fill: parent
            WallpaperCard { id: drift; name: "Drift"; path: harness.folder + "default_wallpaper.png" }
            WallpaperCard { id: terrace; name: "Terrace"; path: harness.folder + "wallpapers/terrace.png" }
        }
    }
    property int step: 0
    StepTimer {
        interval: 600
        running: Config.ready
        onFired: {
            if (harness.step === 0) {
                FirstRunExperience.load();
            } else if (harness.step === 1) {
                pointer.mouseClick(terrace);
            } else if (harness.step === 2) {
                Config.options.background.wallpaperPath = terrace.path; // As the script does
                console.log("TEST toggled: " + JSON.stringify([drift.toggled, terrace.toggled]));
                console.log("TEST load ok: true");
                Qt.quit();
            }
            harness.step++;
        }
    }
}
'''


class OwnWallpapersHarness(ShellHarnessTest):
    SHELL = HARNESS

    def install_services(self):
        super().install_services()
        shutil.copy(SOURCE / 'services/FirstRunExperience.qml', self.config / 'services')
        (self.config / 'welcome.qml').unlink()  # The first run starts it as a shell of its own

    def run_once(self):
        asked = self.scratch / 'asked'
        script = self.config / 'scripts/colors/switchwall.sh'
        script.write_text(f'#!/bin/sh\necho "$@" >> {asked}\n')
        script.chmod(0o755)
        self.values = self.run_harness()
        self.asked = [line.removeprefix(f'{self.config}/') for line in asked.read_text().splitlines()]


class NonePickedTest(OwnWallpapersHarness):
    def test_the_shells_default_goes_on_and_a_click_on_a_card_puts_its_own(self):
        self.assertEqual(self.asked, ['assets/images/default_wallpaper.png', 'assets/images/wallpapers/terrace.png'])

    def test_the_card_of_the_one_on_screen_is_the_selected_one(self):
        self.assertEqual(json.loads(self.values['toggled']), [False, True])


class OnePickedTest(OwnWallpapersHarness):
    CONFIG = {'background': {'wallpaperPath': '/pictures/mine.png'}}

    def test_it_stays_and_only_the_colours_are_made(self):
        self.assertEqual(self.asked[0], '--noswitch')


if __name__ == '__main__':
    unittest.main()
