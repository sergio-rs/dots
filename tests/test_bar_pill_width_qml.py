#!/usr/bin/env python3
"""The bar's pills whose figures change while they're shown, in isolated, offscreen Quickshell
(tests/shell_harness.py): the clock, the vault's lock and error state and a
resource's load. Each keeps one width across its readings, so the widgets
beside it stay still; a load only while it keeps its number of digits (test_bar_pill_fit_qml: no pill but the
clock keeps room it doesn't use).
Run with: python3 tests/run.py bar_pill_width
"""
import json
import shutil
import unittest
from pathlib import Path

from shell_harness import ShellHarnessTest

# Each pill, and the readings to feed it in turn, as JS run against the services.
PILLS = {
    'clock': ['DateTime.time = "11:11"', 'DateTime.time = "20:48"', 'DateTime.time = "09:05"', 'DateTime.time = "17:14"'],
    'bitwarden': ['Bitwarden.status = "locked"', 'Bitwarden.status = "unlocked"', 'Bitwarden.lastError = "Wrong password"', 'Bitwarden.lastError = ""; Bitwarden.status = "locked"'],
    # A load hugs its digits, each the font's widest: one width while it keeps its number of digits.
    'resources': ['harnessRoot.load = 0.42', 'harnessRoot.load = 0.77', 'harnessRoot.load = 0.10', 'harnessRoot.load = 0.99'],
}

HARNESS = '''//@ pragma UseQApplication
//@ pragma Env QT_QUICK_CONTROLS_STYLE=Basic
import qs
import qs.services
import qs.modules.common
import qs.modules.ii.bar
import qs.modules.ii.bar.homeserver
import qs.modules.ii.bar.bitwarden
import qs.modules.ii.bar.weather
import QtQuick
import Quickshell

ShellRoot {
    id: harnessRoot
    FloatingWindow {
        implicitWidth: 1200
        implicitHeight: 40
        Row {
            x: 200
            ClockWidget { id: clock }
            WeatherBar { id: today }
            BitwardenBar { id: bitwarden }
            Resource { id: resources; iconName: "memory"; percentage: harnessRoot.load }
        }
    }
    function down(name) {
        return { "name": name, "up": false, "checked": "", "since": "", "message": "" };
    }
    function due(minutes) {
        const day = new Date(new Date().getFullYear(), new Date().getMonth(), new Date().getDate()).getTime();
        return { "content": "Task", "done": false, "dueAt": Math.min(Date.now() + minutes * 60000, day + 86340000), "projectId": 1, "status": "todo" };
    }
    function cats(visits, dispensed, planned) {
        return { "sensor.visits": { "state": visits, "unit": "", "name": "" }, "sensor.dispensed": { "state": dispensed, "unit": "", "name": "" },
            "sensor.planned": { "state": planned, "unit": "", "name": "" } };
    }
    property real load: 0.5 // Two digits from the start, as every reading has: a digit gained eases the pill's width
    readonly property var pills: ({ "clock": clock, "today": today, "bitwarden": bitwarden, "resources": resources })
    // A pill's width without its icons': CI has no Material Symbols, so an icon there is its name in
    // a fallback font, whose width a change of fill moves.
    function icons(item) {
        let width = 0;
        for (const child of item.children) {
            if (child.visible && child.hoverTarget === undefined) // Its popup's content is no part of it
                width += (child.iconSize !== undefined && child.text !== undefined) || child.mark !== undefined // A RowIcon: its box
                    ? child.implicitWidth : harnessRoot.icons(child);
        }
        return width;
    }
    readonly property var steps: %(steps)s
    property var widths: ({})
    property int at: -1
    Component.onCompleted: {
        Homeserver.statusLoad.succeed({ monitors: [] });
        HomeAssistant.load.succeed({});
    }
    // A reading at a time, the layout given a moment to take it in before each pill is measured.
    StepTimer {
        interval: 100
        running: Config.ready
        onFired: {
            if (harnessRoot.at >= 0) {
                const [name] = harnessRoot.steps[harnessRoot.at];
                harnessRoot.widths[name] = (harnessRoot.widths[name] ?? []).concat([harnessRoot.pills[name].implicitWidth - harnessRoot.icons(harnessRoot.pills[name])]);
            }
            harnessRoot.at += 1;
            if (harnessRoot.at < harnessRoot.steps.length) {
                harnessRoot.steps[harnessRoot.at][1]();
                return;
            }
            console.log("TEST widths: " + JSON.stringify(harnessRoot.widths));
            console.log("TEST load ok: true");
            Qt.quit();
        }
    }
}
'''


class BarPillWidthTest(ShellHarnessTest):
    KEPT_SERVICES = ShellHarnessTest.KEPT_SERVICES + ('Homeserver.qml', 'Jellyfin.qml', 'HomeAssistant.qml',
                                                      'GoogleCalendar.qml', 'GoogleCloud.qml', 'Vikunja.qml',
                                                      'MprisController.qml', 'Weather.qml', 'DjMusic.qml', 'Bitwarden.qml', 'Agenda.qml',
                                                      'Downloads.qml')
    CONFIG = {'bar': {'homeAssistant': {'foodDispensed': 'sensor.dispensed', 'foodPlanned': 'sensor.planned'}}}
    SHELL = HARNESS % {'steps': '[' + ', '.join(f'["{name}", () => {{ {step}; }}]' for name, steps in PILLS.items()
                                                for step in steps) + ']'}

    def setUp(self):
        super().setUp()
        self.stub_bar_popups()
        # The shell's font, where it's installed: its digits differ in width ("11:11" is 34 px at 20 px,
        # "00:00" 56), which the fallback's (DejaVu, on CI) don't, so only it shows the clock moving.
        fonts = Path.home() / '.local/share/fonts/illogical-impulse-google-sans-flex'
        if fonts.is_dir():
            shutil.copytree(fonts, self.home / '.local/share/fonts/google-sans-flex')

    def test_each_pill_keeps_one_width_across_its_readings(self):
        widths = json.loads(self.run_harness()['widths'])
        self.assertEqual(sorted(widths), sorted(PILLS))
        for name, seen in widths.items():
            with self.subTest(name):
                self.assertEqual(len(seen), len(PILLS[name]))
                # Within a pixel: a fallback icon's fill (CI's) still moves its glyph by a fraction.
                self.assertLessEqual(max(seen) - min(seen), 1, seen)


if __name__ == '__main__':
    unittest.main()
