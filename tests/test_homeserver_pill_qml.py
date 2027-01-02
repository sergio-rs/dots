#!/usr/bin/env python3
"""The calm bar's Homeserver pill and popup in isolated, offscreen Quickshell (tests/shell_harness.py): what
the pill says per state and in which colour, the popup's issues first, then the machine's figures and the
services, and its Backrest row through scripts/homeserver/homeserver.py against the fake servers and keyring of
test_homeserver_bar.py. Nothing reaches the real server or keyring.
Run with: python3 tests/run.py homeserver_pill
"""
import base64
import json
import os
import shutil
import tempfile
import unittest
import urllib.parse
from pathlib import Path
from unittest import mock

from shell_harness import OFFLINE_CONFIG, ShellHarnessTest, SOURCE, merged
from test_homeserver_bar import AREAS, BACKREST_LOGIN, FakeServer, fake_tools

HELPERS = '''
    function find(item, predicate) {
        for (const child of item.children) {
            if (predicate(child))
                return child;
            const match = harnessRoot.find(child, predicate);
            if (match)
                return match;
        }
        return null;
    }
    function visibleText(item) {
        if (!item.visible)
            return [];
        const text = typeof item.text === "string" && item.text.length > 0 && item.iconSize === undefined ? [item.text] : [];
        for (const child of item.children)
            text.push(...harnessRoot.visibleText(child));
        return text;
    }
'''

BACKUP_HARNESS = '''//@ pragma UseQApplication
//@ pragma Env QT_QUICK_CONTROLS_STYLE=Basic
import qs.modules.common
import qs.modules.ii.bar.homeserver
import qs.services
import QtQuick
import Quickshell

ShellRoot {
    id: harnessRoot
    HomeserverPopup {
        id: popup
        hoverTarget: Item {}
    }
    readonly property bool started: Homeserver.enabled || true
    property int waited: 0
%(helpers)s
    StepTimer {
        interval: 100
        running: Config.ready
        onFired: {
            harnessRoot.waited += interval;
            if (Homeserver.backupState === "" && harnessRoot.waited < 10000)
                return;
            console.log("TEST backup: " + JSON.stringify([Homeserver.backupState, Homeserver.backup, Homeserver.failing]));
            console.log("TEST popup: " + JSON.stringify(harnessRoot.visibleText(popup.contentItem)));
            console.log("TEST load ok: true");
            Qt.quit();
        }
    }
}
''' % {'helpers': HELPERS}


class HomeserverPopupDataTest(ShellHarnessTest):
    """The popup's Backrest row, end to end through the script."""
    SHELL = BACKUP_HARNESS
    KEPT_SERVICES = ShellHarnessTest.KEPT_SERVICES + ('Homeserver.qml', 'LeftSidebar.qml', 'Vikunja.qml', 'HomeAssistant.qml')

    def setUp(self):
        self.fake = FakeServer()
        self.addCleanup(self.fake.close)
        self.tools = Path(tempfile.mkdtemp(prefix='homeserver-pill-bin-'))
        fake_tools(self.tools)
        path = os.environ['PATH']
        os.environ['PATH'] = f'{self.tools}:{path}'
        self.addCleanup(os.environ.__setitem__, 'PATH', path)
        self.CONFIG = {'bar': {'homeserver': {'enable': True, 'backrestUrl': self.fake.url, 'immichUrl': 'https://photos.example',
                                              'areas': AREAS}}}
        super().setUp()
        self.stub_bar_popups()

    def test_a_failed_backup_is_what_needs_a_look(self):
        values = self.run_harness()
        self.assertEqual(json.loads(values['backup']), ['ok', {'plan': 'pictures', 'at': 180, 'ok': False,
                                                               'error': 'repository is locked'}, True])
        shown = json.loads(values['popup'])
        self.assertLess(shown.index('Backup'), shown.index('Open'))
        self.assertTrue([text for text in shown if text.startswith('Failed ') and text.endswith(' ago · pictures · repository is locked')], shown)

    def test_without_keys_each_part_says_how_to_set_it_up(self):
        os.environ['FAKE_BACKREST_LOGIN'] = ''
        self.addCleanup(os.environ.pop, 'FAKE_BACKREST_LOGIN')
        values = self.run_harness()
        self.assertEqual(json.loads(values['backup'])[:2], ['not_configured', None])
        shown = json.loads(values['popup'])
        command = 'secret-tool store --label="illogical-impulse-bar backrest" service illogical-impulse-bar account backrest'
        self.assertTrue(any(command in text for text in shown), shown)


STATES_HARNESS = '''//@ pragma UseQApplication
//@ pragma Env QT_QUICK_CONTROLS_STYLE=Basic
import qs
import qs.modules.common
import qs.modules.ii.bar.homeserver
import qs.services
import QtQuick
import Quickshell

ShellRoot {
    id: harnessRoot
    FloatingWindow {
        implicitWidth: 400
        implicitHeight: 40
        HomeserverBar { id: pill }
    }
    HomeserverPopup { id: popup; hoverTarget: pill }
%(helpers)s
    function monitor(name, up, message) {
        return { "id": name, "name": name, "state": up ? "up" : "down", "since": Date.now() - 754000, "message": message ?? "" };
    }
    readonly property var live: ["Jellyfin", "Seerr", "Sonarr", "Radarr", "Prowlarr", "Bazarr", "Decypharr", "arr-recovery",
        "Debrid search adapter", "Homepage", "Backrest", "Beszel", "FlareSolverr", "Notifications", "Sure", "Vikunja",
        "Vaultwarden", "Syncthing", "Home Assistant", "Kavita", "Shelfmark", "Suwayomi", "Deploy", "Debrid mount"]
    // Every live check up, but those given: name -> [up, message].
    function checks(changes) {
        return harnessRoot.live.map(name => harnessRoot.monitor(name, changes[name]?.[0] ?? true,
            changes[name]?.[1] ?? (name === "Deploy" ? "deployed" : "")));
    }
    function read(monitors) { // The status page's answer
        Homeserver.statusLoad.succeed({ monitors });
    }
    function machine(disk) {
        return { "name": "atlas", "cpu": 12, "memPercent": 40, "memUsed": 6, "memTotal": 16, "diskPercent": disk,
            "diskUsed": disk * 10, "diskTotal": 1000, "temperature": 50, "load": [1, 1, 1], "uptime": 100 };
    }
    function calm() {
        harnessRoot.read(harnessRoot.checks({}));
        Homeserver.machineLoad.succeed(harnessRoot.machine(77));
        Homeserver.backup = { "plan": "appdata", "at": Date.now() - 7200000, "ok": true, "error": "" };
        HomeAssistant.load.succeed({ "sensor.dispensed": { "state": "28", "unit": "", "name": "" }, "sensor.planned": { "state": "56", "unit": "", "name": "" },
            "light.desk": { "state": "on", "unit": "", "name": "Desk light" } });
    }
    readonly property var steps: [
        ["calm", () => harnessRoot.calm()],
        ["behind", () => harnessRoot.read(harnessRoot.checks({ "Deploy": [true, "behind 3"] }))],
        ["disk", () => { harnessRoot.read(harnessRoot.checks({})); Homeserver.machineLoad.succeed(harnessRoot.machine(95)); }],
        ["down", () => { Homeserver.machineLoad.succeed(harnessRoot.machine(77)); harnessRoot.read(harnessRoot.checks({ "Sonarr": [false, "timeout"] })); }],
        ["deploy failed", () => harnessRoot.read(harnessRoot.checks({ "Deploy": [false, "deploy failed"] }))],
        ["mount down", () => harnessRoot.read(harnessRoot.checks({ "Debrid mount": [false, "not listing"] }))],
        ["backup failed", () => { harnessRoot.read(harnessRoot.checks({})); Homeserver.backup = { "plan": "pictures", "at": Date.now(), "ok": false, "error": "locked" }; }],
        ["down and behind", () => { harnessRoot.calm(); harnessRoot.read(harnessRoot.checks({ "Sonarr": [false, "timeout"], "Deploy": [true, "behind 3"] })); Homeserver.machineLoad.succeed(harnessRoot.machine(95)); }],
    ]
    function colourName(colour) {
        return Qt.colorEqual(colour, Appearance.colors.colError) ? "red" : Qt.colorEqual(colour, Tokens.color.warning) ? "amber"
            : colour.a === 0 ? "none" : colour.toString();
    }
    // The rows of Needs a look, then the machine's figures: each list's own items
    function listed() {
        const rows = [];
        const walk = item => {
            for (const child of item.children)
                child.modelData !== undefined ? rows.push(child) : walk(child);
        };
        for (const name of ["issues", "figures"])
            walk(harnessRoot.find(popup.contentItem, child => child.objectName === name));
        return rows;
    }
    property var before: null
    property var was: []
    property var pills: ({})
    property int at: -1
    StepTimer {
        interval: 100
        running: Config.ready
        onFired: {
            if (harnessRoot.at >= 0 && harnessRoot.at < harnessRoot.steps.length) {
                const [name] = harnessRoot.steps[harnessRoot.at];
                harnessRoot.pills[name] = [pill.figure.text, pill.kind === "none" ? "none" : harnessRoot.colourName(pill.figure.color)];
            }
            harnessRoot.at += 1;
            if (harnessRoot.at < harnessRoot.steps.length) {
                harnessRoot.steps[harnessRoot.at][1]();
                return;
            }
            if (harnessRoot.before === null) {
                console.log("TEST pills: " + JSON.stringify(harnessRoot.pills));
                console.log("TEST areas: " + JSON.stringify(ServerReport.areas.map(area => [area.label, area.rows.map(row => [row.label, row.level])])));
                console.log("TEST popup: " + JSON.stringify(harnessRoot.visibleText(popup.contentItem)));
                console.log("TEST shortcuts: " + JSON.stringify(ServerReport.shortcuts.map(shortcut => [shortcut.label, shortcut.url])));
                ServerReport.shortcuts.filter(shortcut => shortcut.inShell).forEach(ServerReport.open);
                console.log("TEST in shell: " + JSON.stringify([ServerReport.shortcuts.filter(shortcut => shortcut.inShell).map(shortcut => shortcut.label),
                    GlobalStates.sidebarLeftOpen, LeftSidebar.tab, GlobalStates.sidebarRightOpen, Persistent.states.sidebar.bottomGroup.tab,
                    Persistent.states.sidebar.bottomGroup.collapsed]));
                ForkConfig.options.library.photos = ForkConfig.options.todo.vikunja.enable = false;
                console.log("TEST modules off: " + JSON.stringify(ServerReport.shortcuts.filter(shortcut => shortcut.inShell).length));
                ForkConfig.options.library.photos = ForkConfig.options.todo.vikunja.enable = true;
                // The next reading: every row's data is made again, the deploy's and the disk's with other figures
                harnessRoot.before = harnessRoot.listed();
                harnessRoot.was = harnessRoot.before.map(row => row.value || row.subtitle);
                harnessRoot.read(harnessRoot.checks({ "Sonarr": [false, "timeout"], "Deploy": [true, "behind 4"] }));
                Homeserver.machineLoad.succeed(harnessRoot.machine(97));
                return;
            }
            const after = harnessRoot.listed();
            console.log("TEST next reading: " + JSON.stringify({ was: harnessRoot.was, now: after.map(row => row.value || row.subtitle),
                kept: after.map((row, at) => row === harnessRoot.before[at]) }));
            HomeAssistant.load.fail("not_configured", "no token");
            Homeserver.statusLoad.fail("unreachable", "no answer from status.example");
            Homeserver.machineLoad.fail("unreachable", "no answer from metrics.example");
            console.log("TEST lost machine: " + JSON.stringify(harnessRoot.visibleText(harnessRoot.find(popup.contentItem, item => item.objectName === "machine"))));
            Homeserver.machineLoad.clear();
            Homeserver.machineLoad.begin();
            console.log("TEST unread machine: " + JSON.stringify(harnessRoot.visibleText(harnessRoot.find(popup.contentItem, item => item.objectName === "machine"))));
            console.log("TEST unset popup: " + JSON.stringify(harnessRoot.visibleText(popup.contentItem)));
            console.log("TEST load ok: true");
            Qt.quit();
        }
    }
}
''' % {'helpers': HELPERS}


class HomeserverPillTest(ShellHarnessTest):
    SHELL = STATES_HARNESS
    KEPT_SERVICES = ShellHarnessTest.KEPT_SERVICES + ('Homeserver.qml', 'HomeAssistant.qml', 'LeftSidebar.qml', 'Vikunja.qml')
    CONFIG = {'library': {'photos': True, 'immichUrl': 'https://photos.example'}, 'todo': {'vikunja': {'enable': True}},
              'bar': {'homeserver': {'beszelUrl': 'https://metrics.example', 'immichUrl': 'https://photos.example',
                                     'vikunjaUrl': 'https://tasks.example', 'areas': AREAS},
                      'jellyfin': {'url': 'https://jellyfin.example'},
                      'homeAssistant': {'foodDispensed': 'sensor.dispensed', 'foodPlanned': 'sensor.planned'}},
              'homeAssistant': {'sections': [{'title': 'Lights', 'entities': ['light.desk']}]}}

    def run_once(self):
        self.stub_bar_popups()
        # What the right sidebar tells as it opens, less the desktop's notification server
        (self.config / 'services/Notifications.qml').write_text('pragma Singleton\nimport Quickshell\nSingleton {\n'
                                                                '    function timeoutAll() {}\n    function markAllRead() {}\n}\n')
        self.values = self.run_harness()

    def test_the_pill_says_the_worst_thing_red_on_a_failure_amber_on_attention(self):
        self.assertEqual(json.loads(self.values['pills']), {
            'calm': ['', 'none'], 'behind': ['3 behind', 'amber'], 'disk': ['Disk 95%', 'amber'], 'down': ['1 down', 'red'],
            'deploy failed': ['1 down', 'red'], 'mount down': ['1 down', 'red'], 'backup failed': ['Backup failed', 'red'],
            'down and behind': ['1 down', 'red']})

    def test_anything_down_comes_first_within_and_across_areas(self):
        areas = json.loads(self.values['areas'])
        self.assertEqual([area for area, _ in areas], ['Media', 'Infra', 'Home'])
        media, infra, home = (dict(rows) for _, rows in areas)
        self.assertEqual([row for row, _ in areas[0][1]][0], 'arr')
        self.assertEqual(media, {'arr': 2, 'Jellyfin': 0, 'Seerr': 0, 'Debrid': 0, 'Books and manga': 0})
        self.assertEqual([row for row, _ in areas[1][1]], ['Deploy', 'Disk', 'Backup', 'Apps', 'CPU and memory'])
        self.assertEqual(infra['Deploy'], 1)
        self.assertEqual(home, {'Home Assistant': 0})
        shown = json.loads(self.values['popup'])
        order = [shown.index(text) for text in ('Down for 12 min · Sonarr · timeout', 'Behind by 3', '95% · 50 GB free', '12%', '40%', '50 °C')]
        self.assertEqual(order, sorted(order), shown)
        for text in ('Media', '3 visits today', 'Desk light', 'appdata · 2 h'):
            self.assertNotIn(text, shown)

    def test_the_next_reading_changes_a_rows_figures_and_keeps_the_row(self):
        """A reading makes every row's data again: a row rebuilt for it fades in again about once a minute."""
        reading = json.loads(self.values['next reading'])
        self.assertEqual(reading['was'], ['Down for 12 min · Sonarr · timeout', 'Behind by 3', '95% · 50 GB free', '12%', '40%', '95%', '50 °C', '1.00', '0 h'])
        self.assertEqual(reading['now'], ['Down for 12 min · Sonarr · timeout', 'Behind by 4', '97% · 30 GB free', '12%', '40%', '97%', '50 °C', '1.00', '0 h'])
        self.assertEqual(reading['kept'], [True] * 9)

    def test_figures_beszel_no_longer_answers_for_say_since_when_and_why(self):
        lost = json.loads(self.values['lost machine'])
        self.assertTrue([text for text in lost if text.startswith("Couldn't refresh · from ")], lost)
        self.assertIn('no answer from metrics.example', lost)
        self.assertIn('97%', lost)
        self.assertIn('Loading…', json.loads(self.values['unread machine']))

    def test_only_the_shortcuts_with_an_address_show(self):
        self.assertEqual(json.loads(self.values['shortcuts']), [
            ['Immich', 'https://photos.example'],
            ['Vikunja', 'https://tasks.example'], ['Beszel', 'https://metrics.example']])

    def test_immich_and_vikunja_open_in_the_shell(self):
        self.assertEqual(json.loads(self.values['in shell']), [['Immich', 'Vikunja'], True, 'photos', True, 1, False])
        self.assertEqual(self.values['modules off'], '0', 'their web pages, as before')

    def test_a_missing_token_or_the_server_offline_says_so(self):
        shown = json.loads(self.values['unset popup'])
        self.assertIn('Offline', shown)
        self.assertIn("Couldn't read the status page.", shown)
        command = 'secret-tool store --label="illogical-impulse-bar home-assistant" service illogical-impulse-bar account home-assistant'
        self.assertTrue(any(command in text for text in shown), shown)
        self.assertNotIn('arr', shown)


OPTIONS_HARNESS = '''//@ pragma UseQApplication
//@ pragma Env QT_QUICK_CONTROLS_STYLE=Basic
import qs.modules.common
import qs.modules.ii.bar.homeserver
import qs.services
import QtQuick
import Quickshell

ShellRoot {
    id: harnessRoot
    FloatingWindow {
        implicitWidth: 600
        implicitHeight: 40
        HomeserverBar { id: pill }
    }
    HomeserverPopup { id: popup; hoverTarget: pill }
%(helpers)s
    function monitor(name, up, message) {
        return { "id": name, "name": name, "state": up ? "up" : "down", "since": Date.now() - 754000, "message": message ?? "" };
    }
    readonly property var live: ["Jellyfin", "Seerr", "Sonarr", "Radarr", "Prowlarr", "Bazarr", "Decypharr", "arr-recovery",
        "Debrid search adapter", "Homepage", "Backrest", "Beszel", "FlareSolverr", "Notifications", "Sure", "Vikunja",
        "Vaultwarden", "Syncthing", "Home Assistant", "Kavita", "Shelfmark", "Suwayomi", "Deploy", "Debrid mount"]
    // Every live check up but those named down; Deploy's message given.
    function checks(down, deploy) {
        return harnessRoot.live.map(name => harnessRoot.monitor(name, !down.includes(name),
            name === "Deploy" ? deploy ?? "deployed" : down.includes(name) ? "timeout" : ""));
    }
    function read(monitors) { // The status page's answer
        Homeserver.statusLoad.succeed({ monitors });
    }
    function machine(disk) {
        return { "name": "atlas", "cpu": 12, "memPercent": 40, "memUsed": 6, "memTotal": 16, "diskPercent": disk,
            "diskUsed": disk * 10, "diskTotal": 1000, "temperature": 50, "load": [1, 1, 1], "uptime": 100000 };
    }
    function set(down, deploy, disk, backupOk) {
        harnessRoot.read(harnessRoot.checks(down, deploy));
        Homeserver.machineLoad.succeed(harnessRoot.machine(disk));
        Homeserver.backup = { "plan": "pictures", "at": Date.now() - 7200000, "ok": backupOk, "error": backupOk ? "" : "locked" };
    }
    readonly property var states: [
        ["fine", () => harnessRoot.set([], null, 77, true)],
        ["fine, little disk", () => harnessRoot.set([], null, 8, true)],
        ["one down", () => harnessRoot.set(["Sonarr"], null, 77, true)],
        ["twelve down", () => harnessRoot.set(harnessRoot.live.slice(0, 12), null, 77, true)],
        ["long name down", () => harnessRoot.set(["Debrid search adapter"], null, 77, true)],
        ["backup failed", () => harnessRoot.set([], null, 77, false)],
        ["behind", () => harnessRoot.set([], "behind 3", 77, true)],
        ["far behind", () => harnessRoot.set([], "behind 1240", 77, true)],
        ["disk", () => harnessRoot.set([], null, 93, true)],
        ["disk full", () => harnessRoot.set([], null, 100, true)],
    ]
    // The pill's own text, without its popup's parked content.
    function pillText() {
        const text = [];
        for (const child of pill.children) {
            if (child.hoverTarget === undefined)
                text.push(...harnessRoot.visibleText(child));
        }
        return text;
    }
    function colourName(colour) {
        return Qt.colorEqual(colour, Appearance.colors.colError) ? "red" : Qt.colorEqual(colour, Tokens.color.warning) ? "amber"
            : Qt.colorEqual(colour, Appearance.colors.colOnLayer1) ? "plain" : colour.a === 0 ? "none" : colour.toString();
    }
    readonly property var steps: harnessRoot.states
    property var pills: ({})
    property int at: -1
    property bool settled: false
    // Two ticks a state, so the layout has taken in a change of text before the pill is measured.
    StepTimer {
        interval: 100
        running: Config.ready
        onFired: {
            harnessRoot.settled = !harnessRoot.settled;
            if (!harnessRoot.settled && harnessRoot.at >= 0)
                return;
            if (harnessRoot.at >= 0) {
                const [name] = harnessRoot.steps[harnessRoot.at];
                harnessRoot.pills[name] = { text: harnessRoot.pillText(), kind: pill.kind, colour: harnessRoot.colourName(pill.figure.color),
                    width: pill.implicitWidth };
            }
            harnessRoot.at += 1;
            if (harnessRoot.at < harnessRoot.steps.length) {
                harnessRoot.steps[harnessRoot.at][1]();
                return;
            }
            console.log("TEST pills: " + JSON.stringify(harnessRoot.pills));
            harnessRoot.set(["Sonarr"], "behind 3", 95, true);
            console.log("TEST simple issues: " + JSON.stringify(ServerReport.issues.map(row => [row.label, row.level])));
            console.log("TEST simple popup: " + JSON.stringify(harnessRoot.visibleText(popup.contentItem)));
            harnessRoot.set([], null, 77, true);
            console.log("TEST simple fine: " + JSON.stringify(harnessRoot.visibleText(popup.contentItem)));
            console.log("TEST load ok: true");
            Qt.quit();
        }
    }
}
''' % {'helpers': HELPERS}


class HomeserverOptionsTest(ShellHarnessTest):
    """The pill over each state, and the popup with something wrong and with nothing."""
    SHELL = OPTIONS_HARNESS
    KEPT_SERVICES = ShellHarnessTest.KEPT_SERVICES + ('Homeserver.qml', 'LeftSidebar.qml', 'Vikunja.qml', 'HomeAssistant.qml')
    CONFIG = {'bar': {'homeserver': {'beszelUrl': 'https://metrics.example', 'areas': AREAS, 'sidebarTab': False},
                      'jellyfin': {'url': 'https://jellyfin.example'}}}

    def run_once(self):
        self.stub_bar_popups()
        self.values = self.run_harness()
        self.pills = json.loads(self.values['pills'])

    def test_the_pill_says_the_worst_thing_only_while_something_is_wrong(self):
        self.assertEqual({name: (seen['text'], seen['colour'] if seen['text'] else None) for name, seen in self.pills.items()}, {
            'fine': ([], None), 'fine, little disk': ([], None),
            'one down': (['1 down'], 'red'), 'twelve down': (['12 down'], 'red'),
            'long name down': (['1 down'], 'red'), 'backup failed': (['Backup failed'], 'red'),
            'behind': (['3 behind'], 'amber'), 'far behind': (['99+ behind'], 'amber'),
            'disk': (['Disk 93%'], 'amber'), 'disk full': (['Disk 100%'], 'amber')})
        widths = {name: seen['width'] for name, seen in self.pills.items()}
        self.assertEqual(widths['fine'], widths['fine, little disk'])
        self.assertEqual(widths['one down'], widths['long name down'])
        self.assertTrue(all(widths[name] > widths['fine'] for name in widths if self.pills[name]['text']), widths)

    def test_the_simple_popup_lists_what_needs_a_look_first(self):
        self.assertEqual(json.loads(self.values['simple issues']), [['arr', 2], ['Deploy', 1], ['Disk', 1]])
        shown = json.loads(self.values['simple popup'])
        order = [shown.index(text) for text in ('arr', 'Down for 12 min · Sonarr · timeout', 'Deploy', 'Behind by 3', 'Disk', '95% · 50 GB free',
                                                'CPU', '12%', 'Temperature', '50 °C', 'Uptime', '1 d', 'Open', 'Beszel')]
        self.assertEqual(order, sorted(order), shown)
        self.assertNotIn('All fine', shown)
        for gone in ('Media', 'Infra', 'Request a film or series'):
            self.assertNotIn(gone, shown)
        fine = json.loads(self.values['simple fine'])
        self.assertNotIn('Behind by 3', fine)
        self.assertEqual(fine[:3], ['atlas', '24 of 24 checks up · 0 s ago', 'CPU'])  # Nothing between the header and the figures


FIXTURE_HARNESS = '''//@ pragma UseQApplication
//@ pragma Env QT_QUICK_CONTROLS_STYLE=Basic
import qs.modules.common
import qs.modules.ii.bar.homeserver
import qs.services
import QtQuick
import Quickshell

ShellRoot {
    id: harnessRoot
    FloatingWindow {
        implicitWidth: 400
        implicitHeight: 40
        HomeserverBar { id: pill }
    }
    HomeserverPopup { id: popup; hoverTarget: pill }
%(helpers)s
    function colourName(colour) {
        return Qt.colorEqual(colour, Appearance.colors.colError) ? "red" : Qt.colorEqual(colour, Tokens.color.warning) ? "amber"
            : colour.a === 0 ? "none" : colour.toString();
    }
    readonly property var modes: ["demo", "worst", "empty", "one"]
    property int at: -1
    property var seen: ({})
    StepTimer {
        interval: 150
        running: Config.ready
        onFired: {
            if (harnessRoot.at >= 0)
                harnessRoot.seen[harnessRoot.modes[harnessRoot.at]] = {
                    pill: [pill.kind, pill.figure.text, pill.kind === "none" ? "none" : harnessRoot.colourName(pill.figure.color)],
                    width: popup.contentItem.implicitWidth,
                    areas: ServerReport.areas.map(area => [area.label, area.rows.map(row => [row.label, row.level])]),
                    issues: ServerReport.issues.map(row => row.level),
                    text: harnessRoot.visibleText(popup.contentItem)
                };
            harnessRoot.at += 1;
            if (harnessRoot.at < harnessRoot.modes.length) {
                Fixture.apply(harnessRoot.modes[harnessRoot.at]);
                return;
            }
            console.log("TEST fixture: " + JSON.stringify(harnessRoot.seen));
            console.log("TEST load ok: true");
            Qt.quit();
        }
    }
}
''' % {'helpers': HELPERS}


class HomeserverFixtureTest(ShellHarnessTest):
    """The pill and popup over the fixture's four shapes of data (modules/common/Fixture.qml)."""
    SHELL = FIXTURE_HARNESS
    CONFIG = {'bar': {
        'homeserver': {'statusUrl': 'https://example.com/status', 'beszelUrl': 'https://example.com/beszel', 'areas': AREAS},
        'jellyfin': {'seerrUrl': 'https://requests.example'},
        'homeAssistant': {'foodDispensed': 'sensor.dispensed', 'foodPlanned': 'sensor.planned'},
    }, 'updates': {'enableCheck': False}, 'homeAssistant': {'sections': [{'title': 'Lights', 'entities': ['light.desk']}]}}

    def install_services(self):
        super().install_services()
        shutil.copytree(SOURCE / 'services', self.config / 'services', dirs_exist_ok=True,
                        ignore=shutil.ignore_patterns('IdleInhibit.qml', 'KeyringStorage.qml', 'Translation.qml', 'Battery.qml'))

    def run_once(self):
        self.stub_bar_popups()
        with mock.patch.dict(os.environ, {'QS_FIXTURE': 'demo'}):
            self.seen = json.loads(self.run_harness()['fixture'])

    def test_the_pill_and_the_popups_width_across_the_data(self):
        self.assertEqual({mode: seen['pill'] for mode, seen in self.seen.items()}, {
            'demo': ['down', '1 down', 'red'], 'worst': ['down', '90 down', 'red'], 'empty': ['offline', 'Offline', 'red'],
            'one': ['down', '1 down', 'red']})
        # Longest titles elide rather than widen it: one column.
        self.assertEqual({seen['width'] for seen in self.seen.values()}, {340})

    def test_worst_shows_every_failure_down_first(self):
        worst = self.seen['worst']
        self.assertEqual([area for area, _ in worst['areas']], ['Media', 'Home', 'Infra'])
        media, home, infra = (dict(rows) for _, rows in worst['areas'])
        self.assertEqual(set(media.values()), {2})
        self.assertEqual(home['Home Assistant'], 2)
        self.assertEqual([row for row, _ in worst['areas'][2][1]][:2], ['Backup', 'Apps'])
        self.assertEqual(infra['Deploy'], 1)
        self.assertEqual(worst['issues'], sorted(worst['issues'], reverse=True))
        self.assertNotIn('All fine', worst['text'])
        self.assertIn('Memory', worst['text'])
        self.assertTrue(any('Timed out after 48 s' in text for text in worst['text']), worst['text'])
        # The first three issues, then See all of them, on a page of the card
        self.assertIn('See all %d' % len(worst['issues']), worst['text'])

    def test_empty_and_one(self):
        empty, one = self.seen['empty'], self.seen['one']
        for text in ('Offline', "Couldn't read the status page.", "Couldn't reach Home Assistant.", 'no answer from backup.example'):
            self.assertIn(text, empty['text'])
        # One check, down and in no row of the table: Apps takes it.
        self.assertEqual(dict(dict(one['areas'])['Infra'])['Apps'], 2)


DETAILS_HARNESS = '''//@ pragma UseQApplication
//@ pragma Env QT_QUICK_CONTROLS_STYLE=Basic
import qs.modules.common
import qs.modules.ii.bar.homeserver
import qs.services
import QtQuick
import Quickshell

ShellRoot {
    id: harnessRoot
    HomeserverPopup {
        id: popup
        maxContentHeight: 3000
        hoverTarget: Item {}
    }
%(helpers)s
    readonly property real now: Date.now()
    readonly property int minute: 60000
    function check(name, state, changes) { // Up for the 99 minutes a strip covers, but for its changes
        const from = harnessRoot.now - 99 * harnessRoot.minute;
        return Object.assign({ id: name, name, state, since: from, whole: false, checked: harnessRoot.now, message: "", uptime: 1, ping: 20,
            from, strip: "u".repeat(50), own: "u".repeat(50), lastDown: null }, changes);
    }
    readonly property var checks: [harnessRoot.check("Kavita", "up", {}),
        harnessRoot.check("Vikunja", "up", { strip: "u".repeat(20) + "dddd" + "u".repeat(26), lastDown: { from: harnessRoot.now - 60 * harnessRoot.minute, to: harnessRoot.now - 51 * harnessRoot.minute } }),
        harnessRoot.check("Syncthing", "old", { since: harnessRoot.now - 300 * harnessRoot.minute }),
        harnessRoot.check("Seerr", "pending", { since: harnessRoot.now - 2 * harnessRoot.minute }),
        harnessRoot.check("Sonarr", "down", { since: harnessRoot.now - 12 * harnessRoot.minute, message: "Request failed with status code 502", uptime: 0.981, strip: "u".repeat(44) + "dddddd" }),
        harnessRoot.check("Jellyfin", "down", { whole: true, message: "timeout", strip: "d".repeat(50) })]
    function read(checks) {
        const some = checks.length > 0;
        Homeserver.statusLoad.succeed({ monitors: checks, from: some ? harnessRoot.now - 99 * harnessRoot.minute : 0, to: some ? harnessRoot.now : 0, strip: "u".repeat(50) });
    }
    readonly property var machine: ({ "name": "atlas", "cpu": 12, "memPercent": 40, "memUsed": 6, "memTotal": 16, "diskPercent": 93, "diskUsed": 930,
        "diskTotal": 1000, "temperature": 50, "load": [1, 1, 1], "uptime": 100000 })
    function history() { // Over 90%% for 6 hours, with an hour Beszel missed in them
        const day = value => Array.from({ length: 72 }, (_, at) => at >= 60 && at < 63 ? null : value(at));
        Homeserver.historyLoad.succeed({ from: harnessRoot.now - 24 * 60 * harnessRoot.minute, to: harnessRoot.now, cpu: day(at => at === 36 ? 64 : 10),
            memory: day(() => 40), disk: day(at => at >= 54 ? 93 : 80), temperature: day(() => null), load: day(at => at / 100) });
    }
    function oneReading(slot) { // A new Beszel's day
        const day = Array.from({ length: 72 }, (_, at) => at === slot ? 40 : null);
        Homeserver.historyLoad.succeed({ from: harnessRoot.now - 24 * 60 * harnessRoot.minute, to: harnessRoot.now, cpu: day, memory: day, disk: day, temperature: day, load: day });
    }
    function named(name, item) {
        return harnessRoot.find(item ?? popup.contentItem, child => child.objectName === name);
    }
    function section(name) {
        const found = harnessRoot.named(name);
        return found?.visible ? harnessRoot.visibleText(found) : [];
    }
    function issue(label) {
        return harnessRoot.find(harnessRoot.named("issues"), child => child.modelData?.label === label);
    }
    function say(name, value) {
        console.log("TEST " + name + ": " + JSON.stringify(value));
    }
    function buttons(row) {
        const found = [];
        const walk = item => {
            for (const child of item.children) {
                if (child.visible && child.look !== undefined && child.label?.length > 0)
                    found.push(child.label);
                walk(child);
            }
        };
        walk(row);
        return found;
    }
    readonly property var steps: [
        () => {
            harnessRoot.read(harnessRoot.checks);
            Homeserver.machineLoad.succeed(harnessRoot.machine);
            harnessRoot.history();
        },
        () => {
            harnessRoot.say("card", { issues: harnessRoot.section("issues"), checks: harnessRoot.section("checks"), load: harnessRoot.section("load"), back: popup.canGoBack });
            harnessRoot.issue("arr").tapped();
        },
        () => {
            const row = harnessRoot.issue("arr");
            harnessRoot.say("issue open", { text: harnessRoot.visibleText(row), buttons: harnessRoot.buttons(row), back: popup.canGoBack });
            harnessRoot.issue("Jellyfin").tapped();
        },
        () => {
            harnessRoot.say("another open", [harnessRoot.visibleText(harnessRoot.issue("Jellyfin")).includes("Now"), harnessRoot.visibleText(harnessRoot.issue("arr")).includes("Now")]);
            popup.backRequested();
        },
        () => {
            harnessRoot.say("folded", [harnessRoot.visibleText(harnessRoot.issue("Jellyfin")).includes("Now"), popup.canGoBack]);
            harnessRoot.named("checksRow").tapped();
        },
        () => {
            const list = harnessRoot.named("pageList");
            const row = list.itemAtIndex(0);
            harnessRoot.say("checks page", { names: list.model.values.map(check => check.name), back: popup.canGoBack, first: harnessRoot.visibleText(row) });
            row.tapped();
        },
        () => {
            harnessRoot.say("check open", harnessRoot.visibleText(harnessRoot.named("pageList").itemAtIndex(0)));
            popup.backRequested();
        },
        () => {
            harnessRoot.say("back once", { page: harnessRoot.named("page").visible, check: harnessRoot.visibleText(harnessRoot.named("pageList").itemAtIndex(0)) });
            popup.backRequested();
        },
        () => {
            harnessRoot.say("back twice", [harnessRoot.named("page").visible, popup.canGoBack]);
            harnessRoot.named("checksRow").tapped();
        },
        () => {
            harnessRoot.named("pageList").itemAtIndex(0).tapped();
            harnessRoot.named("page").children[1].back(); // The page's own arrow
        },
        () => {
            harnessRoot.say("back from the page", popup.canGoBack);
            harnessRoot.named("checksRow").tapped();
        },
        () => {
            harnessRoot.named("pageList").itemAtIndex(0).tapped();
            harnessRoot.read(harnessRoot.checks.filter(check => check.name !== "Sonarr")); // Taken off the status page
            popup.backRequested();
        },
        () => {
            harnessRoot.say("back once its check went", harnessRoot.named("page").visible);
            harnessRoot.read(harnessRoot.checks);
            harnessRoot.issue("arr").tapped();
        },
        () => {
            const open = popup.canGoBack;
            harnessRoot.read(harnessRoot.checks.map(check => check.name === "Sonarr" ? harnessRoot.check("Sonarr", "up", {}) : check));
            harnessRoot.say("recovered", [open, popup.canGoBack]);
        },
        () => {
            harnessRoot.issue("Seerr").tapped();
        },
        () => {
            const open = popup.canGoBack;
            harnessRoot.read(harnessRoot.checks.map(check => ["Kavita", "Sonarr"].includes(check.name) ? harnessRoot.check(check.name, "down", {}) : check));
            harnessRoot.say("past the rows shown", [open, harnessRoot.issue("Seerr")?.visible ?? false, popup.canGoBack]);
            harnessRoot.read(harnessRoot.checks);
        },
        () => {
            harnessRoot.named("loadRow").tapped();
        },
        () => {
            harnessRoot.say("load page", harnessRoot.named("pageList").model.values.map(figure => [figure.label, figure.low, figure.high]));
            popup.backRequested();
            const all = ServerReport.issues.find(row => row.label === "Disk");
            harnessRoot.say("disk", all.facts);
            const changed = harnessRoot.checks.concat([harnessRoot.check("Deploy", "down", { whole: true, message: "failed" }),
                harnessRoot.check("Bazarr", "up", { lastDown: { from: harnessRoot.now - 60 * harnessRoot.minute, to: harnessRoot.now - 51 * harnessRoot.minute, whole: true } }),
                harnessRoot.check("Radarr", "up", { lastDown: { from: harnessRoot.now - 51 * harnessRoot.minute, to: harnessRoot.now - 51 * harnessRoot.minute, whole: true } }),
                harnessRoot.check("Homepage", "down", { stopped: true, checked: harnessRoot.now - 180 * harnessRoot.minute, since: harnessRoot.now - 190 * harnessRoot.minute })]);
            harnessRoot.read(changed);
            harnessRoot.say("no more than known", ["Deploy", "Bazarr", "Radarr", "Homepage"].map(name => name === "Deploy" ? ServerReport.issues.find(row => row.label === name).subtitle
                : ServerReport.stateWords(changed.find(check => check.name === name))));
            harnessRoot.read(harnessRoot.checks);
            // Uptime Kuma stops answering, and Beszel goes on
            Homeserver.statusLoad.fail("unreachable", "no answer from status.example");
        },
        () => {
            harnessRoot.say("kuma lost", harnessRoot.visibleText(popup.contentItem));
            ServerReport.now += 180 * harnessRoot.minute;
            harnessRoot.say("kuma lost for hours", ServerReport.stateWords(ServerReport.checkRows[0]));
            ServerReport.now = Date.now();
            Homeserver.statusLoad.clear();
            Homeserver.statusLoad.fail("unreachable", "no answer from status.example");
        },
        () => {
            harnessRoot.say("kuma never read", harnessRoot.visibleText(popup.contentItem));
            harnessRoot.read([harnessRoot.checks[0]]);
            for (const load of [Homeserver.machineLoad, Homeserver.historyLoad])
                load.fail("unreachable", "no answer from metrics.example");
        },
        () => {
            harnessRoot.say("beszel lost", { all: harnessRoot.visibleText(popup.contentItem), load: harnessRoot.section("load") });
            for (const load of [Homeserver.machineLoad, Homeserver.historyLoad]) {
                load.clear();
                load.fail("unreachable", "no answer from metrics.example");
            }
        },
        () => {
            harnessRoot.say("beszel never read", { all: harnessRoot.visibleText(popup.contentItem), load: harnessRoot.section("load") });
            Homeserver.machineLoad.succeed(harnessRoot.machine);
            harnessRoot.oneReading(71);
        },
        () => {
            harnessRoot.say("one reading", harnessRoot.section("load"));
            harnessRoot.oneReading(-1);
        },
        () => {
            harnessRoot.say("no reading", harnessRoot.section("load"));
            Homeserver.machineLoad.succeed(Object.assign({}, harnessRoot.machine, { diskPercent: 50 }));
            harnessRoot.read([]);
            Homeserver.backup = { plan: "appdata", at: harnessRoot.now - 2 * 60 * harnessRoot.minute, ok: true, error: "" };
            Homeserver.backupState = "unreachable";
            Homeserver.backupError = "no answer from backup.example";
        },
        () => {
            harnessRoot.say("no checks", harnessRoot.section("checks"));
            harnessRoot.say("backrest lost", ServerReport.issues.map(row => [row.label, row.subtitle, row.facts]));
            harnessRoot.read(harnessRoot.checks);
            harnessRoot.named("checksRow").tapped();
        },
        () => { // One reading, in which two checks get worse and so move up, and one gets better
            const list = harnessRoot.named("pageList");
            const said = names => names.map(name => harnessRoot.visibleText(harnessRoot.find(list, child => child.modelData?.name === name))[1]);
            const issue = name => harnessRoot.issue(name).subtitle;
            harnessRoot.say("before they moved", [said(["Vikunja", "Seerr"]), issue("Seerr")]);
            harnessRoot.read(harnessRoot.checks.map(check => ["Vikunja", "Seerr"].includes(check.name) ? harnessRoot.check(check.name, "down", { since: harnessRoot.now - 5 * harnessRoot.minute })
                : check.name === "Jellyfin" ? harnessRoot.check("Jellyfin", "pending", {}) : check));
            harnessRoot.say("moved", [said(["Vikunja", "Seerr"]), issue("Seerr")]);
            popup.backRequested();
            harnessRoot.read(["Sonarr", "Radarr"].map(name => harnessRoot.check(name, "down", { message: name + " timed out" })));
        },
        () => harnessRoot.issue("arr").tapped(),
        () => { // Uptime Kuma lists them the other way round, in the reading that changes what each says
            const failures = () => harnessRoot.visibleText(harnessRoot.issue("arr")).filter(text => / (timed out|refused)$/.test(text));
            const before = failures();
            harnessRoot.read(["Radarr", "Sonarr"].map(name => harnessRoot.check(name, "down", { message: name + " refused" })));
            harnessRoot.say("moved in an open issue", [before, failures()]);
            console.log("TEST load ok: true");
            Qt.quit();
        }
    ]
    property int at: 0
    StepTimer {
        interval: 600 // A page's change of hands, and an unfolding row's
        running: Config.ready
        onFired: harnessRoot.steps[harnessRoot.at++]()
    }
}
''' % {'helpers': HELPERS}


class HomeserverDetailsTest(ShellHarnessTest):
    """What the card answers in place: an issue and a check opened under their rows, every check's history and the machine's
    last day, and what it says while Uptime Kuma, Beszel or Backrest is out. With the sidebar's Server tab off, so all of
    it is the card's own."""
    SHELL = DETAILS_HARNESS
    KEPT_SERVICES = ShellHarnessTest.KEPT_SERVICES + ('Homeserver.qml', 'LeftSidebar.qml', 'Vikunja.qml', 'HomeAssistant.qml')
    CONFIG = {'bar': {'homeserver': {'statusUrl': 'https://status.example', 'beszelUrl': 'https://metrics.example', 'areas': AREAS,
                                      'sidebarTab': False}}}

    def run_once(self):
        self.stub_bar_popups()
        self.values = {name: json.loads(value) for name, value in self.run_harness().items()}

    def test_an_issue_says_since_when_and_opens_its_detail_in_place(self):
        card = self.values['card']
        self.assertFalse(card['back'])
        self.assertIn('Down for 12 min · Sonarr · Request failed with status code 502', card['issues'])
        self.assertIn('Down for over 1 h 39 min · timeout', card['issues'], 'as far as the history goes, and said so')
        self.assertNotIn('98.10% up in the last day', card['issues'])
        opened = self.values['issue open']
        for text in ('Sonarr', 'Request failed with status code 502', 'Now', '98.10% up in the last day'):
            self.assertIn(text, opened['text'])
        self.assertEqual(opened['text'].count('Down for 12 min'), 1, 'the row leaves the rest to what is under it')
        self.assertEqual(opened['buttons'], ['Open Uptime Kuma'], 'its web page is a click away')
        self.assertTrue(opened['back'])

    def test_one_issue_is_open_at_a_time_and_the_way_back_folds_it(self):
        self.assertEqual(self.values['another open'], [True, False])
        self.assertEqual(self.values['folded'], [False, False])

    def test_the_checks_say_how_long_their_history_is_and_what_failed_in_it(self):
        checks = self.values['card']['checks']
        for text in ('Last 1 h 39 min', '3 checks failed'):
            self.assertIn(text, checks)

    def test_the_page_of_checks_has_what_is_wrong_first_and_opens_one_in_place(self):
        page = self.values['checks page']
        self.assertEqual(page['names'], ['Sonarr', 'Jellyfin', 'Seerr', 'Syncthing', 'Vikunja', 'Kavita'])
        self.assertTrue(page['back'])
        self.assertEqual(page['first'][0], 'Sonarr')
        self.assertIn(page['first'][1], ('Down for 12 min', 'Down 12 min'), 'the short one where the whole one has no room')
        self.assertIn('Request failed with status code 502', self.values['check open'])
        self.assertIs(self.values['back from the page'], False)

    def test_back_folds_the_open_check_first_and_leaves_the_page_next(self):
        once = self.values['back once']
        self.assertTrue(once['page'])
        self.assertNotIn('Request failed with status code 502', once['check'])
        self.assertEqual(self.values['back twice'], [False, False])

    def test_a_row_that_goes_leaves_nothing_to_go_back_from(self):
        self.assertIs(self.values['back once its check went'], False)
        self.assertEqual(self.values['recovered'], [True, False])
        self.assertEqual(self.values['past the rows shown'], [True, False, False])

    def test_no_time_is_said_that_the_beats_dont_establish(self):
        self.assertEqual(self.values['no more than known'], [
            'Failed over 1 h 39 min ago · failed', 'Was down over 9 min, 51 min ago', 'Was down 51 min ago', 'Down when last checked, 3 h ago'])
        self.assertEqual(self.values['kuma lost for hours'], 'Down for 12 min', 'nothing is known since the last answer')

    def test_the_load_over_time_says_its_day_and_its_highest(self):
        load = self.values['card']['load']
        for text in ('Load over time', 'Last 24 h', 'CPU', 'up to 64%', 'Memory', 'up to 40%'):
            self.assertIn(text, load)
        self.assertEqual(self.values['load page'], [['CPU', '10%', '64%'], ['Memory', '40%', '40%'], ['Load', '0.00', '0.71'], ['Disk', '80%', '93%']],
                         'a figure with no reading is left out')
        self.assertEqual(self.values['disk'], ['930 of 1000 GB used', 'Disk past 90% for over 3 h'])

    def test_a_new_beszel_says_there_isnt_enough_for_a_line(self):
        self.assertEqual(self.values['one reading'], ['Load over time', 'Not enough readings for a line yet'])
        self.assertEqual(self.values['no reading'], ['Load over time', 'No history from Beszel yet'])

    def test_uptime_kuma_out_is_said_and_its_last_checks_are_dated(self):
        lost = self.values['kuma lost']
        for text in ('Kuma offline', "Couldn't read the status page.", 'Load over time', '12%'):
            self.assertIn(text, lost)
        self.assertTrue([text for text in lost if text.startswith("Couldn't refresh · from ")], lost)
        self.assertNotIn('Now', lost[lost.index('3 checks failed'):])
        self.assertFalse([text for text in lost if 'checks up' in text], lost)
        never = self.values['kuma never read']
        self.assertIn("Couldn't read the status page.", never)
        self.assertNotIn('Nothing failed', never)

    def test_beszel_out_is_said_and_its_last_day_is_dated(self):
        lost = self.values['beszel lost']
        for text in ('1 of 1 checks up', 'no answer from metrics.example', 'Nothing failed'):
            self.assertTrue([shown for shown in lost['all'] if text in shown], (text, lost))
        self.assertTrue([text for text in lost['load'] if text.startswith("Couldn't refresh · from ")], lost)
        never = self.values['beszel never read']
        self.assertIn('no answer from metrics.example', never['all'])
        self.assertEqual(never['load'], [], 'said once, where the figures were')

    def test_a_page_with_no_checks_and_backrest_out_say_so(self):
        self.assertEqual(self.values['no checks'], ['The status page lists no checks'])
        self.assertEqual(self.values['backrest lost'], [['Backup', 'no answer from backup.example', ['no answer from backup.example', 'Last backup: appdata · 2 h']]])

    def test_a_check_that_gets_worse_moves_up_saying_so(self):
        """On the page of checks and on the card, in the reading that moves it."""
        self.assertEqual(self.values['before they moved'], [['Was down 9 min', 'Not answering'], 'Not answering for 2 min'])
        page, card = self.values['moved']
        self.assertEqual({text.replace(' for', '') for text in page}, {'Down 5 min'}, 'the short one where the whole one has no room')
        self.assertEqual(card, 'Down for 5 min')

    def test_a_check_that_moves_in_an_open_issue_says_its_new_failure(self):
        before, after = ([text.split(' · ')[-1] for text in texts] for texts in self.values['moved in an open issue'])
        self.assertEqual(before, ['Sonarr timed out', 'Radarr timed out'])
        self.assertEqual(after, ['Radarr refused', 'Sonarr refused'])


NEEDS_YOU_POPUP_HARNESS = '''//@ pragma UseQApplication
//@ pragma Env QT_QUICK_CONTROLS_STYLE=Basic
import qs.modules.common
import qs.modules.ii.bar.homeserver
import qs.services
import QtQuick
import Quickshell

ShellRoot {
    id: harnessRoot
    HomeserverPopup {
        id: popup
        hoverTarget: Item {}
    }
    readonly property bool started: Homeserver.enabled || true
    property int waited: 0
    property int step: 0
    property string good: ""
%(helpers)s
    function section(name) {
        const found = harnessRoot.find(popup.contentItem, item => item.objectName === name);
        return found?.visible ? harnessRoot.visibleText(found) : [];
    }
    StepTimer {
        interval: 100
        running: Config.ready && ForkConfig.ready
        onFired: {
            harnessRoot.waited += interval;
            const settings = ForkConfig.options.bar.homeserver;
            if (harnessRoot.step === 0) {
                if (Homeserver.site === null && harnessRoot.waited < 10000)
                    return;
                console.log("TEST site: " + JSON.stringify(harnessRoot.section("site")));
                const now = Date.now() / 1000;
                Homeserver.needsYouItems = [1, 2, 3, 4, 5].map(n => ({ id: "n" + n, sequence: "n" + n, topic: "todo",
                    title: n === 2 ? "" : "Task " + n, message: "about " + n, time: now - n * 3600, priority: 3, click: "" }));
                Homeserver.statusLoad.succeed({ monitors: [{ id: 1, name: "Jellyfin", state: "down", since: Date.now(), message: "timeout" },
                    { id: 2, name: "Deploy", state: "up", since: Date.now(), message: "deployed" }] });
                harnessRoot.good = settings.siteStatusUrl;
                settings.siteStatusUrl = harnessRoot.good.replace("status.json", "missing.json");
                Homeserver.refreshSite();
                harnessRoot.step = 1;
                return;
            }
            if (harnessRoot.step === 1) {
                if (Homeserver.site !== null && harnessRoot.waited < 20000)
                    return;
                console.log("TEST needs you: " + JSON.stringify(harnessRoot.section("needsYou")));
                const needsYou = harnessRoot.find(popup.contentItem, item => item.objectName === "needsYou");
                harnessRoot.find(needsYou, item => item.objectName === "seeAll").tapped();
                const pageList = harnessRoot.find(popup.contentItem, item => item.objectName === "pageList");
                console.log("TEST needs you page: " + JSON.stringify({ open: popup.canGoBack, rows: pageList.model.values.map(item => item.message) }));
                popup.backRequested();
                console.log("TEST areas: " + JSON.stringify(ServerReport.areas.map(area => [area.label, area.rows.map(row => [row.label, row.level])])));
                console.log("TEST failed site: " + JSON.stringify(harnessRoot.section("site")));
                settings.siteStatusUrl = harnessRoot.good;
                Homeserver.refreshSite();
                harnessRoot.step = 2;
                return;
            }
            if (harnessRoot.step === 2) {
                if (Homeserver.site === null && harnessRoot.waited < 30000)
                    return;
                settings.siteStatusUrl = "";
                console.log("TEST unset site: " + JSON.stringify(harnessRoot.section("site")));
                console.log("TEST load ok: true");
                Qt.quit();
            }
        }
    }
}
''' % {'helpers': HELPERS}


class HomeserverNeedsYouPopupTest(ShellHarnessTest):
    """The popup's Needs you list and status.json's line (from a fixture), on the default areas."""
    SHELL = NEEDS_YOU_POPUP_HARNESS
    KEPT_SERVICES = ShellHarnessTest.KEPT_SERVICES + ('Homeserver.qml', 'LeftSidebar.qml', 'Vikunja.qml', 'HomeAssistant.qml')

    def run_once(self):
        fake = FakeServer()
        self.addCleanup(fake.close)
        config = merged(OFFLINE_CONFIG, {'bar': {'homeserver': {'enable': True, 'siteStatusUrl': fake.url + '/status.json',
                                                                 'needsYouTopics': ['todo']}}})
        for name in ('config.json', 'fork.json'):
            (self.home / 'config/illogical-impulse' / name).write_text(json.dumps(config))
        self.stub_bar_popups()
        self.values = self.run_harness()

    def test_the_line_says_the_newest_deploy_ci_and_the_agents(self):
        self.assertEqual(json.loads(self.values['site']), ['Deploy failed 2 h ago', 'CI busy · 3 agents at work'])

    def test_the_line_hides_when_the_fetch_fails_or_the_url_is_unset(self):
        self.assertEqual(json.loads(self.values['failed site']), [])
        self.assertEqual(json.loads(self.values['unset site']), [])

    def test_needs_you_shows_the_newest_three_then_see_all(self):
        self.assertEqual(json.loads(self.values['needs you']),
                         ['Needs you', 'Task 1', 'about 1', '1 h', 'about 2', '2 h', 'Task 3', 'about 3', '3 h', 'See all 5'])
        # See all opens a page of all five in the card
        self.assertEqual(json.loads(self.values['needs you page']),
                         {'open': True, 'rows': ['about 1', 'about 2', 'about 3', 'about 4', 'about 5']})

    def test_the_default_areas_name_no_service_and_put_every_check_in_apps(self):
        self.assertEqual(json.loads(self.values['areas']), [['Server', [['Apps', 2], ['Deploy', 0]]]])



ACTIONS_HARNESS = '''//@ pragma UseQApplication
//@ pragma Env QT_QUICK_CONTROLS_STYLE=Basic
import qs.modules.common
import qs.modules.ii.bar.homeserver
import qs.services
import QtQuick
import Quickshell

ShellRoot {
    id: harnessRoot
    HomeserverPopup {
        id: popup
        hoverTarget: Item {}
    }
    readonly property bool started: Homeserver.enabled || true
    property int waited: 0
    property int step: 0
%(helpers)s
    function section(name) {
        return harnessRoot.find(popup.contentItem, item => item.objectName === name);
    }
    function button(item, predicate) {
        return harnessRoot.find(item, child => child.visible && child.look !== undefined && child.label !== undefined && predicate(child));
    }
    function rows(item) {
        const found = [];
        for (const child of item.children) {
            if (child.visible && child.subtitleLines !== undefined)
                found.push(child);
            else
                found.push(...harnessRoot.rows(child));
        }
        return found;
    }
    // The furthest right any visible part of a row reaches, in the row. A button counts by its own box: the label inside
    // it is cut short by its layout's polish, which offscreen Quickshell doesn't run (CLAUDE.md, what not to test), and
    // a message's whole text, under its row, is given its width by the same.
    function rightmost(row, item) {
        let right = 0;
        for (const child of item.children) {
            if (!child.visible || child.width === 0 || child.objectName === "noticeBody")
                continue;
            right = Math.max(right, child.mapToItem(row, child.width, 0).x, child.look !== undefined ? 0 : harnessRoot.rightmost(row, child));
        }
        return right;
    }
    readonly property string long: "The weekly offsite copy of the photo library could not reach the storage box after three attempts"
    StepTimer {
        interval: 100
        running: Config.ready && ForkConfig.ready
        onFired: {
            harnessRoot.waited += interval;
            const url = ForkConfig.options.bar.homeserver.ntfyUrl;
            if (harnessRoot.step === 0) {
                if (Homeserver.backupState === "" && harnessRoot.waited < 10000)
                    return;
                const now = Date.now() / 1000;
                const http = (label, target, clear) => ({ action: "http", label, url: target, method: "POST", body: "paid", clear });
                Homeserver.needsYouItems = [
                    { id: "w", sequence: "w", topic: "todo", title: harnessRoot.long, message: harnessRoot.long + " " + harnessRoot.long,
                      time: now - 60, priority: 4, click: "", actions: [
                        http("Mark the offsite copy as handled for this week", url + "/todo", true),
                        http("Retry the offsite copy on the other storage box", "https://elsewhere.example/retry", false),
                        { action: "view", label: "Open the storage box's own status page", url: "https://storage.invalid" }] },
                    { id: "d", sequence: "d", topic: "todo", title: "Water the plants", message: "", time: now - 120, priority: 4, click: "" },
                    { id: "l", sequence: "l", topic: "locked", title: "Renew the domain", message: "", time: now - 180, priority: 4, click: "" }];
                harnessRoot.step = 1;
                return;
            }
            if (harnessRoot.step === 1) {
                harnessRoot.rows(harnessRoot.section("needsYou"))[0].tapped(); // Its buttons are under it
                harnessRoot.step = 3;
                return;
            }
            if (harnessRoot.step === 3) {
                const needsYou = harnessRoot.section("needsYou");
                console.log("TEST widths: " + JSON.stringify(harnessRoot.rows(needsYou).map(row =>
                    [row.label.slice(0, 12), row.width, harnessRoot.rightmost(row, row)])));
                const worst = harnessRoot.rows(needsYou)[0];
                harnessRoot.button(worst, b => b.label.startsWith("Mark")).clicked();
                harnessRoot.button(worst, b => b.label.startsWith("Retry")).clicked();
                for (const label of ["Water the plants", "Renew the domain"]) // Found again each time: a change rebuilds the rows
                    harnessRoot.button(harnessRoot.rows(needsYou).find(row => row.label === label), b => b.tip === "Done").clicked();
                console.log("TEST at once: " + JSON.stringify(Homeserver.needsYou.map(item => item.id)));
                const issues = harnessRoot.section("issues");
                harnessRoot.button(issues, b => b.label === "Back up now").clicked();
                const backingUp = harnessRoot.button(issues, b => b.label.startsWith("Backing up"));
                console.log("TEST backing up: " + JSON.stringify([backingUp?.label, backingUp?.enabled, Homeserver.backingUp]));
                // One that ends without an answer (homeserver.py prints its usage on stderr) says so, and the next still runs
                Homeserver.write(["no-such-command"], "Test write", answer => console.log("TEST silent: " + JSON.stringify(answer)));
                harnessRoot.step = 2;
                return;
            }
            if (Homeserver.writing && harnessRoot.waited < 20000)
                return;
            console.log("TEST after: " + JSON.stringify(Homeserver.needsYou.map(item => item.id)));
            console.log("TEST still backing up: " + Homeserver.backingUp);
            // Backrest reports the plan again, failed as before but newer: whatever it says, the backup has ended
            Homeserver.backup = Object.assign({}, Homeserver.backup, { at: Homeserver.backup.at + 1 });
            console.log("TEST reported: " + JSON.stringify(Homeserver.backingUp));
            console.log("TEST load ok: true");
            Qt.quit();
        }
    }
}
''' % {'helpers': HELPERS}


class HomeserverActionsTest(ShellHarnessTest):
    """The card's writes: a message's http buttons, Done and Back up now, through the script to the fake ntfy and
    Backrest of test_homeserver_bar.py; a long message with three long buttons stays inside its row."""
    SHELL = ACTIONS_HARNESS
    KEPT_SERVICES = ShellHarnessTest.KEPT_SERVICES + ('Homeserver.qml', 'LeftSidebar.qml', 'Vikunja.qml', 'HomeAssistant.qml')

    def run_once(self):
        self.fake = FakeServer()
        self.addCleanup(self.fake.close)
        self.tools = Path(tempfile.mkdtemp(prefix='homeserver-acts-bin-'))
        fake_tools(self.tools)
        config = merged(OFFLINE_CONFIG, {'bar': {'homeserver': {
            'enable': True, 'ntfyUrl': self.fake.url, 'needsYouTopics': ['todo', 'locked'], 'needsYouPriority': 4,
            'backrestUrl': self.fake.url, 'areas': AREAS}}})
        for name in ('config.json', 'fork.json'):
            (self.home / 'config/illogical-impulse' / name).write_text(json.dumps(config))
        self.stub_bar_popups()
        with mock.patch.dict(os.environ, {'PATH': f'{self.tools}:{os.environ["PATH"]}'}):
            self.values = self.run_harness()
        notified = self.tools / 'notified'
        self.notified = notified.read_text().splitlines() if notified.exists() else []

    def test_a_long_message_and_its_buttons_stay_inside_the_row(self):
        widths = json.loads(self.values['widths'])
        self.assertEqual(len(widths), 3, widths)
        for label, width, right in widths:
            self.assertGreater(width, 0, label)
            self.assertLessEqual(right, width, label)

    def test_a_button_sent_to_ntfy_with_clear_takes_its_message_off_and_clears_it(self):
        self.assertIn(('POST', '/todo', {}, 'paid'), self.fake.writes)
        self.assertIn(('PUT', '/todo/w/clear', {}, ''), self.fake.writes)
        self.assertNotIn('w', json.loads(self.values['after']))

    def test_a_button_for_another_server_is_refused_and_says_so(self):
        self.assertFalse(any('retry' in path for _, path, _, _ in self.fake.writes), self.fake.writes)
        self.assertIn("-a|Homeserver|--|That didn't go through|elsewhere.example isn't the ntfy server|", self.notified)

    def test_done_takes_the_message_off_at_once_and_back_if_ntfy_refuses(self):
        self.assertEqual(json.loads(self.values['at once']), ['w'])
        self.assertIn(('PUT', '/todo/d/clear', {}, ''), self.fake.writes)
        self.assertEqual(json.loads(self.values['after']), ['l'])
        self.assertTrue(any(line.startswith("-a|Homeserver|--|Couldn't clear it|the server refused it (403): ntfy wants an access token")
                            for line in self.notified), self.notified)

    def test_a_write_that_ends_without_an_answer_fails_and_the_next_still_runs(self):
        self.assertEqual(json.loads(self.values['silent']), {'state': 'unreachable', 'error': 'homeserver.py gave no answer'})
        self.assertIn('-a|Homeserver|--|Test write|homeserver.py gave no answer|', self.notified)

    def test_back_up_now_starts_the_failed_plan_and_says_it_started(self):
        login = 'Basic ' + base64.b64encode(BACKREST_LOGIN.encode()).decode()
        self.assertIn(('POST', '/v1.Backrest/Backup', {'Authorization': login}, '{"value": "pictures"}'), self.fake.writes)
        self.assertEqual(json.loads(self.values['backing up']), ['Backing up…', False, 'pictures'])
        self.assertEqual(self.values['still backing up'], 'pictures', 'until Backrest reports a newer backup of the plan')
        self.assertEqual(json.loads(self.values['reported']), '', 'a newer backup of the plan, of any outcome, ends it')

if __name__ == '__main__':
    unittest.main()
