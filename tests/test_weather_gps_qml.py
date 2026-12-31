#!/usr/bin/env python3
"""Whose weather it is with GPS on, and when nothing asks for any: the real service with a stand-in for the position
source (Qt's own would ask this machine's location service) and a stand-in curl. No position is read here and no
request leaves the machine.
Run with: python3 tests/run.py weather_gps
"""
import json
import os
import shutil
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from shell_harness import ShellHarnessTest, SOURCE

HARNESS = '''//@ pragma UseQApplication
//@ pragma Env QT_QUICK_CONTROLS_STYLE=Basic
import qs.modules.common
import qs.modules.ii.bar.weather
import qs.services
import QtQuick
import Quickshell
import Quickshell.Io

ShellRoot {
    id: harness
    FloatingWindow {
        implicitWidth: 500
        implicitHeight: 1200
        WeatherPopup { id: card; maxContentHeight: 1100 }
    }
    FileView { id: network; path: Quickshell.env("WEATHER_NETWORK"); blockWrites: true }
    FileView { id: asked; path: Quickshell.env("WEATHER_ASKED"); blockAllReads: true }
    readonly property var weather: Config.options.bar.weather
    function shown(item, found = []) {
        if (!item || item.visible === false)
            return found;
        found.push(item);
        for (const child of item.children)
            harness.shown(child, found);
        return found;
    }
    function tryAgain() {
        return harness.shown(card.contentItem).find(item => item.objectName === "tryAgain") ?? null;
    }
    function say(key) {
        asked.reload();
        console.log("TEST " + key + ": " + JSON.stringify({status: Weather.load.status, kind: Weather.load.errorKind, temp: Weather.load.value?.temp ?? "",
            card: harness.shown(card.contentItem).filter(item => typeof item.text === "string" && item.iconSize === undefined).map(item => item.text),
            asked: asked.text().split("\\n").filter(line => line.length > 0), tryAgain: harness.tryAgain() !== null,
            updates: Gps.updates, active: Gps.active, timers: Gps.timers}));
    }
    readonly property bool done: Weather.load.status !== "loading" && !Weather.load.refreshing && !Weather.load.retrying
    property int step: 0
    readonly property var steps: @STEPS@
    // Each step waits for what it says, tells how things stand, then does what comes next
    StepTimer {
        interval: 100
        running: Config.ready
        onFired: {
            if (harness.step === harness.steps.length) {
                running = false;
                console.log("TEST load ok: true");
                return Qt.quit();
            }
            const [key, ready, then] = harness.steps[harness.step];
            if (!ready())
                return;
            harness.step++;
            harness.say(key);
            then();
        }
    }
}
'''

GPS = '''pragma Singleton
import QtQuick
import Quickshell

Singleton {
    property bool active: false
    property int updates: 0
    property int timers: 0 // The service's own that run now
    property var position: null
    function at(latitude) {
        return {latitudeValid: latitude !== null, longitudeValid: latitude !== null, coordinate: {latitude: latitude ?? NaN, longitude: 2.5}};
    }
}
'''
POSITION_SOURCE = '''import qs.services
import QtQuick

QtObject {
    property int updateInterval
    property bool active: false
    readonly property bool valid: true
    property var position: null
    signal validityChanged
    onActiveChanged: Gps.active = active
    readonly property Connections found: Connections {
        target: Gps
        enabled: active
        function onPositionChanged() {
            position = Gps.position;
        }
    }
    function update() {
        Gps.updates++;
    }
}
'''
TIMER = '''import qs.services
import QtQuick

Timer {
    onRunningChanged: Gps.timers += running ? 1 : -1
}
'''

CURL = '''#!/usr/bin/env python3
import json, os, pathlib, re, sys, time
network = pathlib.Path(os.environ['WEATHER_NETWORK']).read_text().strip()
place = next((arg[5:] for arg in sys.argv if arg.startswith('name=')), '')
latitude = place or re.search(r'latitude=([^&]*)', sys.argv[-1])[1]
with open(os.environ['WEATHER_ASKED'], 'a') as asked:
    asked.write(latitude + chr(10))
time.sleep(0.1)
if place:
    print(json.dumps({'results': [{'latitude': 9.5, 'longitude': 2.5, 'name': place}]}))
else:
    print(json.dumps({'current': {'temperature_2m': float(latitude), 'weather_code': 2}, 'current_units': {'temperature_2m': '°C'},
                      **({'hourly': {'time': 5}} if network == 'malformed' else {})}))
'''


class WeatherGpsHarness(ShellHarnessTest):
    CONFIG = {'bar': {'weather': {'enable': True, 'enableGPS': True, 'city': 'Oldtown'}}}
    FIXTURE = ''
    TIMEOUT = 20

    def install_services(self):
        super().install_services()
        services = self.config / 'services'
        shutil.copytree(SOURCE / 'services', services, dirs_exist_ok=True,
                        ignore=shutil.ignore_patterns('IdleInhibit.qml', 'KeyringStorage.qml', 'Translation.qml'))
        weather = (services / 'Weather.qml').read_text()
        for real, stand_in in (('import QtPositioning\n', ''), ('    Timer {', '    CountedTimer {'), ('interval: 60000', 'interval: 600')):
            self.assertIn(real, weather)
            weather = weather.replace(real, stand_in)
        (services / 'Weather.qml').write_text(weather)
        for name, text in (('Gps', GPS), ('PositionSource', POSITION_SOURCE), ('CountedTimer', TIMER)):
            (services / f'{name}.qml').write_text(text)

    def run_once(self):
        tools = Path(tempfile.mkdtemp(prefix='weather-gps-bin-'))
        for name, text in (('curl', CURL), ('notify-send', '#!/bin/sh\n')):
            (tools / name).write_text(text)
            (tools / name).chmod(0o755)
        (tools / 'network').write_text('ok')
        (tools / 'asked').write_text('')
        patch = mock.patch.dict(os.environ, {'PATH': f'{tools}:{os.environ["PATH"]}', 'QS_FIXTURE': self.FIXTURE,
                                             'WEATHER_NETWORK': str(tools / 'network'), 'WEATHER_ASKED': str(tools / 'asked')})
        patch.start()
        self.addCleanup(patch.stop)
        self.stub_bar_popups()
        self.seen = {key: json.loads(value) for key, value in self.run_harness().items() if key != 'load ok'}


class WeatherGpsTest(WeatherGpsHarness):
    SHELL = HARNESS.replace('@STEPS@', '''[
        ["waiting", () => Weather.load.status === "loading", () => {}],
        ["never came", () => harness.done, () => harness.tryAgain()?.clicked()],
        ["tried again", () => true, () => Gps.position = Gps.at(1.5)],
        ["position", () => harness.done && Weather.load.has, () => { network.setText("malformed"); Weather.getData(); }],
        ["malformed", () => harness.done, () => { network.setText("ok"); harness.weather.enableGPS = false; harness.say("gps off"); }],
        ["the city", () => harness.done && Weather.load.has, () => {
            harness.weather.city = "";
            Weather.location = {valid: false, lat: 0, lon: 0};
            harness.weather.enableGPS = true;
        }],
        ["waiting with no city", () => Weather.load.status === "loading", () => harness.weather.enableGPS = false],
        ["no place", () => harness.done && Weather.load.status !== "idle", () => {
            harness.weather.city = "Newtown";
            harness.weather.enableGPS = true;
        }],
        ["waiting again", () => Weather.load.status === "loading" && Weather.waitsForPosition, () => Gps.position = Gps.at(null)],
        ["gps failed", () => harness.done && Weather.load.has, () => {}],
    ]''')

    def test_waiting_for_the_position_a_city_still_set_is_neither_asked_for_nor_shown(self):
        for step in ('waiting', 'never came', 'tried again', 'position'):
            seen = self.seen[step]
            self.assertNotIn('Oldtown', ' '.join(seen['card'] + seen['asked']), step)
        self.assertEqual((self.seen['waiting']['status'], self.seen['waiting']['temp']), ('loading', ''))
        self.assertEqual((self.seen['position']['asked'], self.seen['position']['temp']), (['1.5'], '1.5°C'))

    def test_a_position_that_never_comes_says_so_and_try_again_asks_for_one(self):
        never = self.seen['never came']
        self.assertIn("This computer's position didn't come", never['card'])
        self.assertTrue(never['tryAgain'])
        self.assertEqual(self.seen['tried again']['updates'], never['updates'] + 1)

    def test_a_forecast_of_another_shape_is_a_failed_refresh(self):
        seen = self.seen['malformed']
        self.assertEqual((seen['temp'], seen['kind']), ('1.5°C', 'unreachable'))
        self.assertIn("Open-Meteo's answer couldn't be read", seen['card'])

    def test_gps_turned_off_goes_at_once_to_the_city(self):
        self.assertEqual(self.seen['gps off']['temp'], '')  # Not the position's, a moment longer
        city = self.seen['the city']
        self.assertEqual((city['asked'][-2:], city['temp']), (['Oldtown', '9.5'], '9.5°C'))

    def test_gps_turned_off_with_no_city_needs_a_place_and_waits_for_none(self):
        seen = self.seen['no place']
        self.assertEqual((seen['kind'], seen['temp']), ('not_configured', ''))

    def test_a_gps_that_fails_leaves_the_city_set(self):
        self.assertEqual(self.seen['gps failed']['asked'][-2:], ['Newtown', '9.5'])


class WeatherOffTest(WeatherGpsHarness):
    CONFIG = {'bar': {'weather': {'enable': False, 'enableGPS': True, 'city': 'Oldtown'}}, 'background': {'widgets': {'weather': {'enable': False}}}}
    SHELL = HARNESS.replace('@STEPS@', '''[
        ["started", () => true, () => {}],
        ["off", () => true, () => { harness.weather.city = "Newtown"; harness.weather.useUSCS = true; }],
        ["changed", () => true, () => {}],
        ["still off", () => true, () => Config.options.background.widgets.weather.enable = true],
        ["the desktop's", () => Weather.load.status === "loading", () => Config.options.background.widgets.weather.enable = false],
        ["off again", () => true, () => {}],
    ]''')

    def test_with_the_weather_off_everywhere_nothing_asks_or_waits(self):
        for step in ('started', 'off', 'changed', 'still off', 'off again'):
            seen = self.seen[step]
            self.assertEqual((seen['timers'], seen['active'], seen['asked']), (0, False, []), step)

    def test_the_desktops_widget_alone_asks(self):
        seen = self.seen["the desktop's"]
        self.assertEqual((seen['timers'], seen['active']), (2, True))  # The next refresh's and the position's


class WeatherFixtureTest(WeatherGpsHarness):
    FIXTURE = 'demo'
    SHELL = HARNESS.replace('@STEPS@', '''[
        ["empty", () => true, () => Weather.load.succeed(Weather.whole({temp: "7°C"}))], // As Fixture.qml does
        ["shown", () => true, () => Weather.conditionsChanged()], // As a change of language does
        ["reworded", () => true, () => {}],
        ["later", () => true, () => {}],
    ]''')

    def test_the_fixtures_reading_stays_and_nothing_asks_or_waits(self):
        for step in ('shown', 'reworded', 'later'):
            seen = self.seen[step]
            self.assertEqual((seen['temp'], seen['timers'], seen['active'], seen['asked']), ('7°C', 0, False, []), step)


if __name__ == '__main__':
    unittest.main()
