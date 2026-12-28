#!/usr/bin/env python3
"""Drive the opt-in bar fixture in an isolated Quickshell. Run with tests/run.py worst_case."""
import datetime
import json
import os
import shutil
import unittest
from unittest import mock

from shell_harness import ShellHarnessTest, SOURCE

HARNESS = '''//@ pragma UseQApplication
//@ pragma Env QT_QUICK_CONTROLS_STYLE=Basic
import qs
import qs.services
import qs.modules.common
import qs.modules.common.widgets
import qs.modules.ii.bar
import qs.modules.ii.bar.bitwarden
import qs.modules.ii.bar.github
import qs.modules.ii.bar.homeserver
import qs.modules.ii.bar.music
import qs.modules.ii.bar.tasks
import qs.modules.ii.bar.today
import qs.modules.ii.bar.updates
import qs.modules.ii.bar.weather
import QtQuick
import Quickshell

ShellRoot {
    id: harness
    FloatingWindow {
        implicitWidth: 1366
        implicitHeight: 840
        StyledProgressBar {
            id: mirrorProgress
            y: 100
            width: 100
            value: 0.84
            LayoutMirroring.enabled: true
            LayoutMirroring.childrenInherit: true
        }
        Row {
            MusicBar { id: musicPill }
            WatchingBar { id: watchingPill }
            ReadingBar { id: readingPill }
            TodayBar { id: todayPill }
            GithubBar { id: githubPill }
            UpdatesBar { id: updatesPill }
            BitwardenBar { id: vaultPill }
            Resources { id: resources; alwaysShowAllResources: true }
            BatteryIndicator { id: batteryPill }
            ClockWidget { id: clockPill }
            ActionsBar { id: actions }
        }
    }
    MusicPopup { id: music }
    WatchingPopup { id: watching }
    ReadingPopup { id: reading }
    PhotosPopup { id: photos }
    TodayPopup { id: today }
    WeatherPopup { id: weather }
    UpdatesPopup { id: updates }
    HomePopup { id: home }
    CapturePopup { id: capture }
    WatchingPopup {
        id: mirroredWatching
        LayoutMirroring.enabled: true
        LayoutMirroring.childrenInherit: true
    }
    PopupRow {
        id: mirroredRow
        tappable: true
        LayoutMirroring.enabled: true
        LayoutMirroring.childrenInherit: true
    }
    BitwardenPopup { id: vault }
    ResourcesPopup { id: resourcePopup }
    BatteryPopup { id: battery }
    ClockWidgetPopup { id: clock }
    TasksPopup { id: tasks }

    property int step: 0
    readonly property var samples: ["demo", "worst", "empty", "one"]
    readonly property var pills: ({music: musicPill, watching: watchingPill, reading: readingPill, today: todayPill, github: githubPill, updates: updatesPill,
        vault: vaultPill, resources: resources, battery: batteryPill, clock: clockPill, actions})
    readonly property var popups: ({music, watching, reading, photos, today, weather, updates, github: githubPill.children.find(item => item.hoverTarget !== undefined), home, capture, vault,
        resources: resourcePopup, battery, clock, tasks,
        actions: actions.children.find(item => item.objectName === "actionsMenu")})
    function visibleText(item, skipPopups = false) {
        if (!item.visible || (skipPopups && item.hoverTarget !== undefined))
            return [];
        const result = typeof item.text === "string" && item.text.length > 0 && item.iconSize === undefined
            ? [[item.text, item.elide !== Text.ElideNone && item.elide !== undefined, item.implicitWidth, item.textFormat === Text.PlainText]] : [];
        for (const child of item.children)
            result.push(...harness.visibleText(child, skipPopups));
        return result;
    }

    // What a frame does for the popups' ListViews, which draw a model's new rows then: the harness has no window, so no
    // frame comes.
    function settle(item) {
        if (typeof item.forceLayout === "function")
            item.forceLayout();
        for (const child of item.children)
            harness.settle(child);
    }

    function find(item, predicate) {
        for (const child of item.children) {
            if (predicate(child))
                return child;
            const match = harness.find(child, predicate);
            if (match)
                return match;
        }
        return null;
    }

    function applySample(sample) {
        Fixture.apply(sample);
        Battery.percentage = sample === "worst" ? 0.02 : 1;
    }

    StepTimer {
        interval: 150
        running: Config.ready
        onFired: {
            if (harness.step === 0) {
                Fixture.start();
                console.log("TEST startup: " + JSON.stringify([Fixture.active, SystemUpdates.count]));
                harness.applySample(harness.samples[harness.step++]);
                return;
            }
            const sample = harness.samples[harness.step - 1];
            const figures = {};
            const contents = {};
            for (const name of Object.keys(harness.pills)) {
                const item = harness.pills[name];
                figures[name] = [item.implicitWidth, harness.visibleText(item, true).map(row => row[0])];
            }
            for (const name of Object.keys(harness.popups)) {
                const item = harness.popups[name].contentItem;
                harness.settle(item);
                contents[name] = [item.implicitWidth, item.implicitHeight, harness.visibleText(item).slice(0, 80)];
            }
            const mediaIcons = [[watchingPill, "watchIcon"], [readingPill, "readIcon"]].map(([pill, name]) => harness.find(pill, item => item.objectName === name));
            const fills = mediaIcons.map(icon => icon && icon.visible ? icon.fill : null);
            console.log("TEST " + sample + ": " + JSON.stringify({figures, contents, fills, tasks: Vikunja.list.length}));
            if (sample === "worst" && Fixture.active) {
                const title = harness.find(mirroredWatching.contentItem, item => item.text?.includes("S12 E103"));
                const label = harness.find(mirroredWatching.contentItem, item => item.text === "User");
                const arrow = harness.find(mirroredRow, item => item.text?.startsWith("chevron_"));
                const fill = harness.find(mirrorProgress.contentItem, item => item.color === mirrorProgress.highlightColor);
                console.log("TEST rtl leading: " + JSON.stringify([
                    title.effectiveHorizontalAlignment === Text.AlignRight,
                    label.effectiveHorizontalAlignment === Text.AlignRight,
                    arrow.text, Math.round(100 * fill.width / mirrorProgress.contentItem.width),
                    Math.round(fill.mapToItem(mirrorProgress.contentItem, fill.width, 0).x)
                ]));
            }
            if (harness.step < harness.samples.length)
                harness.applySample(harness.samples[harness.step++]);
            else {
                console.log("TEST load ok: true");
                Qt.quit();
            }
        }
    }
}
'''


def install_fake_services(config):
    """The fixture's stand-ins for the services that read this machine: the weather, resources and battery."""
    services = config / 'services'
    shutil.copytree(SOURCE / 'services', services, dirs_exist_ok=True,
                    ignore=shutil.ignore_patterns('IdleInhibit.qml', 'KeyringStorage.qml', 'Translation.qml', 'Weather.qml', 'Battery.qml', 'ResourceUsage.qml'))
    (services / 'Weather.qml').write_text('''pragma Singleton
import QtQuick
import Quickshell
Singleton {
    property bool gpsActive: false
    property var data: ({temp: "—", tempFeelsLike: "—", lastRefresh: 0, uv: 0, wind: "", windDir: "",
        precip: "", humidity: "", visib: "", press: "", sunrise: "", sunset: ""})
}
''')
    (services / 'ResourceUsage.qml').write_text('''pragma Singleton
import QtQuick
import Quickshell
Singleton {
    property real memoryTotal: 1
    property real memoryFree: 0
    readonly property real memoryUsed: memoryTotal - memoryFree
    readonly property real memoryUsedPercentage: memoryUsed / memoryTotal
    property real swapTotal: 1
    property real swapFree: 0
    readonly property real swapUsed: swapTotal - swapFree
    readonly property real swapUsedPercentage: swapUsed / swapTotal
    property real cpuUsage: 0
    property var previousCpuStats: [0, 0]
}
''')
    (services / 'Battery.qml').write_text('''pragma Singleton
import QtQuick
import Quickshell
Singleton {
    property bool available: true
    property bool isPluggedIn: true
    property bool isCharging: false
    property bool isCritical: false
    property bool isLow: false
    property int chargeState: 4
    property real percentage: 1
    property real energyRate: 23
    property real timeToEmpty: 0
    property real timeToFull: 0
    property real health: 97
}
''')


class FixtureHarness(ShellHarnessTest):
    SHELL = HARNESS
    CONFIG = {'bar': {
        'weather': {'enable': True, 'enableGPS': False},
        'github': {'enable': True},
        'googleCalendar': {'enable': True},
        'homeserver': {'statusUrl': 'https://example.com/status', 'homepageUrl': 'https://example.com',
                       'beszelUrl': 'https://example.com/beszel'},
        'homeAssistant': {'foodDispensed': 'sensor.dispensed', 'foodPlanned': 'sensor.planned',
                          'co2': 'sensor.air_carbon_dioxide'},
    }, 'updates': {'enableCheck': False}, 'homeAssistant': {'sections': [
        {'title': 'Air', 'entities': ['sensor.air_temperature', 'sensor.air_humidity', {'entity': 'sensor.air_carbon_dioxide', 'high': 1200}]},
        {'title': 'Switches', 'entities': ['light.desk', 'switch.plug']},
        {'title': 'Food', 'entities': [{'entity': 'sensor.dispensed', 'total': 'sensor.planned', 'unit': 'g'},
                                       {'entity': 'button.feed', 'label': 'Feed now'}]}]}}

    def install_services(self):
        super().install_services()
        install_fake_services(self.config)

    def setUp(self):
        super().setUp()
        self.stub_bar_popups()


class FixtureTest(FixtureHarness):
    def test_fixture_loads_every_popup_and_pill_across_data_shapes(self):
        with mock.patch.dict(os.environ, {'QS_FIXTURE': 'worst'}):
            data = self.run_harness()
        self.assertEqual(json.loads(data['startup']), [True, 1001])
        states = {name: json.loads(data[name]) for name in ('demo', 'worst', 'empty', 'one')}
        self.assertEqual([states[name]['tasks'] for name in states], [4, 1001, 0, 1])
        for name, state in states.items():
            self.assertEqual(len(state['contents']), 16, name)
            self.assertEqual(len(state['figures']), 11, name)

        demo, worst, empty, one = (states[name] for name in ('demo', 'worst', 'empty', 'one'))

        def texts(sample, pane):
            return [row[0] for row in sample['contents'][pane][2]]
        # The loads hug their digits, the rest keep their width (test_bar_pill_fit_qml).
        for name in ('music', 'vault', 'battery', 'clock', 'actions'):
            with self.subTest(pill=name):
                self.assertEqual(demo['figures'][name][0], worst['figures'][name][0])
        # The worst day: a thousand updates, twenty of your pull requests open and one to review
        for name, count in (('updates', '999+'), ('github', '21'), ('battery', '2%'), ('watching', '6')):
            with self.subTest(pill=name):
                self.assertIn(count, worst['figures'][name][1])
        self.assertIn('1', one['figures']['watching'][1])
        # The music and Reading pills are their icon alone, whatever else is going on; nothing new leaves Watching's
        # icon alone.
        for sample in (demo, worst, empty, one):
            self.assertEqual(sample['figures']['music'][1], [])
            self.assertEqual(sample['figures']['reading'][1], [])
        self.assertEqual(empty['figures']['watching'][1], [])
        # The Watching and Reading icons are always there, each filled only while there's something.
        for name, (watch, read) in (('demo', (1, 1)), ('worst', (1, 1)), ('empty', (0, 0)), ('one', (1, 1))):
            with self.subTest(media=name):
                fills = states[name]['fills']
                self.assertNotIn(None, fills)
                self.assertEqual(fills, [watch, read])
        self.assertEqual(worst['figures']['resources'][1], ['100', '98', '100'])

        # The worst day's events are minutes ahead of now; in the day's last 20 minutes they pile up at 23:59
        # and which of them the six rows keep is a toss-up, so the one named here may not be among them.
        now = datetime.datetime.now()
        late = (24 * 60 - (now.hour * 60 + now.minute)) <= 20
        for pane, prefix in (
            ('github', 'Aleksandra'), ('github', 'Keep <b>release candidates</b>'),
            ('today', 'Quarterly planning with'),
            ('home', 'Wohnzimmerbeleuchtung'), ('weather', 'Villa de Santa María'),
        ):
            with self.subTest(pane=pane, text=prefix):
                width, _, text = worst['contents'][pane]
                # The Home card is as wide as Reading's and Watching's (Appearance.sizes.mediaCardColumnWidth); a long name
                # elides rather than widening any of them
                self.assertLessEqual(width, 524 if pane == 'home' else 440)
                if pane == 'today' and late:
                    continue
                self.assertTrue(any(value.startswith(prefix) and elides and plain for value, elides, _, plain in text), text)

        for pane, label in (
            ('today', 'Nothing scheduled for today'), ('today', 'Weather unavailable'),
            ('weather', 'Weather data unavailable'), ('updates', 'Up to date'),
            ('github', 'No pull requests to review.'),
            ('home', 'Offline'),
            ('vault', 'Nothing in the vault'), ('tasks', 'Nothing here!'),
        ):
            with self.subTest(pane=pane, empty=label):
                self.assertIn(label, texts(empty, pane))
        self.assertIn('Feed now', texts(one, 'home'))
        self.assertIn('1 item', texts(one, 'vault'))
        self.assertEqual(json.loads(data['rtl leading']), [True, True, 'chevron_left', 84, 100])
        self.assertIn('Recording 02:14', texts(worst, 'capture'))
        self.assertIn('Stop', texts(worst, 'capture'))
        self.assertIn('Screenshot the whole screen', texts(demo, 'capture'))
        self.assertIn('Feed now', texts(demo, 'home'))
        self.assertIn('See all 106', texts(worst, 'watching'))  # Each viewer is a row, the first three, then a page of all
        self.assertTrue(any(value.startswith('銀河鉄道の夜') and elides and plain for value, elides, _, plain in worst['contents']['watching'][2]))
        self.assertIn('Failed', texts(worst, 'watching'))  # A failed download is a row of its own, to try again or remove
        self.assertNotIn('Downloads', texts(empty, 'watching'))
        self.assertIn('Night Train (1977)', texts(one, 'watching'))  # One download names itself
        self.assertIn('6 new', texts(worst, 'watching'))
        self.assertIn('See all 6', texts(worst, 'watching'))  # What came in, the first three listed
        self.assertIn('Nothing half read', texts(empty, 'reading'))
        self.assertIn('Nothing in Immich yet', texts(empty, 'photos'))
        self.assertIn('1 year ago', texts(worst, 'photos'))  # Immich's On this day, the latest year first
        self.assertTrue(any(text.startswith('Die unendliche') for text in texts(worst, 'reading')))  # Kavita's next book
        self.assertIn('🦊', texts(worst, 'vault'))
        self.assertFalse(any('NaN' in value for value in texts(worst, 'today')))

        # Clock and Today: the worst day is more than Today's six rows (12 events and 2 overdue tasks),
        # its titles elide in the clock's day list too, which has no list of its own for today, and the Today
        # pill is the weather now, its icon alone with no reading.
        self.assertIn('See all 14', texts(worst, 'today'))  # Six rows, then a page of all fourteen
        self.assertFalse(any(value.endswith(' more') for value in texts(worst, 'clock')))
        _, _, text = worst['contents']['clock']
        self.assertTrue(any(value.startswith('Quarterly planning with') and elides for value, elides, _, _ in text), text)
        self.assertNotIn('Nothing scheduled for today', texts(empty, 'clock'))
        self.assertEqual(empty['figures']['today'][1], [])
        self.assertEqual(demo['figures']['today'][1], ['4°'])
        self.assertEqual(worst['figures']['today'][1], ['−19.5°'])
        self.assertIn('Dentist', texts(one, 'clock'))
        self.assertIn("Birthday", texts(demo, 'today'))  # All day, so it shows whatever the hour


class FixtureOffTest(FixtureHarness):
    # Without the fixture the services are real: nothing in this config reaches GitHub or Google
    CONFIG = {'bar': {'weather': {'enable': False}}, 'updates': {'enableCheck': False}}

    def test_fixture_is_off_without_an_explicit_opt_in(self):
        with mock.patch.dict(os.environ, {'QS_FIXTURE': ''}):
            data = self.run_harness()
        self.assertEqual(json.loads(data['startup']), [False, 0])


if __name__ == '__main__':
    unittest.main()
