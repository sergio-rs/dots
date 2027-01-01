#!/usr/bin/env python3
"""How the weather stands, on the real service with a stand-in curl on PATH that answers as the test says: what the
Weather card and the bar's pill say when a fetch fails with a reading held and with none, when
no place is set or Open-Meteo doesn't know it, and once the reading is hours old. No request leaves the machine.
Run with: python3 tests/run.py weather_states
"""
import json
import os
import re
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
        implicitWidth: 900
        implicitHeight: 1200
        WeatherBar { id: pill }
        WeatherPopup { id: card; maxContentHeight: 1100 }
    }
    FileView { id: network; path: Quickshell.env("WEATHER_NETWORK"); blockWrites: true }
    FileView { id: asked; path: Quickshell.env("WEATHER_ASKED"); blockAllReads: true }
    function times() {
        asked.reload();
        return asked.text().length;
    }
    function shown(item, found = []) {
        if (!item || item.visible === false)
            return found;
        found.push(item);
        for (const child of item.children)
            harness.shown(child, found);
        return found;
    }
    function texts(popup) {
        return harness.shown(popup.contentItem).filter(item => typeof item.text === "string" && item.text.trim().length > 0 && item.font !== undefined
            && item.iconSize === undefined).map(item => item.text);
    }
    function tryAgain(popup) {
        return harness.shown(popup.contentItem).find(item => item.objectName === "tryAgain") ?? null;
    }
    function say(key) {
        console.log("TEST " + key + ": " + JSON.stringify({pill: pill.reading, icon: harness.shown(pill).find(item => item.iconSize !== undefined).text, card: harness.texts(card), kind: Weather.load.errorKind,
            tryAgain: harness.tryAgain(card) !== null, reading: Icons.getWeatherIcon(2), from: DateTime.momentWords(new Date(Weather.load.updatedAt), new Date()),
            coloured: harness.shown(card.contentItem).filter(item => item.error === true && item.icon !== undefined).length, times: harness.times()}));
    }
    readonly property bool done: Weather.load.status !== "loading" && !Weather.load.refreshing && !Weather.load.retrying
    property int step: 0
    // Each when the step before has settled: what to say of it, then what comes next
    readonly property var steps: [
        ["no network", () => { network.setText("ok"); harness.tryAgain(card).clicked(); }],
        ["tried again", () => { network.setText("down"); Weather.getData(); }],
        ["failed refresh", () => { network.setText("refused"); Weather.getData(); }],
        ["refused", () => { network.setText("down"); Weather.load.succeed(Weather.data, Date.now() - 4 * 3600000); }],
        ["hours old", () => { network.setText("unknown"); Config.options.bar.weather.city = "Nowhere"; }],
        ["unknown place", () => { network.setText("no search"); Config.options.bar.weather.city = "Shelbyville"; }],
        ["no search", () => { Config.options.bar.weather.city = ""; }],
        ["no place", () => { network.setText("ok"); Config.options.bar.weather.city = "First"; Qt.callLater(() => {
            Config.options.bar.weather.city = "Second"; // With the first one's weather on its way
            console.log("TEST changed: " + JSON.stringify(Weather.load.status));
        }); }],
        ["another place", () => { console.log("TEST load ok: true"); Qt.quit(); }],
    ]
    StepTimer {
        interval: 400
        running: Config.ready
        onFired: {
            if (!harness.done || Weather.load.status === "idle" || harness.steps[harness.step][0] === "hours old" && !Weather.load.error)
                return; // An old reading asks again by itself, and the reading put in here ends that wait before its answer comes
            const [key, then] = harness.steps[harness.step++];
            harness.say(key);
            then();
        }
    }
}
'''

CURL = '''#!/usr/bin/env python3
import json, os, pathlib, sys, time
network = pathlib.Path(os.environ['WEATHER_NETWORK']).read_text().strip()
place = next((arg[5:] for arg in sys.argv if arg.startswith('name=')), '')
if place:
    with open(os.environ['WEATHER_ASKED'], 'a') as asked:
        asked.write('.')
time.sleep(0.1)
if network == 'down':
    sys.exit(6)
if place:
    print(json.dumps({'error': True, 'reason': 'Too many requests'} if network == 'no search' else {} if network == 'unknown' else {'results': [{'latitude': 1.5, 'longitude': 2.5, 'name': place + ' upon Sea'}]}))
elif network == 'refused':
    print(json.dumps({'error': True, 'reason': 'Daily limit exceeded'}))
else:
    print(json.dumps({'current': {'temperature_2m': 14.2, 'apparent_temperature': 12.4, 'weather_code': 2}, 'current_units': {'temperature_2m': '°C'}}))
'''

PLACE = 'run bin/dots config set weather.city <city>'


class WeatherStatesTest(ShellHarnessTest):
    SHELL = HARNESS
    CONFIG = {'bar': {'weather': {'enable': True, 'enableGPS': False, 'city': 'Springfield'}}}

    def install_services(self):
        super().install_services()
        shutil.copytree(SOURCE / 'services', self.config / 'services', dirs_exist_ok=True,
                        ignore=shutil.ignore_patterns('IdleInhibit.qml', 'KeyringStorage.qml', 'Translation.qml'))

    def run_once(self):
        tools = Path(tempfile.mkdtemp(prefix='weather-states-bin-'))
        (tools / 'curl').write_text(CURL)
        (tools / 'curl').chmod(0o755)
        (tools / 'network').write_text('down')
        (tools / 'asked').write_text('')
        patch = mock.patch.dict(os.environ, {'PATH': f'{tools}:{os.environ["PATH"]}', 'QS_FIXTURE': '',
                                             'WEATHER_NETWORK': str(tools / 'network'), 'WEATHER_ASKED': str(tools / 'asked')})
        patch.start()
        self.addCleanup(patch.stop)
        self.stub_bar_popups()
        self.seen = {key: json.loads(value) for key, value in self.run_harness().items() if key != 'load ok'}

    def test_with_nothing_held_a_failure_says_what_failed_and_tries_again(self):
        seen = self.seen['no network']
        self.assertIn("Can't reach Open-Meteo", seen['card'])
        self.assertEqual((seen['pill'], seen['tryAgain']), ('', True))
        again = self.seen['tried again']  # What the button got
        self.assertEqual((again['times'], again['pill'], again['tryAgain']), (seen['times'] + 1, '14.2°', False))
        self.assertIn('Springfield upon Sea · Feels like 12.4°C', again['card'])

    def test_the_pills_icon_says_why_it_has_no_reading(self):
        self.assertEqual({step: seen['icon'] for step, seen in self.seen.items() if isinstance(seen, dict) and not seen['pill']},
                         {'no network': 'cloud_off', 'hours old': 'cloud_off', 'no search': 'cloud_off',
                          'unknown place': 'location_on', 'no place': 'location_on'})
        self.assertEqual(self.seen['tried again']['icon'], self.seen['tried again']['reading'])

    def test_a_failed_refresh_keeps_the_reading_and_says_from_when_it_is(self):
        for step, reason in (('failed refresh', "Can't reach Open-Meteo"), ('refused', "Open-Meteo's answer couldn't be read")):
            seen = self.seen[step]
            self.assertIn('14.2°C', seen['card'], step)
            self.assertIn(f"Couldn't refresh · from {seen['from']}", seen['card'], step)
            self.assertIn(reason, seen['card'])
            self.assertEqual((seen['pill'], seen['tryAgain']), ('14.2°', False), step)

    def test_a_reading_hours_old_leaves_the_pill_and_stays_in_the_cards_with_its_time(self):
        seen = self.seen['hours old']
        self.assertEqual(seen['pill'], '')
        self.assertIn('14.2°C', seen['card'])
        self.assertIn(f"Couldn't refresh · from {seen['from']}", seen['card'])
        self.assertEqual(seen['times'], self.seen['refused']['times'] + 1)  # Asked again as it went out of date

    def test_no_place_is_setup_in_one_quiet_line(self):
        for step, line in (('no place', f'Weather needs a place: {PLACE}'), ('unknown place', f"Open-Meteo doesn't know the city set for the weather: {PLACE}")):
            seen = self.seen[step]
            self.assertIn(line, seen['card'], step)
            self.assertNotIn('14.2°C', seen['card'], step)  # The other place's
            self.assertEqual((seen['kind'], seen['tryAgain'], seen['coloured'], seen['pill']), ('not_configured', False, 0, ''), step)

    def test_a_place_changed_while_its_weather_was_on_the_way_gets_its_own(self):
        self.assertIn('Second upon Sea · Feels like 12.4°C', self.seen['another place']['card'])
        self.assertEqual(self.seen['changed'], 'loading')  # Never a card with nothing in it

    def test_a_search_open_meteo_refuses_is_no_unknown_place(self):
        seen = self.seen['no search']
        self.assertIn("Open-Meteo's answer couldn't be read", seen['card'])
        self.assertEqual((seen['kind'], seen['tryAgain']), ('unreachable', True))

    def test_the_log_never_names_the_place(self):
        logged = '\n'.join(line for line in self.last_output.splitlines() if 'TEST ' not in line)
        self.assertIsNone(re.search('Springfield|Nowhere|Shelbyville|upon Sea', logged))


if __name__ == '__main__':
    unittest.main()
