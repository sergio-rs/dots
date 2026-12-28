#!/usr/bin/env python3
"""The desktop's clock and weather widgets, in isolated, offscreen Quickshell (tests/shell_harness.py), in a plain window
as the background's layer needs Wayland. Both load; the lock (a key brings it, and draws a clock of its own) takes the
clock and the weather away at once, and unlocking puts them back where they were at once; a widget is picked up slower than it is let go. How they look, the wallpaper's blur and the
screen corners are by eye.
Run with: python3 tests/run.py desktop
"""
import json
import unittest

from shell_harness import ShellHarnessTest

HARNESS = '''//@ pragma UseQApplication
//@ pragma Env QT_QUICK_CONTROLS_STYLE=Basic
import qs
import qs.services
import qs.modules.common
import qs.modules.ii.background.widgets.clock
import qs.modules.ii.background.widgets.weather
import QtQuick
import Quickshell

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
    // Where the clock is drawn, its transforms included, and whether it shows
    function clockState() {
        const at = clock.mapToItem(null, 0, 0);
        return { x: Math.round(at.x), y: Math.round(at.y), shown: clock.visible && clock.opacity === 1 };
    }

    FloatingWindow {
        implicitWidth: 1200
        implicitHeight: 800
        ClockWidget {
            id: clock
            screenWidth: 1200; screenHeight: 800; scaledScreenWidth: 1200; scaledScreenHeight: 800
            wallpaperScale: 1
            needsColText: false
        }
        WeatherWidget {
            id: weather
            screenWidth: 1200; screenHeight: 800; scaledScreenWidth: 1200; scaledScreenHeight: 800
            wallpaperScale: 1
        }
    }

    // Each state is read in the same turn as the lock changes, before any animation could move it
    Timer {
        interval: 300
        running: Config.ready
        onTriggered: {
            harness.seen.unlocked = harness.clockState();
            harness.seen.temperature = harness.all(weather, c => c.text === "11°").length;
            GlobalStates.screenLocked = true;
            harness.seen.locked = harness.clockState();
            harness.seen.weatherLocked = weather.visible;
            GlobalStates.screenLocked = false;
            harness.seen.unlockedAgain = harness.clockState();
            harness.seen.weatherUnlocked = weather.visible && weather.opacity === 1;
            weather.forceHeld = true;
            pickedUp.start();
        }
    }
    // 128 ms in: past a let-go's 100, short of a pick-up's 155
    Timer {
        id: pickedUp
        interval: 128
        onTriggered: {
            harness.seen.pickUpMidway = weather.scale > 1 && weather.scale < 1.05;
            settled.start();
        }
    }
    Timer {
        id: settled
        interval: 400
        onTriggered: {
            weather.forceHeld = false;
            letGo.start();
        }
    }
    Timer {
        id: letGo
        interval: 128
        onTriggered: {
            harness.seen.letGoDone = weather.scale === 1;
            console.log("TEST seen: " + JSON.stringify(harness.seen));
            console.log("TEST load ok: true");
            Qt.quit();
        }
    }
}
'''


class DesktopWidgetsTest(ShellHarnessTest):
    SHELL = HARNESS
    CONFIG = {
        'background': {'widgets': {
            'clock': {'enable': True, 'placementStrategy': 'free', 'x': 40, 'y': 30},
            'weather': {'enable': True, 'placementStrategy': 'free', 'x': 900, 'y': 500}}},
        'lock': {'blur': {'enable': True}},
    }

    def install_services(self):
        super().install_services()
        (self.config / 'services/Weather.qml').write_text('''pragma Singleton
import QtQuick
import Quickshell
Singleton { property var data: ({ temp: "10,7°C", degrees: 10.7, wCode: "113" }) }
''')

    def run_once(self):
        self.seen = json.loads(self.run_harness()['seen'])

    def test_the_weather_shows_the_temperature_whole(self):
        self.assertEqual(self.seen['temperature'], 1)

    def test_the_lock_takes_the_clock_away_at_once(self):
        self.assertEqual(self.seen['unlocked'], {'x': 40, 'y': 30, 'shown': True})
        self.assertFalse(self.seen['locked']['shown'], self.seen)

    def test_the_weather_goes_at_once_on_the_lock_and_comes_back_at_once(self):
        self.assertEqual((self.seen['weatherLocked'], self.seen['weatherUnlocked']), (False, True))

    # A widget is picked up deliberately and let go quicker, as a press is (DESIGN.md, "Motion")
    def test_a_pick_up_is_slower_than_its_let_go(self):
        self.assertEqual((self.seen['pickUpMidway'], self.seen['letGoDone']), (True, True), self.seen)

    def test_unlocking_puts_the_clock_back_at_once(self):
        self.assertEqual(self.seen['unlockedAgain'], self.seen['unlocked'])



OLD_SETTING_HARNESS = '''//@ pragma UseQApplication
import qs.modules.common
import QtQuick
import Quickshell

ShellRoot {
    Timer {
        interval: 100
        running: Config.ready
        onTriggered: {
            console.log("TEST desktop clock: " + Config.desktopClock);
            console.log("TEST load ok: true");
            Qt.quit();
        }
    }
}
'''


class OldOnlyWhenLockedSettingTest(ShellHarnessTest):
    """The lock draws a clock of its own, so "show only when locked" went from Settings: whoever had it on keeps
    the desktop clock off, without going to Settings."""
    SHELL = OLD_SETTING_HARNESS
    CONFIG = {'background': {'widgets': {'clock': {'enable': True, 'showOnlyWhenLocked': True}}}}

    def run_once(self):
        self.shown = self.run_harness()['desktop clock']

    def test_the_old_only_when_locked_setting_hides_the_desktop_clock(self):
        self.assertEqual(self.shown, 'false')


class EnabledDesktopClockTest(ShellHarnessTest):
    SHELL = OLD_SETTING_HARNESS
    CONFIG = {'background': {'widgets': {'clock': {'enable': True}}}}

    def run_once(self):
        self.shown = self.run_harness()['desktop clock']

    def test_an_enabled_clock_without_the_old_setting_shows(self):
        self.assertEqual(self.shown, 'true')

if __name__ == '__main__':
    unittest.main()
