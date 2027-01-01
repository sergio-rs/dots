#!/usr/bin/env python3
"""The Weather card (WeatherPopup) in isolated, offscreen Quickshell, on the real Weather service fed an answer shaped
as open-meteo's: now (the figure, the condition and the day's high and low), the next hours from this hour, the next
seven days by name in the shell's language, a day's row opening its hours on a page in the card and Details the
tiles. A stand-in curl on PATH reaches nothing, so no request leaves the machine.
Run with: python3 tests/run.py weather_card
"""
import datetime
import json
import os
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from shell_harness import ShellHarnessTest

# Sunday 20 December 2026, 13:20 here; the answer's hours start at its midnight, as open-meteo's do
DAY = datetime.date(2026, 12, 20)
HOURS = [datetime.datetime(2026, 12, 20) + datetime.timedelta(hours=h) for h in range(7 * 24)]
ANSWER = {
    'current': {'temperature_2m': 14.2, 'apparent_temperature': 12.4, 'relative_humidity_2m': 62, 'precipitation': 0,
                'weather_code': 2, 'wind_speed_10m': 12, 'wind_direction_10m': 290, 'surface_pressure': 1016,
                'visibility': 10000, 'uv_index': 2},
    'hourly': {'time': [h.strftime('%Y-%m-%dT%H:%M') for h in HOURS],
               'temperature_2m': [round(5 + h.hour * 0.5, 1) for h in HOURS],
               'weather_code': [61 if h.hour >= 17 else 3 for h in HOURS],
               'precipitation_probability': [60 if h.hour >= 17 else 0 for h in HOURS]},
    'daily': {'time': [(DAY + datetime.timedelta(days=d)).isoformat() for d in range(7)],
              'weather_code': [2, 61, 3, 0, 0, 2, 63], 'temperature_2m_max': [16.4, 12, 13, 15, 17, 16, 11],
              'temperature_2m_min': [5.6, 7, 5, 4, 5, 6, 8], 'precipitation_probability_max': [10, 70, 20, 0, 0, 0, 80],
              'sunrise': [(DAY + datetime.timedelta(days=d)).isoformat() + 'T08:35' for d in range(7)],
              'sunset': [(DAY + datetime.timedelta(days=d)).isoformat() + 'T17:52' for d in range(7)]},
    'resolvedCity': 'Paris',
    'utc_offset_seconds': 3600,
}
# The same moments from Tokyo, eight hours ahead of Paris in December: the hours line up by moment, not by wall clock
TOKYO = json.loads(json.dumps(ANSWER))
TOKYO['hourly']['time'] = [(h + datetime.timedelta(hours=8)).strftime('%Y-%m-%dT%H:%M') for h in HOURS]
TOKYO['utc_offset_seconds'] = 9 * 3600

HARNESS = '''//@ pragma UseQApplication
//@ pragma Env QT_QUICK_CONTROLS_STYLE=Basic
import qs
import qs.modules.common
import qs.modules.ii.bar.weather
import qs.services
import QtQuick
import Quickshell

ShellRoot {
    id: harness
    FloatingWindow {
        implicitWidth: 500
        implicitHeight: 1200
        WeatherPopup { id: popup; maxContentHeight: 1100 }
    }
    function say(key, value) { console.log("TEST " + key + ": " + JSON.stringify(value)); }
    function find(item, name) {
        if (!item || item.visible === false)
            return null;
        if (item.objectName === name)
            return item;
        for (const child of item.children) {
            const found = harness.find(child, name);
            if (found)
                return found;
        }
        return null;
    }
    function texts(item) {
        if (!item || item.visible === false)
            return [];
        const found = typeof item.text === "string" && item.text.trim().length > 0 && item.iconSize === undefined && item.opacity > 0 ? [item.text] : [];
        for (const child of item.children)
            found.push(...harness.texts(child));
        return found;
    }
    function dayRows() {
        const rows = [];
        const walk = item => {
            for (const child of item.children) {
                if (child.visible && child.modelData?.hours !== undefined && child.label !== undefined)
                    rows.push(child);
                walk(child);
            }
        };
        walk(harness.find(popup.contentItem, "days"));
        return rows;
    }

    property int step: 0
    StepTimer {
        interval: 200
        running: Config.ready
        onFired: {
            if (harness.step === 2 || Weather.load.status !== "error" && harness.step === 0) // Its own fetch fails first
                return;
            if (harness.step === 0) {
                harness.say("unavailable", harness.texts(popup.contentItem));
                Weather.refineData(%s, new Date(2026, 11, 20, 13, 20).getTime());
                harness.step = 1;
                return;
            }
            harness.say("now", harness.texts(harness.find(popup.contentItem, "now")));
            harness.say("hours", harness.texts(harness.find(popup.contentItem, "hours")));
            const rows = harness.dayRows();
            harness.say("days", rows.map(row => [row.label, row.value, row.tappable]));
            rows[1].tapped();
            const page = harness.find(popup.contentItem, "pageList");
            harness.say("day page", [popup.canGoBack, harness.find(popup.contentItem, "pageHeading").label,
                harness.find(popup.contentItem, "pageHeading").note, page.model.values.map(hour => popup.hourName(hour))]);
            popup.backRequested();
            rows[0].tapped();
            harness.say("today page", page.model.values.map(hour => popup.hourName(hour)));
            popup.backRequested();
            harness.say("back", popup.canGoBack);
            harness.find(popup.contentItem, "details").tapped();
            const tiles = harness.find(popup.contentItem, "detailTiles");
            harness.say("details", [harness.find(popup.contentItem, "pageHeading").label, tiles.children.map(tile => [tile.title, tile.value])]);
            popup.backRequested();
            Weather.refineData(%s, new Date(2026, 11, 20, 13, 20).getTime());
            harness.step = 2;
            Qt.callLater(() => {
                harness.say("tokyo hours", harness.texts(harness.find(popup.contentItem, "hours")));
                console.log("TEST load ok: true");
                Qt.quit();
            });
        }
    }
}
''' % (json.dumps(ANSWER), json.dumps(TOKYO))


GAP = '\xa0' * 3  # Between a day's rain and its temperatures: no-break spaces, which a row's one line keeps


class WeatherCardTest(ShellHarnessTest):
    SHELL = HARNESS
    KEPT_SERVICES = ShellHarnessTest.KEPT_SERVICES + ('Weather.qml',)
    CONFIG = {'bar': {'weather': {'enable': True, 'enableGPS': False, 'city': 'Paris'}}}

    def run_once(self):
        tools = Path(tempfile.mkdtemp(prefix='weather-card-bin-'))
        (tools / 'curl').write_text('#!/bin/sh\nexit 6\n')  # Finds no host: the service's own fetch reaches no one
        (tools / 'curl').chmod(0o755)
        # Paris's clock, and this machine's English with Spanish dates: a day or hour through the locale would read
        # "lun." or "13 h", not the shell's own words and figures
        patch = mock.patch.dict(os.environ, {'PATH': f'{tools}:{os.environ["PATH"]}', 'QS_FIXTURE': '', 'TZ': 'Europe/Paris',
                                             'LANG': 'en_US.UTF-8', 'LC_TIME': 'es_ES.UTF-8'})
        patch.start()
        self.addCleanup(patch.stop)
        self.stub_bar_popups()
        self.values = {key: json.loads(value) for key, value in self.run_harness().items() if key != 'load ok'}

    def test_with_no_reading_it_says_so(self):
        self.assertIn("Can't reach Open-Meteo", self.values['unavailable'])
        self.assertNotIn('Next 7 days', self.values['unavailable'])

    def test_now_says_the_sky_and_the_days_high_and_low(self):
        self.assertEqual(self.values['now'], ['14.2°C', 'Partly cloudy · 16° / 6°', 'Paris · Feels like 12.4°C'])

    def test_the_next_hours_start_at_this_one(self):
        # Six columns from 13:00 (the answer's earlier hours are gone): the hour, its temperature, and the chance of
        # rain only once it may rain (17:00 on)
        self.assertEqual(self.values['hours'], ['Now', '12°', '14', '12°', '15', '13°', '16', '13°',
                                                '17', '14°', '60%', '18', '14°', '60%'])

    def test_the_next_seven_days_by_name_each_opening_its_hours(self):
        self.assertEqual(self.values['days'], [
            ['Today', f'10%{GAP}6° – 16°', True], ['Mon', f'70%{GAP}7° – 12°', True], ['Tue', f'20%{GAP}5° – 13°', True],
            ['Wed', '4° – 15°', True], ['Thu', '5° – 17°', True], ['Fri', '6° – 16°', True], ['Sat', f'80%{GAP}8° – 11°', True]])
        opened, title, note, hours = self.values['day page']
        self.assertTrue(opened)
        self.assertEqual([title, note], ['Mon', '7° – 12°'])
        self.assertEqual(hours, [f'{h:02d}:00' for h in range(24)])  # 24-hour figures, whatever LC_TIME says
        # Today's page starts at this hour
        self.assertEqual(self.values['today page'], [f'{h:02d}:00' for h in range(13, 24)])
        self.assertFalse(self.values['back'])

    def test_the_hours_line_up_by_the_moment_wherever_the_forecast_is_from(self):
        self.assertEqual(self.values['tokyo hours'], self.values['hours'])

    def test_details_open_the_eight_tiles_on_a_page(self):
        title, tiles = self.values['details']
        self.assertEqual(title, 'Details')
        self.assertEqual(tiles, [
            ['UV Index', '2'], ['Wind', '(WNW) 12 km/h'], ['Precipitation', '0 mm'], ['Humidity', '62%'],
            ['Visibility', '10 km'], ['Pressure', '1016 hPa'], ['Sunrise', '08:35'], ['Sunset', '17:52']])


if __name__ == '__main__':
    unittest.main()
