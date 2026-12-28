#!/usr/bin/env python3
"""Load the left sidebar's content in this fork (HomeSidebarContent: Read, Watch, Music and Home) in isolated,
offscreen Quickshell: the tabs, a tab opened by name, every tab's page made before it shows, and only the tab's page visible (not all side by side);
with a tab's module off, the tab gone and the sidebar opening on one that shows, and with none on, not opening; the
Home tab from a sections fixture, its attention strip pinned while something in it applies (a binary sensor on, a
reading past its threshold, a state one of its own), its glance chips (what applies first), a section folded to its
primary rows and unfolded by its chevron, its rows' states in words, and its new controls reaching HomeAssistant.act.

Run with: python3 tests/run.py home_sidebar
"""
import json
import os
from pathlib import Path
import threading
import time
import unittest
import urllib.parse

from fake_camera import FakeCamera
from shell_harness import OFFLINE_CONFIG, ShellHarnessTest, merged
from test_home_assistant_bar import TOKEN, UNREACHABLE, Fixture, Unreachable, png

HARNESS = '''//@ pragma UseQApplication
//@ pragma Env QT_QUICK_CONTROLS_STYLE=Basic

import qs
import qs.services
import qs.modules.ii.sidebarLeft
import QtQuick
import Quickshell

ShellRoot {
    id: harnessRoot

    function find(item, name) {
        if (item.objectName === name)
            return item;
        for (const child of item.children) {
            const found = find(child, name);
            if (found)
                return found;
        }
        return null;
    }
    function made(name) {
        return find(content, "page-" + name).item !== null;
    }

    Item {
        width: 460
        height: 900

        HomeSidebarContent {
            id: content
            scopeRoot: harnessRoot
        }
    }

    StepTimer { // Until every tab's page is made in the background, for 5 s at most, before a tab is opened
        interval: 100
        running: true
        property int waited: 0
        onFired: {
            if (LeftSidebar.tabs.length > 0 && LeftSidebar.tabs.every(harnessRoot.made) || ++waited > 50) {
                stop();
                first.start();
            }
        }
    }
    Timer {
        id: first
        interval: 0
        onTriggered: {
            console.log("TEST load ok: true");
            console.log("TEST tabs: " + content.tabButtonList.map(tab => tab.key).join(","));
            console.log("TEST start: " + LeftSidebar.tab + " " + content.tabIndex + " " + ["read", "watch", "music"].map(harnessRoot.made).join(","));
            console.log("TEST music wanted before it shows: " + Music.wanted);
            LeftSidebar.open("music");
            console.log("TEST open music: " + GlobalStates.sidebarLeftOpen + " " + content.tabIndex);
            console.log("TEST music wanted once it shows: " + Music.wanted);
            LeftSidebar.open("nothing");
            console.log("TEST open unknown: " + LeftSidebar.tab);
            LeftSidebar.toggle("music");
            console.log("TEST toggle same: " + GlobalStates.sidebarLeftOpen);
            LeftSidebar.toggle("watch");
            console.log("TEST toggle other: " + GlobalStates.sidebarLeftOpen + " " + LeftSidebar.tab);
            content.setTab(content.tabIndex + 2);
            console.log("TEST wrap: " + LeftSidebar.tab);
            later.start();
        }
    }
    Timer {
        id: later
        interval: 500
        onTriggered: {
            console.log("TEST made: " + ["read", "watch", "music"].map(harnessRoot.made).join(","));
            LeftSidebar.open("watch");
            console.log("TEST shown: " + ["read", "watch", "music"].filter(name => harnessRoot.find(content, "page-" + name).visible).join(","));
            LeftSidebar.open("home");
            console.log("TEST open home off: " + LeftSidebar.tab + " " + harnessRoot.made("home"));
            harnessRoot.find(content, "tab-music").clicked();
            console.log("TEST clicked: " + harnessRoot.shownPages());
            keyed.start();
        }
    }
    function shownPages() {
        return ["read", "watch", "music"].filter(name => harnessRoot.find(content, "page-" + name).visible).join(",");
    }
    Timer {
        id: keyed
        interval: 50 // Mid-slide still
        onTriggered: {
            content.setTab(content.tabIndex + 1); // Ctrl+Page Down's
            console.log("TEST keyed: " + LeftSidebar.tab + " " + harnessRoot.shownPages());
            harnessRoot.find(content, "tab-read").clicked(); // The chosen one: no change
            sameClicked.start();
        }
    }
    Timer {
        id: sameClicked
        interval: 50
        onTriggered: {
            content.setTab(content.tabIndex + 1);
            console.log("TEST keyed after a click on the chosen tab: " + LeftSidebar.tab + " " + harnessRoot.shownPages());
            Qt.quit();
        }
    }
}
'''


WATCH_ON = {'bar': {'jellyfin': {'enable': True}}}  # Watch shows with Jellyfin (no address: nothing is fetched)


class HomeSidebarTest(ShellHarnessTest):
    SHELL = HARNESS
    CONFIG = WATCH_ON
    KEPT_SERVICES = ShellHarnessTest.KEPT_SERVICES + ('LeftSidebar.qml', 'Library.qml', 'Jellyfin.qml', 'Downloads.qml', 'DjMusic.qml', 'Vikunja.qml',
                                                      'Music.qml', 'MprisController.qml')

    def run_once(self):
        self.values = self.run_harness()

    def test_the_tabs_are_read_watch_and_music(self):
        self.assertEqual(self.values['tabs'], 'read,watch,music', self.values)

    def test_it_starts_on_read_with_every_page_made_before_it_shows(self):
        self.assertEqual(self.values['start'], 'read 0 true,true,true', self.values)

    def test_a_tab_opens_by_name(self):
        self.assertEqual(self.values['open music'], 'true 2', self.values)
        self.assertEqual(self.values['open unknown'], 'music', self.values)

    def test_toggle_closes_the_tab_it_shows_and_opens_another(self):
        self.assertEqual(self.values['toggle same'], 'false', self.values)
        self.assertEqual(self.values['toggle other'], 'true watch', self.values)

    def test_the_tabs_wrap_round(self):
        self.assertEqual(self.values['wrap'], 'read', self.values)

    def test_music_made_ahead_asks_navidrome_nothing_until_it_shows(self):
        self.assertEqual(self.values['music wanted before it shows'], 'false', self.values)
        self.assertEqual(self.values['music wanted once it shows'], 'true', self.values)

    def test_pages_are_made_as_they_show(self):
        self.assertEqual(self.values['made'], 'true,true,true', self.values)

    def test_once_every_page_is_made_only_the_tabs_page_is_visible(self):
        self.assertEqual(self.values['shown'], 'watch', self.values)

    def test_home_cant_be_opened_while_its_module_is_off(self):
        self.assertEqual(self.values['open home off'], 'read false', self.values)

    def test_a_tab_clicked_slides_its_page_in_over_the_last(self):
        self.assertEqual(self.values['clicked'], 'read,music', self.values)

    def test_a_tab_from_the_keys_shows_at_once_even_mid_slide(self):
        self.assertEqual(self.values['keyed'], 'read read', self.values)
        self.assertEqual(self.values['keyed after a click on the chosen tab'], 'watch watch', self.values)


KEYS = '''//@ pragma UseQApplication
//@ pragma Env QT_QUICK_CONTROLS_STYLE=Basic
import qs
import qs.services
import qs.modules.common
import qs.modules.ii.sidebarLeft
import QtQuick
import QtTest
import Quickshell

ShellRoot {
    id: harness
    FloatingWindow {
        id: pane
        implicitWidth: 460
        implicitHeight: 900
        HomeSidebarContent { scopeRoot: harness }
    }
    TestCase { id: keys; name: "keys"; when: false }
    function press(key) {
        keys.keyClick(key);
        for (let node = pane.contentItem.Window.activeFocusItem; node; node = node.parent)
            if (node.objectName.length > 0)
                return node.objectName + ":" + LeftSidebar.tab;
        return ":" + LeftSidebar.tab;
    }
    property var seen: ({})
    readonly property var steps: [
        () => harness.seen.tab = [harness.press(Qt.Key_Tab), harness.press(Qt.Key_Tab)],
        () => harness.seen.back = harness.press(Qt.Key_Backtab),
        () => harness.seen.arrows = [harness.press(Qt.Key_Right), harness.press(Qt.Key_Right), harness.press(Qt.Key_Right), harness.press(Qt.Key_Home), harness.press(Qt.Key_Left), harness.press(Qt.Key_End)]
    ]
    property int step: 0
    // Not a repeating timer: keyClick spins the event loop, so under load one fired again inside a step, quit before the
    // step's keys were in, and the shell died as its root went under the handler still running.
    Timer {
        interval: 300
        running: Config.ready
        onTriggered: {
            if (harness.step === harness.steps.length) {
                console.log("TEST seen: " + JSON.stringify(harness.seen));
                console.log("TEST load ok: true");
                Qt.quit();
                return;
            }
            try {
                harness.steps[harness.step++]();
            } finally {
                restart();
            }
        }
    }
}
'''


class HomeSidebarKeysTest(ShellHarnessTest):
    """The tab bar from the keyboard: one stop for Tab, on the tab that shows, with nothing unseen after it; Left
    and Right choose the tab beside it as they go and stop at the ends, Home and End go to the first and last."""
    SHELL = KEYS
    CONFIG = WATCH_ON
    KEPT_SERVICES = HomeSidebarTest.KEPT_SERVICES

    def run_once(self):
        self.seen = json.loads(self.run_harness()["seen"])

    def test_tab_stops_once_on_the_tab_bar_then_on_the_page(self):
        self.assertEqual(self.seen['tab'], ['tab-read:read', 'readSearch:read'])
        self.assertEqual(self.seen['back'], 'tab-read:read')

    def test_left_and_right_choose_the_tab_as_they_go(self):
        self.assertEqual(self.seen['arrows'], ['tab-watch:watch', 'tab-music:music', 'tab-music:music', 'tab-read:read', 'tab-read:read', 'tab-music:music'],
                         'right twice, right at the end, Home, left at the start, End')


MODULES_OFF = '''//@ pragma UseQApplication
//@ pragma Env QT_QUICK_CONTROLS_STYLE=Basic
import qs
import qs.services
import qs.modules.common
import qs.modules.ii.sidebarLeft
import qs.modules.ii.bar.music
import QtQuick
import Quickshell

ShellRoot {
    id: harnessRoot
    Item {
        width: 460
        height: 900
        HomeSidebarContent {
            id: content
            scopeRoot: harnessRoot
        }
    }
    FloatingWindow {
        implicitWidth: 100
        implicitHeight: 40
        MusicBar { id: musicPill }
    }
    function state() {
        return GlobalStates.sidebarLeftOpen + " " + LeftSidebar.tab;
    }
    Timer {
        interval: 1000
        running: ForkConfig.ready
        onTriggered: {
            console.log("TEST tabs: " + content.tabButtonList.map(tab => tab.key).join(","));
            LeftSidebar.open("read");
            console.log("TEST open read: " + harnessRoot.state());
            LeftSidebar.toggle("read");
            console.log("TEST toggle read: " + harnessRoot.state());
            LeftSidebar.toggle("read");
            console.log("TEST toggle read again: " + harnessRoot.state());
            GlobalStates.sidebarLeftOpen = false;
            GlobalStates.sidebarLeftOpen = true;
            console.log("TEST opened directly: " + GlobalStates.sidebarLeftOpen);
            GlobalStates.sidebarLeftOpen = false;
            musicPill.clicked();
            const card = musicPill.children.find(child => child.pinned !== undefined);
            console.log("TEST music pill: " + GlobalStates.sidebarLeftOpen + " " + LeftSidebar.tab + " " + card.pinned);
            console.log("TEST load ok: true");
            Qt.quit();
        }
    }
}
'''


class ReadOffTest(ShellHarnessTest):
    """Super+Y, `qs ipc call sidebarTab open read` and the cards ask for Read: with it off, the first tab that shows."""
    SHELL = MODULES_OFF
    CONFIG = {'bar': {'jellyfin': {'enable': True}}, 'library': {'read': False}}
    KEPT_SERVICES = HomeSidebarTest.KEPT_SERVICES

    def run_once(self):
        self.stub_bar_popups()
        self.values = self.run_harness()

    def test_the_read_tab_is_gone(self):
        self.assertEqual(self.values['tabs'], 'watch,music', self.values)

    def test_asked_for_read_it_opens_on_the_first_tab_that_shows(self):
        self.assertEqual(self.values['open read'], 'true watch', self.values)

    def test_the_music_pill_opens_music(self):
        self.assertEqual(self.values['music pill'], 'true music false', self.values)

    def test_toggling_read_closes_it_on_that_tab_and_opens_it_again(self):
        self.assertEqual(self.values['toggle read'], 'false watch', self.values)
        self.assertEqual(self.values['toggle read again'], 'true watch', self.values)


class EveryTabOffTest(ShellHarnessTest):
    """Read and Music off, and nothing to watch (no Jellyfin, no downloads): the sidebar has nothing to show, so it
    stays shut, asked for a tab or opened directly (Super+B, the bar's left half, a screen corner)."""
    SHELL = MODULES_OFF
    CONFIG = {'library': {'read': False, 'music': False}}
    KEPT_SERVICES = HomeSidebarTest.KEPT_SERVICES

    def run_once(self):
        self.stub_bar_popups()
        self.values = self.run_harness()

    def test_no_tab_shows(self):
        self.assertEqual(self.values['tabs'], '', self.values)

    def test_asked_for_a_tab_it_stays_shut(self):
        self.assertEqual(self.values['open read'], 'false', self.values)
        self.assertEqual(self.values['toggle read again'], 'false', self.values)

    def test_the_music_pill_pins_its_card_instead(self):
        self.assertEqual(self.values['music pill'], 'false  true', self.values)

    def test_opened_directly_it_shuts_again(self):
        self.assertEqual(self.values['opened directly'], 'false', self.values)


HOME = '''//@ pragma UseQApplication
//@ pragma Env QT_QUICK_CONTROLS_STYLE=Basic
import qs
import qs.services
import qs.modules.ii.sidebarLeft
import QtQuick
import Quickshell

ShellRoot {
    id: harnessRoot
    Item {
        width: 460
        height: 900
        HomeSidebarContent {
            id: content
            scopeRoot: harnessRoot
        }
    }
    function find(item, name) {
        if (item.objectName === name)
            return item;
        for (const child of item.children) {
            const found = find(child, name);
            if (found)
                return found;
        }
        return null;
    }
    // The titles of the sections shown under an item, each with its rows shown
    function sections(item) {
        let found = [];
        for (const child of item.children) {
            if (!child.visible)
                continue;
            if (child.section !== undefined)
                found.push([child.label, ...harnessRoot.rows(child)]);
            else
                found = found.concat(harnessRoot.sections(child));
        }
        return found;
    }
    // A section's rows and its tiles (a light's, a switch's), as each is named
    function rows(item) {
        let found = [];
        for (const child of item.children)
            if (child.visible)
                found = found.concat((child.popupSegment === true || child.toggleModel !== undefined) && child.objectName.startsWith("home:")
                    ? [child.objectName] : harnessRoot.rows(child));
        return found;
    }
    function strip() {
        const tab = harnessRoot.find(content, "homeTab");
        const pinned = harnessRoot.find(tab, "homeAttention");
        return { pinned: pinned.visible ? harnessRoot.sections(pinned) : null, page: harnessRoot.sections(harnessRoot.find(tab, "homePage")) };
    }
    // Open as soon as the module is on, before Home Assistant first answers, as at a login with the tab open
    function openEarly() {
        if (HomeAssistant.enabled && !HomeAssistant.load.has)
            LeftSidebar.open("home");
    }
    Component.onCompleted: harnessRoot.openEarly()
    Connections {
        target: HomeAssistant
        function onEnabledChanged() { harnessRoot.openEarly(); }
    }
    // Each sensor's trend line: [shown, how many readings it draws], null for a row with none in it
    function trends(ids) {
        return ids.map(id => harnessRoot.find(content, "homeTrend:" + id)).map(line => line ? [line.visible, line.values.length] : null);
    }
    property int step: 0
    property int waited: 0
    StepTimer {
        interval: 100
        running: true
        onFired: {
            harnessRoot.waited += interval;
            if (harnessRoot.step === 0 && (["ready", "error"].includes(HomeAssistant.load.status) || harnessRoot.waited > 10000)) {
                console.log("TEST state: " + HomeAssistant.load.status);
                console.log("TEST tabs: " + content.tabButtonList.map(tab => tab.key).join(","));
                console.log("TEST card: " + HomeAssistant.cardSections.map(section => section.title).join(","));
                LeftSidebar.open("home");
                console.log("TEST opened: " + GlobalStates.sidebarLeftOpen + " " + LeftSidebar.tab);
                harnessRoot.step = 1;
            } else if (harnessRoot.step === 1 && (HomeAssistant.live && Object.keys(HomeAssistant.history).length > 0 || harnessRoot.waited > 10000)) {
                // The stream's snapshot is in, and nothing but a change in Home Assistant replaces the map now, so nothing puts the leak back on
                console.log("TEST leak on: " + JSON.stringify(harnessRoot.strip()));
                console.log("TEST trends: " + JSON.stringify(harnessRoot.trends(["sensor.air_temperature", "sensor.visits",
                    "sensor.air_carbon_dioxide", "sensor.air_humidity", "sensor.dispensed"])));
                HomeAssistant.load.succeed(Object.assign({}, HomeAssistant.entities, { "binary_sensor.leak": { state: "off", unit: "", name: "Water leak" } }));
                harnessRoot.step = 2;
            } else if (harnessRoot.step === 2) {
                console.log("TEST leak off: " + JSON.stringify(harnessRoot.strip()));
                console.log("TEST load ok: true");
                Qt.quit();
            }
        }
    }
}
'''


class HomeTabTest(Fixture, ShellHarnessTest):
    """The Home tab from a sections fixture, against the fake Home Assistant: its attention section pinned above the
    page while a sensor in it is on, and gone once it's off; the other sections on the page, in their order, whatever
    the card's own shorter list holds."""
    SHELL = HOME
    KEPT_SERVICES = HomeSidebarTest.KEPT_SERVICES + ('HomeAssistant.qml',)
    SECTIONS = [
        {'title': 'Readings', 'entities': ['sensor.air_temperature', 'sensor.visits',
                                           {'entity': 'sensor.air_carbon_dioxide', 'figure': True},
                                           {'entity': 'sensor.air_humidity', 'figure': True, 'trend': True}]},
        {'title': 'Food', 'trends': True, 'entities': ['sensor.dispensed']},
        {'title': 'Needs attention', 'kind': 'attention', 'entities': ['binary_sensor.leak', 'binary_sensor.window']},
        {'title': 'Switches', 'entities': ['light.strip', 'switch.radiator']},
    ]

    def run_once(self):
        path = os.environ['PATH']
        os.environ['PATH'] = self.make(TOKEN)
        config = merged(WATCH_ON, {'bar': {'homeAssistant': {'enable': True, 'url': self.fake.url}},
                                   'homeAssistant': {'sections': self.SECTIONS,
                                                     'card': [{'title': 'Glance', 'entities': ['light.strip']}]}})
        try:
            for name in ('config.json', 'fork.json'):  # The fake's address is known only now, past make_home
                (self.home / 'config/illogical-impulse' / name).write_text(json.dumps(merged(OFFLINE_CONFIG, config)))
            self.values = self.run_harness()
        finally:
            os.environ['PATH'] = path

    def test_home_is_the_fourth_tab_and_opens_by_name(self):
        self.assertEqual(self.values['state'], 'ready', self.values)
        self.assertEqual(self.values['tabs'], 'read,watch,music,home', self.values)
        self.assertEqual(self.values['opened'], 'true home', self.values)

    def test_the_card_has_its_own_list_and_the_tab_every_section(self):
        self.assertEqual(self.values['card'], 'Glance', self.values)
        self.assertEqual([title for title, *_ in json.loads(self.values['leak on'])['page']], ['Readings', 'Food', 'Switches'])

    def test_the_attention_strip_is_pinned_while_something_in_it_is_on(self):
        on = json.loads(self.values['leak on'])
        self.assertEqual(on['pinned'], [['Needs attention', 'home:binary_sensor.leak']])
        self.assertEqual(on['page'], [['Readings', 'home:sensor.air_temperature', 'home:sensor.visits', 'home:sensor.air_carbon_dioxide'],
                                      ['Food', 'home:sensor.dispensed'],
                                      ['Switches', 'home:light.strip', 'home:switch.radiator']])

    def test_the_attention_strip_goes_once_nothing_in_it_is_on(self):
        off = json.loads(self.values['leak off'])
        self.assertIsNone(off['pinned'])
        self.assertEqual([title for title, *_ in off['page']], ['Readings', 'Food', 'Switches'])

    def test_a_measured_sensor_draws_its_last_day_and_a_counter_doesnt(self):
        temperature, visits, co2, humidity, dispensed = json.loads(self.values['trends'])
        # Home Assistant measures them (state_class), as a row and as a figure: a day as 48 half hours
        self.assertEqual(temperature, [True, 48])
        self.assertEqual(co2, [True, 48])
        # No state class: no line unless its entry or its section asks; one asked for with no history has none in its
        # row, which would otherwise keep a gap at its end
        self.assertIsNone(visits)
        self.assertEqual(humidity, [True, 48])
        self.assertIsNone(dispensed)

    def test_the_history_is_one_read_of_the_sensors_that_draw_a_line(self):
        reads = [path for method, path, *_ in self.fake.requests if path.startswith('/api/history/period/')]
        self.assertEqual(len(reads), 1, reads)
        wanted = urllib.parse.parse_qs(reads[0].partition('?')[2])['filter_entity_id'][0].split(',')
        self.assertEqual(sorted(wanted), ['sensor.air_carbon_dioxide', 'sensor.air_humidity', 'sensor.air_temperature',
                                          'sensor.dispensed'])


class HomeTabUnreachableTest(Unreachable, ShellHarnessTest):
    """The Home tab while Home Assistant can't be reached."""
    SHELL = HOME[:HOME.index('    property int step: 0')] + '    function view() { return harnessRoot.find(content, "homeTab"); }\n' + UNREACHABLE
    KEPT_SERVICES = HomeSidebarTest.KEPT_SERVICES + ('HomeAssistant.qml',)

    def is_old(self, text):
        return text.startswith("Couldn't refresh · from ")

    def run_once(self):
        self.run_lost(WATCH_ON)


TILE_KEYS = KEYS.replace('import qs.modules.common\n', 'import qs.modules.common\nimport qs.modules.common.functions\n').replace(
    'function press(key) {\n        keys.keyClick(key);', 'function press(key, modifiers) {\n        keys.keyClick(key, modifiers ?? Qt.NoModifier);').replace(
    '''    readonly property var steps: [
        () => harness.seen.tab = [harness.press(Qt.Key_Tab), harness.press(Qt.Key_Tab)],
        () => harness.seen.back = harness.press(Qt.Key_Backtab),
        () => harness.seen.arrows = [harness.press(Qt.Key_Right), harness.press(Qt.Key_Right), harness.press(Qt.Key_Right), harness.press(Qt.Key_Home), harness.press(Qt.Key_Left), harness.press(Qt.Key_End)]
    ]''', '''    function find(item, name) {
        if (item.objectName === name)
            return item;
        for (const child of item.children) {
            const found = find(child, name);
            if (found)
                return found;
        }
        return null;
    }
    property int waits: 0
    readonly property var steps: [
        () => { LeftSidebar.open("home"); KeyNav.shown = true; },
        () => { if (!HomeAssistant.live && harness.waits++ < 30) harness.step--; },
        () => KeyNav.focus(harness.find(pane.contentItem, "home:light.strip")),
        () => harness.seen.tab = harness.press(Qt.Key_Tab),
        () => KeyNav.focus(harness.find(pane.contentItem, "home:switch.radiator")),
        () => harness.seen.back = harness.press(Qt.Key_Backtab, Qt.ShiftModifier)
    ]''')


class HomeTilesKeysTest(Fixture, ShellHarnessTest):
    """Tab and Shift+Tab leave a section's tiles as they leave its rows, from any tile: Qt's own order would go to
    the tile beside it, and the focus would come back to the section's first one, so Tab never got out."""
    SHELL = TILE_KEYS
    KEPT_SERVICES = HomeTabTest.KEPT_SERVICES
    SECTIONS = [
        {'title': 'Readings', 'entities': ['sensor.air_temperature']},
        {'title': 'Switches', 'entities': ['light.strip', 'switch.radiator']},
    ]

    def run_once(self):
        path = os.environ['PATH']
        os.environ['PATH'] = self.make(TOKEN)
        config = merged(WATCH_ON, {'bar': {'homeAssistant': {'enable': True, 'url': self.fake.url}},
                                   'homeAssistant': {'sections': self.SECTIONS}})
        try:
            for name in ('config.json', 'fork.json'):
                (self.home / 'config/illogical-impulse' / name).write_text(json.dumps(merged(OFFLINE_CONFIG, config)))
            self.seen = json.loads(self.run_harness()['seen'])
        finally:
            os.environ['PATH'] = path

    def test_tab_and_shift_tab_leave_the_tiles(self):
        tiles = ('home:light.strip:home', 'home:switch.radiator:home')
        self.assertNotIn(self.seen['tab'], tiles, self.seen)
        self.assertNotIn(self.seen['back'], tiles, self.seen)


def patched(text, *pairs):
    for old, new in pairs:
        assert old in text, f'the harness no longer has: {old[:60]}'
        text = text.replace(old, new)
    return text


CARDS = patched(HOME, ('''    property int step: 0''', '''    function chips() {
        const found = [];
        const walk = item => {
            for (const child of item.children) {
                if (child.objectName.startsWith("homeChip:") && child.visible)
                    found.push(child.objectName);
                walk(child);
            }
        };
        walk(harnessRoot.find(content, "homeGlance"));
        return found;
    }
    // What a row shows: its label, its value (or its tag), and the line under its label
    function reads(name) {
        const row = harnessRoot.find(content, name);
        return row ? [row.label, row.value || row.tag, row.subtitle] : null;
    }
    function byId(pairs) { // Quickshell's JS has no Object.fromEntries
        const found = {};
        for (const [id, value] of pairs)
            found[id] = value;
        return found;
    }
    function press(name) {
        harnessRoot.find(content, name).clicked();
    }
    function setPoint() {
        const thermostat = harnessRoot.find(content, "home:climate.office");
        return [thermostat.asked, thermostat.target];
    }
    property string failure: "" // The first error a call brought
    Connections {
        target: HomeAssistant
        function onCallErrorChanged() {
            if (!harnessRoot.failure)
                harnessRoot.failure = HomeAssistant.callError;
        }
    }
    property int at: 0
    property int step: 0'''), ('''            } else if (harnessRoot.step === 1 && (HomeAssistant.live && Object.keys(HomeAssistant.history).length > 0 || harnessRoot.waited > 10000)) {
                // The stream's snapshot is in, and nothing but a change in Home Assistant replaces the map now, so nothing puts the leak back on
                console.log("TEST leak on: " + JSON.stringify(harnessRoot.strip()));
                console.log("TEST trends: " + JSON.stringify(harnessRoot.trends(["sensor.air_temperature", "sensor.visits",
                    "sensor.air_carbon_dioxide", "sensor.air_humidity", "sensor.dispensed"])));
                HomeAssistant.load.succeed(Object.assign({}, HomeAssistant.entities, { "binary_sensor.leak": { state: "off", unit: "", name: "Water leak" } }));
                harnessRoot.step = 2;
            } else if (harnessRoot.step === 2) {
                console.log("TEST leak off: " + JSON.stringify(harnessRoot.strip()));
                console.log("TEST load ok: true");
                Qt.quit();
            }''', '''            } else if (harnessRoot.step === 1 && (HomeAssistant.load.updatedAt > harnessRoot.firstAnswer || harnessRoot.waited > 10000)) {
                console.log("TEST chips: " + JSON.stringify(harnessRoot.chips()));
                console.log("TEST folded: " + JSON.stringify(harnessRoot.strip()));
                console.log("TEST reads: " + JSON.stringify(harnessRoot.byId(["sensor.desk_time", "sensor.brush_left", "sensor.power_source",
                    "binary_sensor.door", "binary_sensor.base", "binary_sensor.floor", "climate.office:row", "vacuum.robot:row", "input_button.reset"]
                    .map(id => [id, harnessRoot.reads("home:" + id)]))));
                harnessRoot.press("home:vacuum.robot:start");
                harnessRoot.press("homeFold:Readings");
                harnessRoot.at = harnessRoot.waited;
                harnessRoot.step = 2;
            } else if (harnessRoot.step === 2 && harnessRoot.waited - harnessRoot.at > 800) {
                console.log("TEST unfolded: " + JSON.stringify(harnessRoot.strip()));
                for (let tap = 0; tap < 3; tap++)
                    harnessRoot.press("home:climate.office:up");
                console.log("TEST warmer: " + JSON.stringify(harnessRoot.setPoint()));
                const plan = harnessRoot.find(content, "home:input_select.plan_monday");
                plan.tapped(0, plan);
                const menu = harnessRoot.find(content, "homeMenu");
                console.log("TEST plan menu: " + JSON.stringify([menu.shown, menu.title, menu.entries.map(entry => entry.text)]));
                menu.entries[2].action();
                const tuesday = harnessRoot.find(content, "homeCell:select.plan_tuesday");
                plan.tapped(1, tuesday);
                console.log("TEST tuesday: " + JSON.stringify([tuesday.modelData.value, menu.entries.map(entry => entry.text)]));
                menu.close();
                harnessRoot.press("homeFold:Readings");
                harnessRoot.at = harnessRoot.waited;
                harnessRoot.step = 3;
            } else if (harnessRoot.step === 3 && harnessRoot.waited - harnessRoot.at > 800) {
                // Unfolded and folded again before it has finished: it ends as the last tap asked
                console.log("TEST refolded: " + JSON.stringify(harnessRoot.strip()));
                harnessRoot.press("homeFold:Readings");
                harnessRoot.step = 31;
            } else if (harnessRoot.step === 31) {
                harnessRoot.press("homeFold:Readings");
                harnessRoot.at = harnessRoot.waited;
                harnessRoot.step = 32;
            } else if (harnessRoot.step === 32 && harnessRoot.waited - harnessRoot.at > 800) {
                console.log("TEST turned round: " + JSON.stringify(harnessRoot.strip()));
                console.log("TEST failure: " + JSON.stringify(harnessRoot.failure));
                console.log("TEST set point back: " + JSON.stringify(harnessRoot.setPoint()));
                const changed = {
                    "sensor.desiccant": { state: "21", unit: "d", name: "Desiccant" },
                    "sensor.robot_status": { state: "error", unit: "", name: "", deviceClass: "enum" },
                    "sensor.air_carbon_dioxide": { state: "1310", unit: "ppm", name: "" }
                };
                HomeAssistant.load.succeed(Object.assign({}, HomeAssistant.entities, changed));
                harnessRoot.step = 4;
            } else if (harnessRoot.step === 4) {
                console.log("TEST changed: " + JSON.stringify(harnessRoot.strip()));
                console.log("TEST chips changed: " + JSON.stringify(harnessRoot.chips()));
                console.log("TEST load ok: true");
                Qt.quit();
            }'''))


class HomeCardsTest(Fixture, ShellHarnessTest):
    """The Home tab as its design has it, against the fake Home Assistant: the expected words are
    Home Assistant's own for each state (its binary_sensor device classes, vacuum and climate states), and the
    approved mock's where Home Assistant has none."""
    SHELL = CARDS
    KEPT_SERVICES = HomeSidebarTest.KEPT_SERVICES + ('HomeAssistant.qml',)
    SECTIONS = [
        {'title': 'Needs attention', 'kind': 'attention', 'entities': [
            {'entity': 'sensor.desiccant', 'below': 8, 'format': '%1 days left', 'unit': ''},
            {'entity': 'sensor.meter_battery', 'below': 20},
            {'entity': 'sensor.robot_status', 'is': ['error'], 'label': 'Robot'},
            'binary_sensor.leak']},
        {'title': 'Readings', 'primary': ['sensor.air_temperature', 'climate.office'], 'entities': [
            {'entity': 'sensor.air_temperature', 'figure': True}, {'entity': 'sensor.air_humidity', 'figure': True},
            'sensor.desk_time', 'sensor.brush_left', 'sensor.power_source',
            'binary_sensor.door', 'binary_sensor.base', 'binary_sensor.floor', 'climate.office', 'light.strip']},
        {'title': 'Cleaning', 'entities': [
            {'entity': 'vacuum.robot', 'status': 'sensor.robot_status'},
            {'entity': 'input_select.plan_monday', 'plan': True, 'label': 'Mon', 'day': 1},
            {'entity': 'select.plan_tuesday', 'plan': True, 'label': 'Tue', 'day': 2},
            'input_button.reset']},
    ]
    GLANCE = [
        {'entity': 'sensor.visits', 'label': 'Visits'},
        {'entity': 'sensor.air_carbon_dioxide', 'above': 1200},
        {'entity': 'vacuum.mop', 'is': ['cleaning'], 'label': 'Cleaning'},
        {'entity': 'binary_sensor.window', 'is': ['on'], 'label': 'Window'},
    ]

    def run_once(self):
        path = os.environ['PATH']
        locale = {key: os.environ.pop(key) for key in ('LC_ALL', 'LC_NUMERIC', 'LANG', 'TZ') if key in os.environ}
        os.environ.update(PATH=self.make(TOKEN), LANG='en_US.UTF-8', LC_NUMERIC='es_ES.UTF-8', TZ='Europe/Paris')
        config = merged(WATCH_ON, {'bar': {'homeAssistant': {'enable': True, 'url': self.fake.url}},
                                   'homeAssistant': {'sections': self.SECTIONS, 'glance': self.GLANCE}})
        try:
            for name in ('config.json', 'fork.json'):
                (self.home / 'config/illogical-impulse' / name).write_text(json.dumps(merged(OFFLINE_CONFIG, config)))
            self.fake.failing.add('vacuum.start')
            self.values = self.run_harness()
        finally:
            for key in ('LANG', 'LC_NUMERIC', 'TZ'):
                os.environ.pop(key, None)
            os.environ.update(locale, PATH=path)

    def value(self, key):
        return json.loads(self.values[key])

    def test_what_applies_now_comes_first_then_the_chips_that_always_show(self):
        self.assertEqual(self.value('chips'), ['homeChip:vacuum.mop', 'homeChip:sensor.visits'])
        self.assertEqual(self.value('chips changed'),
                         ['homeChip:sensor.air_carbon_dioxide', 'homeChip:vacuum.mop', 'homeChip:sensor.visits'])

    def test_an_attention_row_shows_below_its_threshold_and_hides_above_it(self):
        self.assertEqual(self.value('folded')['pinned'], [['Needs attention', 'home:sensor.desiccant', 'home:binary_sensor.leak']])
        # The desiccant back to 21 days hides it; the robot's status turning to error shows it
        self.assertEqual(self.value('changed')['pinned'], [['Needs attention', 'home:sensor.robot_status', 'home:binary_sensor.leak']])

    def test_a_section_with_primary_rows_shows_them_folded_and_the_rest_unfolded(self):
        readings = lambda key: next(rows for title, *rows in self.value(key)['page'] if title == 'Readings')
        self.assertEqual(readings('folded'), ['home:sensor.air_temperature', 'home:climate.office:row'])
        # A light that isn't primary is a tile that folds with the rows, above them
        self.assertEqual(readings('unfolded'), ['home:light.strip', 'home:sensor.air_temperature', 'home:climate.office:row', 'home:sensor.desk_time',
                                                'home:sensor.brush_left', 'home:sensor.power_source', 'home:binary_sensor.door',
                                                'home:binary_sensor.base', 'home:binary_sensor.floor'])
        self.assertEqual(readings('refolded'), readings('folded'))

    def test_a_fold_tapped_again_mid_way_ends_as_the_last_tap_asked(self):
        self.assertEqual(self.value('turned round'), self.value('refolded'))

    def test_a_section_without_primary_rows_shows_them_all(self):
        cleaning = next(rows for title, *rows in self.value('folded')['page'] if title == 'Cleaning')
        self.assertEqual(cleaning, ['home:vacuum.robot:row', 'home:input_select.plan_monday', 'home:input_button.reset'])

    def test_states_read_in_home_assistants_words(self):
        reads = self.value('reads')
        self.assertEqual(reads['binary_sensor.door'][1], 'Open')
        self.assertEqual(reads['binary_sensor.base'][1], 'OK')
        self.assertEqual(reads['binary_sensor.floor'][1], 'Wet')
        self.assertEqual(reads['climate.office:row'][2], 'Heating · set to 20°')
        self.assertEqual(reads['vacuum.robot:row'][0], 'Docked · segment cleaning')

    def test_states_home_assistant_leaves_raw_read_as_the_mock_has_them(self):
        reads = self.value('reads')
        self.assertEqual(reads['sensor.power_source'][1], 'Online · mains')
        self.assertEqual(reads['sensor.desk_time'][1], '45 min')
        self.assertEqual(reads['sensor.brush_left'][1], '12 days')
        self.assertEqual(reads['input_button.reset'][2], 'Not marked yet')

    def test_the_cards_buttons_call_home_assistant(self):
        self.assertEqual(self.value('plan menu'), [True, 'Mon', ['Off', 'Vacuum', 'Vacuum and mop']])
        # A select's raw options read as words, the option itself what's sent
        self.assertEqual(self.value('tuesday'), ['Vacuum and mop', ['Off', 'Vacuum', 'Vacuum and mop']])
        # Three taps on + from 20° in the climate's 0.5 steps are one call, once they pause
        self.assertEqual(self.fake.called, [
            ('vacuum.start', {'entity_id': 'vacuum.robot'}),
            ('input_select.select_option', {'option': 'Vacuum and mop', 'entity_id': 'input_select.plan_monday'}),
            ('climate.set_temperature', {'temperature': 21.5, 'entity_id': 'climate.office'})])

    def test_the_set_point_shows_the_taps_until_home_assistants_comes_back_over_the_stream(self):
        self.assertEqual(self.value('warmer'), [21.5, 21.5])
        self.assertEqual(self.value('set point back'), [None, 21.5])  # The card's own (NaN) gone, Home Assistant's 21.5

    def test_a_call_home_assistant_fails_shows_as_the_tabs_error(self):
        self.assertEqual(self.value('failure'), 'the server answered 500')


TIMES = HOME[:HOME.index('    property int step: 0')] + '''    function reads(name) {
        const row = harnessRoot.find(content, name);
        return row ? [row.label, row.value] : null;
    }
    function press(name) {
        harnessRoot.find(content, name).clicked();
    }
    function tap(name) {
        harnessRoot.find(content, name).tapped();
    }
    function editing(name) {
        return [harnessRoot.find(content, name + ":editor").visible, HomeAssistant.calls.length];
    }
    // When the call's error came and went, noted as it does: a loaded machine's step may see it 200 ms late
    property real failedAt: 0
    property real clearedAt: 0
    property string errorAtUpdate: "none" // The call's error as the stream's update after it lands
    Connections {
        target: HomeAssistant
        function onEntitiesChanged() {
            if (harnessRoot.errorAtUpdate === "none" && HomeAssistant.value("input_datetime.day") === "2026-12-25")
                harnessRoot.errorAtUpdate = HomeAssistant.callError + " | " + HomeAssistant.load.error;
        }
        function onCallErrorChanged() {
            if (HomeAssistant.callError)
                harnessRoot.failedAt = Date.now();
            else
                harnessRoot.clearedAt = Date.now();
        }
    }
    property real at: 0
    property int step: 0
    property int waited: 0
    StepTimer {
        interval: 100
        running: true
        onFired: {
            harnessRoot.waited += interval;
            if (harnessRoot.waited > 40000) {
                console.log("TEST stuck at: " + harnessRoot.step);
                Qt.quit();
            } else if (harnessRoot.step === 0 && (["ready", "error"].includes(HomeAssistant.load.status) || harnessRoot.waited > 10000)) {
                HomeAssistant.callErrorShown = 3000;
                LeftSidebar.open("home");
                harnessRoot.step = 1;
            } else if (harnessRoot.step === 1 && (HomeAssistant.live || harnessRoot.waited > 10000)) {
                console.log("TEST rows: " + JSON.stringify(harnessRoot.rows(harnessRoot.find(content, "homePage"))));
                console.log("TEST reads: " + JSON.stringify(["wake:row", "trip:row", "day"].map(id => harnessRoot.reads("home:input_datetime." + id))));
                harnessRoot.tap("home:input_datetime.wake:row");
                harnessRoot.press("home:input_datetime.wake:hourUp");
                console.log("TEST cancelled: " + JSON.stringify(harnessRoot.editing("home:input_datetime.wake")));
                harnessRoot.press("home:input_datetime.wake:cancel");
                console.log("TEST after cancel: " + JSON.stringify(harnessRoot.editing("home:input_datetime.wake")));
                harnessRoot.tap("home:input_datetime.wake:row");
                for (let tap = 0; tap < 3; tap++)
                    harnessRoot.press("home:input_datetime.wake:hourUp");
                harnessRoot.press("home:input_datetime.wake:minuteDown");
                harnessRoot.press("home:input_datetime.wake:minuteDown");
                console.log("TEST stepped: " + JSON.stringify(harnessRoot.editing("home:input_datetime.wake")));
                harnessRoot.press("home:input_datetime.wake:set");
                console.log("TEST set: " + JSON.stringify([...harnessRoot.editing("home:input_datetime.wake"), harnessRoot.reads("home:input_datetime.wake:row")]));
                harnessRoot.tap("home:input_datetime.trip:row");
                harnessRoot.press("home:input_datetime.trip:minuteUp");
                for (let tap = 0; tap < 9; tap++)
                    harnessRoot.press("home:input_datetime.trip:hourDown");
                harnessRoot.press("home:input_datetime.trip:set");
                harnessRoot.press("home:light.strip");
                harnessRoot.step = 2;
            } else if (harnessRoot.step === 2 && HomeAssistant.callError) {
                harnessRoot.step = 3;
            } else if (harnessRoot.step === 3 && !HomeAssistant.callError) {
                console.log("TEST error at update: " + JSON.stringify(harnessRoot.errorAtUpdate));
                console.log("TEST cleared after: " + (harnessRoot.clearedAt - harnessRoot.failedAt));
                harnessRoot.press("home:light.strip");
                harnessRoot.step = 4;
            } else if (harnessRoot.step === 4 && HomeAssistant.callError) {
                harnessRoot.at = Date.now();
                harnessRoot.tap("home:input_datetime.wake:row");
                harnessRoot.press("home:input_datetime.wake:minuteUp");
                harnessRoot.press("home:input_datetime.wake:set");
                harnessRoot.step = 5;
            } else if (harnessRoot.step === 5 && !HomeAssistant.callError) {
                console.log("TEST cleared by a call after: " + (Date.now() - harnessRoot.at));
                console.log("TEST load ok: true");
                Qt.quit();
            }
        }
    }
}
'''


class HomeTimeTest(Fixture, ShellHarnessTest):
    """An input_datetime with a time set from its row, against the fake Home Assistant: one call on Set, none on a step
    or on Cancel, its date kept; one with a date alone read only. And a failed call's error kept through the stream's
    next update, until a set time passes or a call goes through."""
    SHELL = TIMES
    KEPT_SERVICES = HomeSidebarTest.KEPT_SERVICES + ('HomeAssistant.qml',)
    SECTIONS = [{'title': 'Times', 'entities': ['input_datetime.wake', 'input_datetime.trip', 'input_datetime.day', 'light.strip']}]

    def run_once(self):
        path = os.environ['PATH']
        os.environ['PATH'] = self.make(TOKEN)
        self.fake.states['input_datetime.trip'] = {'state': '2026-12-24 08:15:00', 'attributes': {'friendly_name': 'Trip'}}
        self.fake.states['input_datetime.day'] = {'state': '2026-12-24', 'attributes': {'friendly_name': 'Day'}}
        self.fake.failing.add('light.toggle')
        config = merged(WATCH_ON, {'bar': {'homeAssistant': {'enable': True, 'url': self.fake.url}},
                                   'homeAssistant': {'sections': self.SECTIONS}})
        done = threading.Event()

        def update_after_the_failure():  # A line from the stream once the toggle's 500 is in
            while not done.is_set() and ('light.toggle', {'entity_id': 'light.strip'}) not in self.fake.called:
                time.sleep(0.05)
            if not done.wait(1):
                self.fake.change('input_datetime.day', {'+': {'s': '2026-12-25', 'lc': 1}})
        updater = threading.Thread(target=update_after_the_failure)
        updater.start()
        try:
            for name in ('config.json', 'fork.json'):
                (self.home / 'config/illogical-impulse' / name).write_text(json.dumps(merged(OFFLINE_CONFIG, config)))
            self.values = self.run_harness()
        finally:
            done.set()
            updater.join()
            os.environ['PATH'] = path

    def value(self, key):
        return json.loads(self.values[key])

    def test_a_time_is_an_editor_and_a_date_alone_stays_read_only(self):
        # The light is a tile, above the section's rows
        self.assertEqual(self.value('rows'), ['home:light.strip', 'home:input_datetime.wake:row', 'home:input_datetime.trip:row',
                                              'home:input_datetime.day'])
        self.assertEqual(self.value('reads'), [['Wake up', '07:30'], ['Trip', 'Thu, 24/12 08:15'], ['Day', 'Thu, 24/12']])

    def test_steps_and_cancel_call_nothing_and_set_calls_once(self):
        self.assertEqual(self.value('cancelled'), [True, 0])
        self.assertEqual(self.value('after cancel'), [False, 0])
        self.assertEqual(self.value('stepped'), [True, 0])
        # The time sent shows on the row until Home Assistant has it
        self.assertEqual(self.value('set'), [False, 1, ['Wake up', '10:20']])
        set_datetime = [data for service, data in self.fake.called if service == 'input_datetime.set_datetime']
        self.assertEqual(set_datetime, [
            {'time': '10:20:00', 'entity_id': 'input_datetime.wake'},  # 07:30, three hours on and two fives back
            {'date': '2026-12-24', 'time': '23:20:00', 'entity_id': 'input_datetime.trip'},  # 08:15 to :20, nine hours back past 00
            {'time': '07:35:00', 'entity_id': 'input_datetime.wake'}])

    def test_a_failed_calls_error_outlives_the_streams_next_update(self):
        self.assertEqual(self.value('error at update'), 'the server answered 500 | ')

    def test_it_clears_once_its_time_passes_or_a_call_goes_through(self):
        # Set to 3 s, and a coarse timer may fire up to 5 % early
        self.assertGreaterEqual(int(self.values['cleared after']), 2800, self.values)
        self.assertLess(int(self.values['cleared by a call after']), 3000, self.values)


# The tab laid out in a window, where a card is on the screen or scrolled off it
IN_VIEW = HOME[:HOME.index('    property int step: 0')].replace("""    Item {
        width: 460
        height: 900
""", """    FloatingWindow {
        implicitWidth: 460
        implicitHeight: 900
""", 1)
STILLS = IN_VIEW.replace('implicitHeight: 900', 'implicitHeight: 1400') + '''    // A still's state: whether a frame is in, an error, its Image's status and file, and its stand-in's icon showing
    function still(name) {
        const still = harnessRoot.find(content, name);
        if (!still)
            return null;
        const picture = harnessRoot.find(still, "homeStillPicture");
        return { shown: still.shown, failed: still.failed, visible: still.visible, picture: picture.visible && picture.status === Image.Ready,
            path: still.path, frame: still.frame };
    }
    function stills() {
        return harnessRoot.byId(["home:camera.hall:still", "home:camera.porch:still", "home:camera.yard:still", "home:vacuum.mop:map"].map(name => [name, harnessRoot.still(name)]));
    }
    function byId(pairs) {
        const found = {};
        for (const [id, value] of pairs)
            found[id] = value;
        return found;
    }
    function phase(name) {
        console.log("TEST " + name + ": " + JSON.stringify({ at: Date.now(), stills: harnessRoot.stills() }));
    }
    property int at: 0
    property int step: 0
    property int waited: 0
    StepTimer {
        interval: 100
        running: true
        onFired: {
            harnessRoot.waited += interval;
            const since = harnessRoot.waited - harnessRoot.at;
            if (harnessRoot.step === 0 && (HomeAssistant.live || harnessRoot.waited > 10000)) {
                harnessRoot.phase("closed"); // The tab not shown yet: nothing asked
                harnessRoot.at = harnessRoot.waited;
                harnessRoot.step = 1;
            } else if (harnessRoot.step === 1 && since > 1500) {
                LeftSidebar.open("home");
                harnessRoot.phase("opened"); // Shown, its sections folded
                harnessRoot.at = harnessRoot.waited;
                harnessRoot.step = 2;
            } else if (harnessRoot.step === 2 && since > 1500) {
                harnessRoot.phase("unfolding");
                harnessRoot.find(content, "homeFold:Cats").clicked();
                harnessRoot.find(content, "homeFold:Cleaning").clicked();
                harnessRoot.at = harnessRoot.waited;
                harnessRoot.step = 3;
            } else if (harnessRoot.step === 3 && (Object.values(harnessRoot.stills()).every(still => still.picture || still.failed) || since > 10000)) { // Shown and faded in
                harnessRoot.phase("unfolded");
                harnessRoot.find(content, "homeFold:Cats").clicked();
                harnessRoot.find(content, "homeFold:Cleaning").clicked();
                harnessRoot.at = harnessRoot.waited;
                harnessRoot.step = 4;
            } else if (harnessRoot.step === 4 && since > 1500) {
                harnessRoot.phase("folded");
                harnessRoot.find(content, "homeFold:Cats").clicked();
                harnessRoot.at = harnessRoot.waited;
                harnessRoot.step = 5;
            } else if (harnessRoot.step === 5 && (harnessRoot.stills()["home:camera.hall:still"].frame > 1 && harnessRoot.stills()["home:camera.yard:still"].failed || since > 10000)) {
                harnessRoot.phase("reopened"); // Unfolded again, a still in: then the sidebar closes on it
                GlobalStates.sidebarLeftOpen = false;
                harnessRoot.at = harnessRoot.waited;
                harnessRoot.step = 6;
            } else if (harnessRoot.step === 6 && since > 1500) {
                harnessRoot.phase("shut");
                console.log("TEST load ok: true");
                Qt.quit();
            }
        }
    }
}
'''


class HomeStillsTest(Fixture, ShellHarnessTest):
    """A camera's still and a robot's map on the Home tab, against the fake Home Assistant's generated pictures: each
    fetched only while the tab shows it unfolded, read from the runtime folder, and a camera Home Assistant can't
    give a picture of left on its stand-in."""
    SHELL = STILLS
    KEPT_SERVICES = HomeSidebarTest.KEPT_SERVICES + ('HomeAssistant.qml',)
    SECTIONS = [
        {'title': 'Cats', 'primary': ['sensor.visits'], 'entities': ['sensor.visits', 'camera.hall', 'camera.porch', 'camera.yard']},
        {'title': 'Cleaning', 'primary': ['vacuum.mop'], 'entities': [{'entity': 'vacuum.mop', 'map': 'image.robot_map'}, 'sensor.mop_battery']},
    ]

    def run_once(self):
        path = os.environ['PATH']
        os.environ['PATH'] = self.make(TOKEN)
        self.fake.states['camera.porch'] = {'state': 'idle', 'attributes': {'friendly_name': 'Porch'}}  # No picture: it answers 500
        self.fake.states['camera.yard'] = {'state': 'idle', 'attributes': {'friendly_name': 'Yard'}}  # One picture, then none
        once = [png(16, 9, (90, 90, 90))]
        self.fake.stills['camera.yard'] = lambda: once.pop() if once else None
        config = merged(WATCH_ON, {'bar': {'homeAssistant': {'enable': True, 'url': self.fake.url}},
                                   'homeAssistant': {'sections': self.SECTIONS}})
        try:
            for name in ('config.json', 'fork.json'):
                (self.home / 'config/illogical-impulse' / name).write_text(json.dumps(merged(OFFLINE_CONFIG, config)))
            self.values = self.run_harness()
        finally:
            os.environ['PATH'] = path

    def phase(self, name):
        return json.loads(self.values[name])

    def asked(self, start, end):
        """The stills asked of Home Assistant between two phases."""
        return sorted(path for at, path in self.fake.asked if self.phase(start)['at'] <= at < self.phase(end)['at'])

    def test_nothing_is_fetched_while_the_tab_is_closed_or_the_card_folded(self):
        self.assertEqual(self.asked('closed', 'unfolding'), [], self.values)
        self.assertEqual([self.phase('opened')['stills'][name]['visible'] for name in ('home:camera.hall:still', 'home:vacuum.mop:map')],
                         [False, False])

    def test_unfolded_each_still_is_fetched_once_and_folded_no_more(self):
        self.assertEqual(self.asked('unfolding', 'unfolded'), ['/api/camera_proxy/camera.hall', '/api/camera_proxy/camera.porch',
                                                               '/api/camera_proxy/camera.yard', '/api/image_proxy/image.robot_map'])
        # A fetch running as it folds may still land within a second; none starts after
        self.assertEqual(self.asked_after('unfolded', 'folded'), [])

    def asked_after(self, start, end):
        return [path for at, path in self.fake.asked if self.phase(start)['at'] + 1000 <= at < self.phase(end)['at']]

    def test_unfolded_again_it_fetches_and_once_the_sidebar_closes_no_more(self):
        self.assertIn('/api/camera_proxy/camera.hall', self.asked('folded', 'reopened'))
        self.assertEqual([path for at, path in self.fake.asked if at >= self.phase('reopened')['at'] + 1000], [])

    def test_a_configured_cameras_still_and_the_map_show_from_the_runtime_folder(self):
        camera = self.phase('unfolded')['stills']['home:camera.hall:still']
        self.assertEqual((camera['shown'], camera['failed'], camera['picture']), (True, False, True), camera)
        self.assertTrue(camera['path'].endswith('/ii-home-stills/camera.hall.png'), camera)
        self.assertTrue(camera['path'].startswith(os.environ['XDG_RUNTIME_DIR'] + '/'), camera)
        robot_map = self.phase('unfolded')['stills']['home:vacuum.mop:map']
        self.assertEqual((robot_map['shown'], robot_map['picture']), (True, True), robot_map)

    def test_a_camera_with_no_live_plays_no_video(self):
        self.assertNotIn('camera/stream', [message['type'] for message in self.fake.received])

    def test_a_still_home_assistant_cant_give_leaves_the_stand_in(self):
        porch = self.phase('unfolded')['stills']['home:camera.porch:still']
        self.assertEqual((porch['failed'], porch['shown'], porch['picture'], porch['visible']), (True, False, False, True), porch)

    def test_with_no_live_the_last_still_goes_as_the_next_one_fails(self):
        self.assertEqual([(yard['shown'], yard['failed']) for yard in (self.phase(name)['stills']['home:camera.yard:still'] for name in ('unfolded', 'reopened'))],
                         [(True, False), (False, True)])


LIVE = """//@ pragma Env QT_FFMPEG_DECODING_HW_DEVICE_TYPES=
//@ pragma Env QT_FFMPEG_ENCODING_HW_DEVICE_TYPES=
""" + IN_VIEW.replace("import Quickshell\n", "import Quickshell\nimport Quickshell.Io\n", 1) + """    property var still: null // Looked for once the tab is made, as a binding would look again for every item made
    property var page: null
    property var loader: null
    readonly property var live: harnessRoot.loader?.item ?? null
    property int pictures: 0
    property int asleep: 0 // The steps' own count of 100 ms ticks since the last
    Connections {
        target: harnessRoot.live?.children[0]?.item ?? null
        function onFramed() { harnessRoot.pictures++; }
    }
    property var fetcher: null // The still's helper: how often it was started since the last phase, and how many of those ended
    property int asks: 0
    property int answers: 0
    Connections {
        target: harnessRoot.fetcher
        function onRunningChanged() {
            if (harnessRoot.fetcher.running)
                harnessRoot.asks++;
            else if (harnessRoot.asks > 0)
                harnessRoot.answers++;
        }
    }
    function picture() { return harnessRoot.find(harnessRoot.still, "homeStillPicture"); }
    function pictured() {
        const picture = harnessRoot.picture();
        return picture.visible && picture.status === Image.Ready;
    }
    function look() {
        harnessRoot.still = harnessRoot.find(content, "home:camera.hall:still");
        harnessRoot.page = harnessRoot.find(content, "homePage");
        harnessRoot.loader = harnessRoot.find(content, "homeStillLive");
        harnessRoot.fetcher = Array.from(harnessRoot.still?.resources ?? []).find(part => part.command !== undefined) ?? null;
        return harnessRoot.still !== null;
    }
    FileView { // When the test's last whole look at the processes began and ended (HomeLive.run_once)
        id: lastLook
        path: Quickshell.env("HOME") + "/looked"
        blockAllReads: true
        printErrors: false
    }
    // That many ticks, and a whole look at the processes from `after` ms past the last phase on: one on a loaded core can
    // take longer than what is left of the ticks. Whether the video is made is still read as the ticks end
    property var madeThen: null
    function looked(ticks, after) {
        return () => {
            if (harnessRoot.asleep < ticks)
                return false;
            harnessRoot.madeThen = harnessRoot.madeThen ?? harnessRoot.live !== null;
            lastLook.reload();
            const [began, ended] = lastLook.text().split(" ").map(Number);
            return began >= harnessRoot.phaseAt + after && ended < Date.now();
        };
    }
    property real phaseAt: 0
    function phase(name) {
        harnessRoot.phaseAt = Date.now();
        console.log("TEST " + name + ": " + JSON.stringify({ at: harnessRoot.phaseAt, made: harnessRoot.madeThen ?? harnessRoot.live !== null, playing: harnessRoot.still.playing,
            still: harnessRoot.pictured(), failed: harnessRoot.still.failed, pictures: harnessRoot.pictures, asks: harnessRoot.asks,
            decoder: HomeAssistant.cameraDecoder, error: harnessRoot.waitedOut }));
        harnessRoot.madeThen = null;
        harnessRoot.pictures = harnessRoot.asks = harnessRoot.answers = 0;
    }
    function fold() { harnessRoot.find(content, "homeFold:Cats").clicked(); }
    function playing() { return harnessRoot.still.playing; }
    function scroll(y) { harnessRoot.page.contentY = y; }
    // Each: what it waits for (10 s at most) or for how many ticks, then what it logs and does
    readonly property var steps: [
        [() => HomeAssistant.live && harnessRoot.look(), "closed", () => LeftSidebar.open("home")],
        [harnessRoot.looked(12, 0), "folded at first", () => { harnessRoot.still.interval = 400; harnessRoot.fold(); }],
        [() => harnessRoot.pictured() && harnessRoot.live, "waiting", () => { harnessRoot.live.stallAfter = 1500; harnessRoot.live.retryDelay = 60000; }],
        [() => harnessRoot.playing() && harnessRoot.picture().status !== Image.Loading, "first picture", () => {}], // A new still replacing the last
        [12, "playing", () => {}],
        [() => !harnessRoot.playing(), "stalled", () => {}],
        [() => harnessRoot.asleep >= 12 && harnessRoot.answers >= 2, "back to the still", // A loaded core takes 1.2 s over one,
            () => harnessRoot.live.retryDelay = harnessRoot.live.minRetryDelay], // and only now is the video asked for again
        [playing, "again", () => {}],
        [harnessRoot.looked(10, 0), "folding", fold],
        [harnessRoot.looked(12, 900), "folded", fold],
        [playing, "in view", () => harnessRoot.scroll(harnessRoot.page.contentHeight - harnessRoot.page.height)],
        [harnessRoot.looked(12, 900), "scrolled off", () => harnessRoot.scroll(0)],
        [playing, "unfolded", () => GlobalStates.sidebarLeftOpen = false],
        [harnessRoot.looked(12, 900), "shut", () => LeftSidebar.open("home")],
        [playing, "open", () => LeftSidebar.open("read")],
        [harnessRoot.looked(12, 900), "on another tab", () => LeftSidebar.open("home")],
        [playing, "on the tab", () => GlobalStates.screenLocked = true],
        [harnessRoot.looked(12, 900), "locked", () => GlobalStates.screenLocked = false],
        [playing, "unlocked", () => { for (let i = 0; i < 9; i++) harnessRoot.fold(); }], // Folded in the end
        [5, "", fold], [2, "", fold], [4, "", fold], [1, "the last fold", fold],
        [harnessRoot.looked(20, 1800), "after a quick run of folds", fold],
        [playing, "at the end", () => { console.log("TEST load ok: true"); Qt.quit(); }]
    ]
    property int step: 0
    property bool waitedOut: false
    StepTimer {
        interval: 100
        running: true
        onFired: {
            const [wait, name, act] = harnessRoot.steps[harnessRoot.step] ?? [1e9];
            harnessRoot.asleep++;
            harnessRoot.waitedOut = typeof wait === "function" && harnessRoot.asleep > 100;
            if (typeof wait === "function" ? !wait() && !harnessRoot.waitedOut : harnessRoot.asleep < wait)
                return;
            if (name)
                harnessRoot.phase(name);
            harnessRoot.asleep = 0;
            harnessRoot.step++;
            act();
        }
    }
}
"""


class HomeLive(Fixture, ShellHarnessTest):
    """A camera's live video over its still on the Home tab, from the fake Home Assistant's generated one. Beside it is a
    camera with no live, whose still takes three seconds to come."""
    SHELL = LIVE
    KEPT_SERVICES = HomeSidebarTest.KEPT_SERVICES + ('HomeAssistant.qml',)
    SECTIONS = [{'title': 'Cats', 'primary': ['sensor.visits'], 'entities': ['sensor.visits', {'entity': 'camera.hall', 'live': 'camera.hall_clear'}, 'camera.porch']},
                {'title': 'More', 'entities': [f'sensor.more_{number}' for number in range(24)]}]  # Enough to scroll the camera off

    PLAN = (3, None)
    EXTRA = {}

    def run_once(self):
        path = os.environ['PATH']
        os.environ['PATH'] = self.make(TOKEN)
        self.fake.states.update({f'sensor.more_{number}': {'state': '1', 'attributes': {}} for number in range(24)})
        # The first time it's asked for, it goes quiet after three seconds, and its still can't be had until it's asked for again
        self.camera = camera = self.fake.cameras['camera.hall_clear'] = FakeCamera(plan=self.PLAN, delay=1)
        still = self.fake.stills['camera.hall']
        self.fake.stills['camera.hall'] = lambda: None if camera.opened == 1 and camera.ready() >= 3 else still
        self.fake.states['camera.porch'] = {'state': 'idle', 'attributes': {'friendly_name': 'Porch'}}
        self.fake.stills['camera.porch'] = lambda: time.sleep(3) or png(16, 9, (90, 90, 90))
        config = merged(WATCH_ON, dict(self.EXTRA, bar={'homeAssistant': {'enable': True, 'url': self.fake.url}}, homeAssistant={'sections': self.SECTIONS}))
        # (from and until when it looked, in ms since the epoch, the helpers and decoders running, the stills' too), ten times a
        # second. Both times, as a look on a loaded core lasts into the next step and finds what that one started
        self.seen, over = [], threading.Event()

        def watch():
            while not over.wait(0.1):
                start = time.time() * 1000
                lines = self.running()
                self.seen.append((start, time.time() * 1000, lines))
                (self.home / 'looked.part').write_text(f'{start} {self.seen[-1][1]}')
                (self.home / 'looked.part').rename(self.home / 'looked')
        watcher = threading.Thread(target=watch)
        try:
            for name in ('config.json', 'fork.json'):
                (self.home / 'config/illogical-impulse' / name).write_text(json.dumps(merged(OFFLINE_CONFIG, config)))
            watcher.start()
            self.values = self.run_harness()
        finally:
            over.set()
            watcher.join()
            os.environ['PATH'] = path
        time.sleep(1)
        self.left = self.running()  # Once the shell itself has gone, a video playing

    def running(self):
        """The helpers and decoders this test's shell started, by their command lines."""
        found = []
        for process in Path('/proc').iterdir():
            try:
                if process.name.isdigit() and str(self.home).encode() in (process / 'environ').read_bytes():
                    line = (process / 'cmdline').read_bytes().decode(errors='replace')
                    if 'ha-live' in line or 'ha-still' in line or line.startswith('ffmpeg'):
                        found.append(line)
            except OSError:
                pass
        return found

    def phase(self, name):
        found = json.loads(self.values[name])
        self.assertFalse(found['error'], f'{name}: waited for in vain')
        return found

    def asked(self, start, end):
        """How often the live camera's still was asked for from one phase until the next."""
        return len([path for at, path in self.fake.asked if path.endswith('/camera.hall')
                    and self.phase(start)['at'] <= at < self.phase(end)['at']])

    def ran(self, start, end, after=0):
        """What ran from AFTER ms past one phase until the next, by each whole look in between: at least one."""
        looks = [lines for since, until, lines in self.seen if self.phase(start)['at'] + after <= since and until < self.phase(end)['at']]
        self.assertTrue(looks, f'nobody looked between {start} and {end}')
        return [line for lines in looks for line in lines]


class HomeLiveTest(HomeLive):
    """It plays while the card is on the screen and leaves nothing running otherwise, and its still stands in until the
    first picture and whenever the video stops."""

    def test_the_still_stands_in_until_the_first_picture(self):
        waiting = self.phase('waiting')
        self.assertEqual((waiting['made'], waiting['still'], waiting['playing']), (True, True, False))
        first = self.phase('first picture')
        self.assertEqual((first['still'], first['playing']), (True, True))

    def test_it_plays_at_the_cameras_own_rate_and_the_still_is_left_alone(self):
        self.assertGreaterEqual(self.phase('playing')['pictures'], 18)  # In over a second of 20 a second
        self.assertEqual(self.phase('playing')['asks'], 0)

    def test_a_video_that_stops_gives_the_last_still_back_and_comes_back_itself(self):
        back = self.phase('back to the still')
        self.assertEqual((back['playing'], back['still'], back['failed']), (False, True, True))  # No new one can be had
        self.assertGreaterEqual(self.asked('stalled', 'back to the still'), 2)
        again = self.phase('again')
        self.assertEqual((again['playing'], again['decoder']), (True, 0))  # The network's fault, not the decoder's

    def test_nothing_runs_unless_the_card_is_on_the_screen(self):
        self.assertEqual(self.ran('closed', 'folded at first'), [])
        for off, until in (('folding', 'folded'), ('in view', 'scrolled off'), ('unfolded', 'shut'), ('open', 'on another tab'), ('on the tab', 'locked')):
            with self.subTest(until):
                self.assertFalse(self.phase(until)['made'])
                self.assertEqual(self.ran(off, until, after=900), [])
        self.assertFalse(self.phase('after a quick run of folds')['made'])
        self.assertEqual(self.ran('the last fold', 'after a quick run of folds', after=1800), [])
        self.assertEqual(self.left, [])

    def test_one_helper_and_one_decoder_run_and_say_no_token(self):
        self.assertEqual(max(len([line for line in lines if 'ha-still' not in line]) for since, until, lines in self.seen
                             if self.phase('again')['at'] < since and until < self.phase('folding')['at']), 2)
        for text in (self.last_output, *(line for *_, lines in self.seen for line in lines)):
            self.assertNotIn(TOKEN, text)
            self.assertNotIn(self.camera.TOKEN, text)


class HomeLiveDecoderTest(HomeLive):
    """A camera's live video whose first decoder ends after one picture."""
    SHELL = LIVE[:LIVE.index('    readonly property var steps: [')] + """    readonly property var steps: [
        [() => HomeAssistant.live && harnessRoot.look(), "closed", () => LeftSidebar.open("home")],
        [harnessRoot.looked(12, 0), "folded at first", fold],
        [playing, "one picture", () => {}],
        [() => !harnessRoot.playing(), "ended", () => {}],
        [playing, "the next decoder", () => {}],
        [20, "playing", fold],
        [12, "folded", fold],
        [playing, "at the end", () => { console.log("TEST load ok: true"); Qt.quit(); }]
    ]
""" + LIVE[LIVE.index('    property int step: 0'):]
    PLAN = (None,)

    def run_once(self):
        script = self.config / 'scripts/homeserver/homeserver.py'
        code, main, end = script.read_text().partition("if __name__ == '__main__':")
        script.write_text(code + """video_decoders = lambda width: [('vaapi', [], f'trim=end_frame=1,scale={width}:-2'), ('software', [], f'scale={width}:-2')]
""" + main + end)
        super().run_once()

    def test_the_next_try_takes_the_next_decoder_and_keeps_to_it(self):
        self.assertEqual([self.phase(name)['decoder'] for name in ('one picture', 'the next decoder', 'at the end')], [0, 1, 1])
        self.assertGreaterEqual(self.phase('playing')['pictures'], 30)
        self.assertIn("No graphics card decodes the camera's video", self.last_output)



class HomeLiveMovedTest(HomeLive):
    """The cameras' section under another, which moves it as it opens and folds, and under rows that go and come back, at
    once with Reduce motion: nobody scrolls."""
    SHELL = LIVE[:LIVE.index('    readonly property var steps: [')].replace('import QtQuick\n', 'import QtQuick\nimport QtQuick.Layouts\n', 1) + """    function above() { harnessRoot.find(content, "homeFold:Above").clicked(); }
    readonly property var steps: [
        [() => HomeAssistant.live && harnessRoot.look(), "closed", () => LeftSidebar.open("home")],
        [harnessRoot.looked(12, 0), "folded at first", () => { harnessRoot.above(); harnessRoot.fold(); }],
        [harnessRoot.looked(12, 900), "under them all", above],
        [playing, "in view", above],
        [harnessRoot.looked(12, 900), "pushed off", above],
        [playing, "back in view", () => harnessRoot.page.Layout.maximumHeight = 60],
        [harnessRoot.looked(12, 900), "on a page too low", () => harnessRoot.page.Layout.maximumHeight = Infinity],
        [playing, "at the end", () => { console.log("TEST load ok: true"); Qt.quit(); }]
    ]
""" + LIVE[LIVE.index('    property int step: 0'):]
    SECTIONS = [{'title': 'Above', 'primary': ['sensor.more_0'], 'entities': [f'sensor.more_{number}' for number in range(24)]}, HomeLive.SECTIONS[0]]
    EXTRA = {'appearance': {'reducedMotion': True}}
    PLAN = (None,)

    def test_nothing_runs_once_the_layout_takes_the_card_off_the_screen(self):
        for off, until in (('folded at first', 'under them all'), ('in view', 'pushed off'), ('back in view', 'on a page too low')):
            with self.subTest(until):
                self.assertFalse(self.phase(until)['made'])
                self.assertEqual(self.ran(off, until, after=900), [])

    def test_both_cameras_go_on_once_the_layout_brings_the_card_back(self):
        for off, back in (('under them all', 'in view'), ('pushed off', 'back in view'), ('on a page too low', 'at the end')):
            with self.subTest(back):
                self.assertTrue(self.phase(back)['playing'])
                self.assertIn('/api/camera_proxy/camera.porch', [path for at, path in self.fake.asked if self.phase(off)['at'] <= at < self.phase(back)['at']])


if __name__ == '__main__':
    unittest.main()
