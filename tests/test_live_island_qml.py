#!/usr/bin/env python3
"""The bar's island in isolated, offscreen Quickshell (tests/shell_harness.py): one live thing at a time, as pages, the
song playing first, then Home Assistant's attention items (the card's, in amber), then the day's next item; a click
steps to the next page, kept by what it shows when the list changes; hovering opens the page's own card and a right
click pins it; the memory and CPU in use are always the last page, their figures changing in place, in amber past a
warning (the swap's too, and then even when turned off), which their card's row is marked in as well; a page that warns has an amber dot, also behind another page;
with nothing live there are no other pages.
Run with: python3 tests/run.py live_island
"""
import json
import os
import shutil
import subprocess
import sys
import time
import unittest
from pathlib import Path
from unittest import mock

from bar_fakes import RESOURCE_USAGE, private_bus
from shell_harness import ShellHarnessTest, SOURCE
from test_music_player_qml import cover

HARNESS = '''//@ pragma UseQApplication
//@ pragma Env QT_QUICK_CONTROLS_STYLE=Basic
import qs
import qs.services
import qs.modules.common
import qs.modules.ii.bar
import qs.modules.ii.bar.island
import QtQuick
import QtTest
import Quickshell

ShellRoot {
    id: harness
    FloatingWindow {
        implicitWidth: 900
        implicitHeight: 40
        BarKeys { id: keys }
        LiveIsland { id: island }
        Resources { id: pill; alwaysShowAllResources: true }
    }
    function find(item, name) {
        for (const child of item.children) {
            const found = child.objectName === name ? child : harness.find(child, name);
            if (found)
                return found;
        }
        return null;
    }
    TestCase { id: input; when: false }
    function press(key) {
        input.keyClick(key);
        return keys.stop === island ? island.shownKey : "past it";
    }
    function popup(name) {
        return island.children.find(child => child.hoverTarget !== undefined && child.name === name);
    }
    // What the island shows: every page's key, the page shown, its words and their colour, and the card a hover opens
    function state() {
        const shown = name => { const item = harness.find(island, name); return item?.visible ? item.text ?? true : null; };
        return { pages: island.pages.map(page => page.key), shown: island.shownKey, title: shown("island:title"),
            detail: shown("island:detail"), amber: String(harness.find(island, "island:detail").color) === String(Tokens.color.warning), // A text's colour is stored to 8 bits
            progress: harness.find(island, "island:progress").visible ? harness.find(island, "island:progress").value : null,
            dots: harness.find(island, "island:pager").visible ? harness.find(island, "island:pager").children.length - 1 : 0,
            amberDots: island.pages.map(page => page.key).filter((key, at) =>
                Qt.colorEqual(harness.find(island, "island:pager").children[at].color, Tokens.color.warning)),
            hoverOpens: ["music", "home", "clock", "resources"].filter(name => harness.popup(name).hoverOpens),
            rings: harness.rings(), cover: harness.find(island, "island:cover")?.status === Image.Ready, card: harness.marked() };
    }
    // Whether each ring of the bar's own pill (memory, swap, CPU) is amber
    function rings() {
        const found = [];
        const walk = item => {
            if (item.colPrimary !== undefined && item.accountForLightBleeding !== undefined)
                found.push(Qt.colorEqual(item.colPrimary, Tokens.color.warning));
            Array.from(item.children).forEach(walk);
        };
        walk(pill);
        return found;
    }
    // The rows of the memory and CPU's card that have a mark, and whether it's amber
    function marked() {
        const rows = [];
        const walk = item => {
            if (item.dotColor !== undefined && item.dotColor.a > 0)
                rows.push([item.label, Qt.colorEqual(item.dotColor, Tokens.color.warning)]);
            Array.from(item.children).forEach(walk);
        };
        walk(harness.popup("resources").contentItem);
        return rows;
    }
    function home(window) {
        HomeAssistant.load.succeed({
            "binary_sensor.window": { state: window, unit: "", name: "Window", deviceClass: "door" },
            "sensor.office_co2": { state: "1777", unit: "ppm", name: "" },
            "binary_sensor.office_co2_high": { state: "on", unit: "", name: "Office CO2 high" } });
    }
    readonly property bool withPlayer: %(player)s
    readonly property bool withArt: %(art)s
    property int step: 0
    StepTimer {
        interval: 300
        running: Config.ready
        onFired: {
            const step = harness.step++;
            if (step === 0) {
                console.log("TEST calm: " + JSON.stringify(island.pages));
                harness.home("on");
            } else if (harness.withPlayer) {
                if (step === 1)
                    console.log("TEST playing: " + JSON.stringify(harness.state()));
                if (step < 40 && !(harness.withArt ? harness.state().cover : step >= 6)) // Fetched and decoded in the background
                    return;
                console.log("TEST covered: " + JSON.stringify(harness.state()));
                console.log("TEST load ok: true");
                Qt.quit();
            } else if (step === 1) {
                console.log("TEST first: " + JSON.stringify(harness.state()));
                island.clicked();
            } else if (step === 2) {
                console.log("TEST second: " + JSON.stringify(harness.state()));
                island.clicked();
            } else if (step === 3) {
                console.log("TEST third: " + JSON.stringify(harness.state()));
                island.altAction();
                console.log("TEST pinned: " + JSON.stringify(["music", "home", "clock"].filter(name => harness.popup(name).pinned)));
                harness.home("off");
            } else if (step === 4) {
                console.log("TEST window shut: " + JSON.stringify(harness.state()));
                island.clicked();
            } else if (step === 5) {
                console.log("TEST round: " + JSON.stringify(harness.state()));
                island.clicked();
            } else if (step === 6) {
                console.log("TEST stepped: " + JSON.stringify(harness.state()));
                harness.home("on");
            } else if (step === 7) {
                console.log("TEST arrived: " + JSON.stringify(harness.state()));
                for (let click = 0; click < 3; click++)
                    island.clicked();
            } else if (step === 8) {
                console.log("TEST resources: " + JSON.stringify(harness.state()));
                ResourceUsage.cpuUsage = 0.11; // A new reading: the same page, its words changed (in place, not faded in again: by eye)
            } else if (step === 9) {
                console.log("TEST ticked: " + JSON.stringify([harness.find(island, "island:title").text, harness.find(island, "island:detail").text, island.shownKey]));
                ResourceUsage.cpuUsage = 0.88;
                ResourceUsage.memoryUsedPercentage = 0.97; // Past the memory's warning (95), not the CPU's (90)
            } else if (step === 10) {
                console.log("TEST hot: " + JSON.stringify(harness.state()));
                ForkConfig.options.bar.island.resources = false; // Settings → Bar → Island
                harness.home("off");
            } else if (step === 11) {
                console.log("TEST off and hot: " + JSON.stringify(harness.state()));
                ResourceUsage.memoryUsedPercentage = 0.54;
            } else if (step === 12) {
                console.log("TEST resources off: " + JSON.stringify(harness.state()));
                ForkConfig.options.bar.island.resources = true;
                ResourceUsage.swapUsedPercentage = 0.92; // Past the swap's warning (85) alone, its page behind the first
            } else if (step === 13) {
                console.log("TEST swap behind: " + JSON.stringify(harness.state()));
                island.clicked();
                island.clicked();
            } else if (step === 14) {
                console.log("TEST swap: " + JSON.stringify(harness.state()));
                ResourceUsage.swapUsedPercentage = 0.3;
                ResourceUsage.cpuUsage = 0.92; // Past the CPU's (90) alone
            } else if (step === 15) {
                console.log("TEST cpu: " + JSON.stringify(harness.state()));
                GlobalStates.toggleBarKeys();
                const turns = [Qt.Key_Left, Qt.Key_Left, Qt.Key_Left, Qt.Key_Right, Qt.Key_Right, Qt.Key_Right, Qt.Key_Left].map(harness.press);
                console.log("TEST turned: " + JSON.stringify([turns, harness.find(island, "island:title").opacity]));
                console.log("TEST load ok: true");
                Qt.quit();
            }
        }
    }
}
'''

AGENDA = ('pragma Singleton\nimport QtQuick\nimport Quickshell\nimport qs.modules.common\nSingleton {\n'
          '    readonly property var entries: [next]\n'
          '    readonly property LoadState load: LoadState { Component.onCompleted: succeed([], Date.now()) }\n'  # The day, answered
          '    readonly property bool retrying: false\n'
          '    readonly property var overdue: []\n    readonly property var asked: [{}]\n    readonly property LoadState otherLoad: load\n'
          '    function entriesOn(day) { return []; }\n    function retry() {}\n    function refresh() {}\n'
          '    readonly property var next: ({ kind: "meal", at: Date.now() + 1200000, timed: true, title: "Cats\' meal · 20 g",'
          ' icon: "restaurant", overdue: false, status: "pending", label: "18:00" })\n}\n')


class LiveIslandHarness(ShellHarnessTest):
    PLAYER = False
    ART = False
    # The card's attention section: an open window, and the office's CO₂ high, an alert Home Assistant raises on the
    # CO₂ (a plain binary sensor, as a template one is) with its reading named, the CO₂ the bar watches past its
    # warning too. The harness gives its readings, so the service is off: its own read, failing when a loaded core got to
    # it, took them away between two steps, and the island went back to its first page
    CONFIG = {'bar': {'homeAssistant': {'enable': False, 'url': 'http://127.0.0.1:9', 'co2': 'sensor.office_co2', 'co2High': 1200}},
              'homeAssistant': {'sections': [{'title': 'Needs attention', 'kind': 'attention', 'entities': [
                  'binary_sensor.window', {'entity': 'binary_sensor.office_co2_high', 'label': 'Office CO₂ high', 'icon': 'co2',
                                           'reading': 'sensor.office_co2'}]}]}}

    @classmethod
    def setUpClass(cls):
        cls.SHELL = HARNESS % {'player': str(cls.PLAYER).lower(), 'art': str(cls.ART).lower()}
        super().setUpClass()

    def install_services(self):
        super().install_services()
        services = self.config / 'services'
        shutil.copytree(SOURCE / 'services', services, dirs_exist_ok=True,
                        ignore=shutil.ignore_patterns('IdleInhibit.qml', 'KeyringStorage.qml', 'Translation.qml'))
        (services / 'Agenda.qml').write_text(AGENDA)
        (services / 'ResourceUsage.qml').write_text(RESOURCE_USAGE)

    # With PLAYER, a player playing a song (tests/fake_mpris.py), and with ART its cover
    def start_player(self):
        if not self.PLAYER:
            return
        try:
            import dbus  # noqa: F401
            import gi  # noqa: F401
        except ImportError:
            self.skipTest('python-dbus and PyGObject are required for the fake player')
        if not shutil.which('dbus-daemon'):
            self.skipTest('dbus-daemon is required for a bus of the test\'s own')
        time.sleep(0.5)
        art = self.scratch / 'cover.png'
        cover(art)
        player = subprocess.Popen([sys.executable, str(Path(__file__).parent / 'fake_mpris.py'), str(art) if self.ART else ''])
        self.addCleanup(player.kill)
        time.sleep(1.5)

    def run_once(self):
        tools = self.home / 'bin'
        tools.mkdir()
        (tools / 'secret-tool').write_text('#!/bin/sh\nexit 1\n')  # An empty keyring: Home Assistant is never asked
        (tools / 'secret-tool').chmod(0o755)
        self.enterContext(mock.patch.dict(os.environ, {'PATH': f'{tools}:{os.environ["PATH"]}'}))
        # A session bus of the test's own: whatever this machine plays stays out, and the fake player, if any, is on it
        if shutil.which('dbus-daemon'):
            bus, address = private_bus(self.scratch)
            self.addCleanup(bus.kill)
            self.enterContext(mock.patch.dict(os.environ, {'DBUS_SESSION_BUS_ADDRESS': address}))
        self.start_player()
        self.stub_bar_popups(up=False)
        self.values = self.run_harness()

    def value(self, key):
        return json.loads(self.values[key])


class LiveIslandTest(LiveIslandHarness):
    def test_nothing_live_is_no_page_but_the_days_next_item_and_the_resources(self):
        self.assertEqual([page['key'] for page in self.value('calm')], ['today', 'resources'])

    def test_the_attention_items_then_the_next_item_the_first_shown(self):
        first = self.value('first')
        self.assertEqual(first['pages'], ['home:binary_sensor.window', 'home:binary_sensor.office_co2_high', 'today', 'resources'])
        self.assertEqual(first['shown'], 'home:binary_sensor.window')
        self.assertEqual([first['title'], first['detail']], ['Window', 'Open'])
        self.assertTrue(first["amber"], first)
        self.assertEqual(first['dots'], 4)
        self.assertEqual(first['hoverOpens'], ['home'])

    def test_a_click_steps_to_the_next_page_and_its_card(self):
        second, third = self.value('second'), self.value('third')
        self.assertEqual([second['shown'], second['title'], second['detail']], ['home:binary_sensor.office_co2_high', 'Office CO₂ high', '1777 ppm'])
        self.assertEqual([third['shown'], third['title'], third['detail']], ['today', "Cats' meal · 20 g", '18:00'])
        self.assertFalse(third['amber'])
        self.assertEqual(third['hoverOpens'], ['clock'])

    def test_a_right_click_pins_the_pages_card(self):
        self.assertEqual(self.value('pinned'), ['clock'])

    def test_the_page_shown_stays_when_the_list_changes(self):
        shut = self.value('window shut')
        self.assertEqual(shut['pages'], ['home:binary_sensor.office_co2_high', 'today', 'resources'])
        self.assertEqual(shut['shown'], 'today')
        self.assertEqual(shut['dots'], 3)
        self.assertEqual(self.value('round')['shown'], 'resources')
        self.assertEqual(self.value('stepped')['shown'], 'home:binary_sensor.office_co2_high')  # From the last page back to the first

    def test_something_new_brings_back_the_first_page_after_a_click(self):
        arrived = self.value('arrived')
        self.assertEqual(arrived['pages'], ['home:binary_sensor.window', 'home:binary_sensor.office_co2_high', 'today', 'resources'])
        self.assertEqual(arrived['shown'], 'home:binary_sensor.window')

    def test_the_resources_are_the_last_page_and_open_their_card(self):
        page = self.value('resources')
        self.assertEqual([page['shown'], page['title'], page['detail'], page['amber']], ['resources', 'Memory 54%', 'CPU 12%', False])
        self.assertEqual(page['hoverOpens'], ['resources'])

    def test_a_new_reading_changes_the_figures_in_place(self):
        self.assertEqual(self.value('ticked'), ['Memory 54%', 'CPU 11%', 'resources'])

    def test_the_arrows_of_the_bars_keys_see_each_page_at_once_before_they_go_on(self):
        co2, today, resources = 'home:binary_sensor.office_co2_high', 'today', 'resources'
        self.assertEqual(self.value('turned'), [[today, co2, co2, today, resources, 'past it', resources], 1])

    def test_turned_off_the_resources_are_no_page(self):
        self.assertEqual(self.value('resources off')['pages'], ['home:binary_sensor.office_co2_high', 'today'])

    def test_past_a_warning_the_figures_are_amber(self):
        hot = self.value('hot')
        # The figure past its warning is the one in amber
        self.assertEqual([hot['shown'], hot['title'], hot['detail'], hot['amber']], ['resources', 'CPU 88%', 'Memory 97%', True])

    def test_turned_off_they_are_still_a_page_while_past_a_warning(self):  # Nothing else on the bar tells it
        self.assertEqual(self.value('off and hot')['pages'], ['home:binary_sensor.office_co2_high', 'today', 'resources'])

    def test_the_swap_past_its_warning_is_told_too(self):
        swap = self.value('swap')
        self.assertEqual([swap['shown'], swap['title'], swap['detail'], swap['amber']], ['resources', 'Memory 54%', 'Swap 92%', True])

    def test_the_card_marks_what_the_island_says_in_the_same_amber(self):
        self.assertEqual([self.value(state)['card'] for state in ('resources', 'hot', 'swap', 'cpu')],
                         [[], [['Memory', True]], [['Swap', True]], [['CPU', True]]])

    def test_the_bars_own_rings_are_amber_past_the_same_warnings(self):
        self.assertEqual([self.value(state)['rings'] for state in ('resources', 'hot', 'swap', 'cpu')],
                         [[False, False, False], [True, False, False], [False, True, False], [False, False, True]])

    def test_a_page_that_warns_has_an_amber_dot_even_behind_another(self):
        self.assertEqual(self.value('resources')['amberDots'], ['home:binary_sensor.window', 'home:binary_sensor.office_co2_high'])
        behind = self.value('swap behind')
        self.assertEqual(behind['shown'], 'home:binary_sensor.office_co2_high')
        self.assertEqual(behind['amberDots'], ['home:binary_sensor.office_co2_high', 'resources'])


class LiveIslandPlayingTest(LiveIslandHarness):
    """A player playing a song (tests/fake_mpris.py, its long title and artist): the song is the first page."""
    PLAYER = True

    def test_the_song_playing_is_the_first_page_with_its_progress(self):
        playing = self.value('playing')
        self.assertEqual(playing['pages'][0], 'music')
        self.assertEqual(playing['shown'], 'music')
        self.assertTrue(playing['title'].startswith('The Night Train Across the Milky Way'), playing)
        self.assertTrue(playing['detail'].startswith('Aleksandra'), playing)
        self.assertFalse(playing['amber'])
        self.assertTrue(0 < playing['progress'] < 1, playing)  # 83 s into 245
        self.assertEqual(playing['hoverOpens'], ['music'])
        self.assertFalse(self.value('covered')['cover'])  # No cover: the note


class LiveIslandCoverTest(LiveIslandHarness):
    """A song with a cover: the island shows it in the note's place, as the Music card does."""
    PLAYER = True
    ART = True

    def test_the_song_shows_its_cover_in_the_icons_place(self):
        covered = self.value('covered')
        self.assertEqual(covered['shown'], 'music')
        self.assertTrue(covered['cover'], covered)


if __name__ == '__main__':
    unittest.main()
