#!/usr/bin/env python3
"""A view with nothing to show because its source failed or isn't set up (docs/design/data-states.md), in isolated,
offscreen Quickshell (tests/shell_harness.py): the left sidebar's tabs and the right sidebar's calendar and tasks on the
shell's real services and scripts, against a server that fails every request and counts them. Each one that failed whole
offers Try again, which asks its server again; one not set up offers none and says the command to run, whose name the
modules (modules/*.toml) have.
Run with: python3 tests/run.py try_again
"""
import json
import os
import shutil
import tomllib
import unittest
from pathlib import Path
from unittest import mock

from bar_fakes import JsonServer, install_secret_tool
from shell_harness import SOURCE, ShellHarnessTest

HARNESS = '''//@ pragma UseQApplication
//@ pragma Env QT_QUICK_CONTROLS_STYLE=Basic
import qs
import qs.services
import qs.modules.common
import qs.modules.ii.sidebarLeft
import qs.modules.ii.sidebarRight
import QtQuick
import QtTest
import Quickshell

ShellRoot {
    id: harness
    property var seen: ({})
    function all(item, test, out) {
        out = out ?? [];
        for (const child of item.children) {
            if (!child.visible)
                continue;
            if (test(child))
                out.push(child);
            harness.all(child, test, out);
        }
        return out;
    }
    function texts(view) {
        return harness.all(view, c => typeof c.text === "string" && c.text.length > 0 && c.font !== undefined && c.iconSize === undefined).map(c => c.text);
    }
    function button(view) {
        return harness.all(view, c => c.objectName === "tryAgain" && c.clicked !== undefined)[0] ?? null;
    }
    function asked(name) { // How many requests the server has had for it
        const ask = new XMLHttpRequest();
        ask.open("GET", Quickshell.env("COUNTS") + name, false);
        ask.send();
        return Number(ask.responseText);
    }
    TestCase { id: pointer; when: false }
    FloatingWindow {
        implicitWidth: 1500
        implicitHeight: 1000
        HomeSidebarContent {
            id: left
            width: 700
            height: 1000
            scopeRoot: harness
        }
        BottomWidgetGroup {
            id: right
            x: 750
            width: 600
        }
    }
    readonly property var views: [
        ...["read", "watch", "photos", "documents", "music", "home"].map(tab => ({ name: tab, open: () => LeftSidebar.open(tab),
            view: () => harness.all(left, c => c.objectName === "page-" + tab)[0] ?? null })),
        ...["calendar", "tasks"].map((name, tab) => ({ name, open: () => Persistent.states.sidebar.bottomGroup.tab = tab, view: () => right }))
    ]
    property int at: 0
    property string phase: "open"
    property int before: -1
    property int ticks: 0
    function next(found) {
        harness.seen[harness.views[harness.at].name] = found;
        harness.at++;
        harness.phase = "open";
    }
    function step() {
        if (harness.at === harness.views.length) {
            harness.seen.setUp = ["Kavita", "Jellyfin", "Seerr", "Immich", "Paperless", "Vikunja", "Sonarr", "Radarr", "Decypharr"].map(app => ForkConfig.setUp(app));
            console.log("TEST seen: " + JSON.stringify(harness.seen));
            console.log("TEST load ok: true");
            return Qt.quit();
        }
        const {name, open, view} = harness.views[harness.at];
        const late = ++harness.ticks > 40;
        if (harness.phase === "open") {
            open();
            [harness.phase, harness.before, harness.ticks] = ["failed", -1, 0];
        } else if (harness.phase === "failed") {
            const retry = view() ? harness.button(view()) : null;
            const count = harness.asked(name);
            if (late || retry && !retry.busy && count > 0 && count === harness.before) { // It failed, and asks for nothing by itself
                if (!retry)
                    return harness.next({ texts: view() ? harness.texts(view()) : null, retry: false });
                pointer.mouseClick(retry);
                [harness.phase, harness.ticks] = ["asked", 0];
            } else if (!retry && Quickshell.env("UNSET") === "1" && view() && harness.texts(view()).some(text => text.includes("config set") || text.includes("secret-tool"))) {
                harness.next({ texts: harness.texts(view()), retry: false });
            } else {
                harness.before = count;
            }
        } else if (harness.asked(name) > harness.before || late) {
            harness.next({ texts: harness.texts(view()), retry: true, askedAgain: harness.asked(name) > harness.before });
        }
    }
    StepTimer {
        interval: 200
        running: Config.ready && ForkConfig.ready
        onFired: harness.step()
    }
}
'''
NAMES = ('read', 'watch', 'photos', 'documents', 'music', 'home', 'calendar', 'tasks')


class TryAgainTest(ShellHarnessTest):
    SHELL = HARNESS
    TIMEOUT = 90
    KEYS = {'kavita': 'key', 'jellyfin': 'key', 'immich': 'key', 'paperless': 'key', 'navidrome': 'user:password', 'home-assistant': 'key',
            'caldav': 'user:password'}

    def install_services(self):
        super().install_services()
        shutil.copytree(SOURCE / 'services', self.config / 'services', dirs_exist_ok=True,
                        ignore=shutil.ignore_patterns('IdleInhibit.qml', 'KeyringStorage.qml', 'Translation.qml'))

    def settings(self, url):
        return {
            'bar': {'agents': {'enable': False}, 'downloads': {'enable': False}, 'jellyfin': {'enable': True, 'url': url + '/watch', 'fetchInterval': 600},
                    'homeAssistant': {'enable': True, 'url': url + '/home', 'fetchInterval': 600}, 'googleCalendar': {'enable': True, 'caldavUrl': url + '/calendar/'}},
            'homeAssistant': {'sections': [{'title': 'Readings', 'entities': ['sensor.visits']}]},
            'library': {'read': True, 'music': True, 'photos': True, 'documents': True, 'kavitaUrl': url + '/read', 'immichUrl': url + '/photos',
                        'paperlessUrl': url + '/documents', 'navidromeUrl': url + '/music'},
            'todo': {'vikunja': {'enable': True, 'baseUrl': url + '/tasks', 'tokenPath': str(self.home / 'token'), 'pollInterval': 600}},
        }

    def run_once(self):
        def answer(method, path, headers, body):
            if path.startswith('/counts/'):
                return 200, sum(asked.startswith(f'/{path[8:]}/') for _, asked, _, _ in server.requests)
            return 500, {}
        server = JsonServer(answer)
        self.addCleanup(server.close)
        install_secret_tool(self.home / 'bin', self.home / 'secrets')
        for account, value in self.KEYS.items():
            (self.home / 'secrets' / account).write_text(value)
        if self.KEYS:
            (self.home / 'token').write_text('token')
        (self.home / 'config/illogical-impulse/fork.json').write_text(json.dumps(self.settings(server.url)))
        with mock.patch.dict(os.environ, {'PATH': f'{self.home / "bin"}:{os.environ["PATH"]}', 'COUNTS': server.url + '/counts/',
                                          'UNSET': '0' if self.KEYS else '1'}):
            self.seen = json.loads(self.run_harness()['seen'])

    def test_try_again_asks_again_wherever_a_whole_view_failed(self):
        for name in NAMES:
            with self.subTest(name):
                self.assertTrue(self.seen[name].get('askedAgain'), self.seen[name])


class NotSetUpTest(TryAgainTest):
    KEYS = {}
    COMMANDS = {'read': 'read.token', 'watch': 'watch.token', 'photos': 'photos.token', 'documents': 'documents.token', 'tasks': 'tasks.token'}

    def test_try_again_asks_again_wherever_a_whole_view_failed(self):
        self.assertEqual({name: self.seen[name]['retry'] for name in NAMES}, dict.fromkeys(NAMES, False), 'trying again sets nothing up')

    def test_each_view_says_the_command_to_run(self):
        for name, command in self.COMMANDS.items():
            with self.subTest(name):
                self.assertTrue([text for text in self.seen[name]['texts'] if f'bin/dots config set {command} -' in text], self.seen[name])

    def test_each_command_is_a_setting_the_modules_have(self):
        asks = {f'{path.stem}.{ask["name"]}' for path in (Path(__file__).resolve().parents[1] / 'modules').glob('*.toml')
                for ask in tomllib.loads(path.read_text()).get('ask', [])}
        self.assertEqual([command for command in self.seen['setUp'] if command.removeprefix('bin/dots config set ').split()[0] not in asks], [])


class NoAddressTest(NotSetUpTest):
    """Kavita, Jellyfin and Vikunja with no address yet, which comes before their key."""
    COMMANDS = {'read': 'read.url', 'watch': 'watch.url', 'tasks': 'tasks.url'}

    def settings(self, url):
        settings = super().settings(url)
        settings['library']['kavitaUrl'] = settings['bar']['jellyfin']['url'] = settings['todo']['vikunja']['baseUrl'] = ''
        return settings

    def test_each_view_says_the_command_to_run(self):
        for name, command in self.COMMANDS.items():
            with self.subTest(name):
                self.assertTrue([text for text in self.seen[name]['texts'] if f'bin/dots config set {command} <address>' in text], self.seen[name])


if __name__ == '__main__':
    unittest.main()
