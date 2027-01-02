#!/usr/bin/env python3
"""The top bar's grouping in isolated, offscreen Quickshell (tests/shell_harness.py): the whole bar (CalmBar)
on a 2560 and a 1920 px screen. At the left the workspaces, then what opens the left sidebar (reading, watching, the
music, the photos, the documents and the home, in the tab strip's order) and the homeserver, a group each; the island on the screen's centre, here the day's next item; at the
right GitHub (one pill, while pull requests are open), the apps (their tray icons, the capture pill, a click for an area
and its card for the rest, the vault and the Actions menu), the day (the date and time, then the weather), and the
system in the corner: the updates while any wait, then end-4's indicators, a press on them opening the right sidebar.
The updates and the tray's icons come and go without moving what is after them. The Actions menu holds the tools and
the load, and no capture, light or tray app; and no two of its groups overlap.
Run with: python3 tests/run.py bar_regroup
"""
import json
import os
import shutil
import unittest
from unittest import mock

from bar_fakes import RESOURCE_USAGE, private_bus
from shell_harness import ShellHarnessTest, SOURCE, merged

HARNESS = '''//@ pragma UseQApplication
//@ pragma Env QT_QUICK_CONTROLS_STYLE=Basic
import qs
import qs.services
import qs.modules.common
import qs.modules.common.functions
import qs.modules.ii.bar
import QtQuick
import QtTest
import Quickshell

ShellRoot {
    id: harnessRoot
    TestCase {
        id: pointer
        name: "pointer"
        when: false
    }
    FloatingWindow {
        implicitWidth: %(width)d
        implicitHeight: Appearance.sizes.barHeight
        CalmBar {
            id: bar
            width: %(width)d
            height: Appearance.sizes.barHeight
        }
    }
    readonly property var pills: ["GithubBar", "UpdatesBar", "LiveIsland", "Workspaces", "WatchingBar", "ReadingBar", "ClockWidget", "MusicBar", "PhotosBar", "DocumentsBar", "WeatherBar",
        "BitwardenBar", "HomeserverBar", "HomeBar", "CaptureBar", "ActionsBar"]
    function typeName(item) {
        return String(item).split(/_QML|\\(/)[0];
    }
    function shown(item) {
        return item.visible && item.width > 0 && item.height > 0;
    }
    // What the bar shows, not counting what is in a popup (its own window, on the desktop).
    function walk(item, found) {
        for (const child of item.children) {
            if (child.hoverTarget !== undefined || !harnessRoot.shown(child))
                continue;
            const name = harnessRoot.typeName(child);
            if (harnessRoot.pills.includes(name))
                found.pills.push(name === "ClockWidget" && child.showDate ? "ClockWidget+date" : name);
            if (name === "ClockWidget") {
                const at = child.mapToItem(bar, 0, 0);
                found.clock = at.x + child.timeCenterX; // Where its time's middle is
            }
            if (name === "BarGroup") {
                const at = child.mapToItem(bar, 0, 0);
                found.groups.push([Math.round(at.x), Math.round(at.x + child.width)]);
            }
            if (name === "StatusPill" || name === "CaptureBar" || name === "BitwardenBar") { // What stays where it is
                const at = child.mapToItem(bar, 0, 0);
                found[name] = [Math.round(at.x), Math.round(at.x + child.width)];
            }
            if (name === "LiveIsland") {
                const at = child.mapToItem(bar, 0, 0);
                found.island = at.x + child.width / 2;
            }
            if (name === "ActionsBar")
                found.actions = harnessRoot.actions(child, [], "action:");
            if (name === "CaptureBar") {
                found.capture = harnessRoot.actions(child, [], "capture:");
                Capture.recording = true;
                found.recordingCapture = harnessRoot.actions(child, [], "capture:");
                found.recordingIcon = child.children.find(c => harnessRoot.typeName(c) === "RowIcon").icon;
                Capture.recording = false;
            }
            if (name === "SysTray") { // The apps' icons, wherever they sit
                const at = child.mapToItem(bar, 0, 0);
                found.tray = [Math.round(at.x), Math.round(at.x + child.width)];
            }
            harnessRoot.walk(child, found);
        }
        return found;
    }
    function actions(item, found, prefix) {
        for (const child of item.children) {
            if (child.objectName.startsWith(prefix) && child.visible)
                found.push(child.objectName.slice(prefix.length));
            harnessRoot.actions(child, found, prefix);
        }
        return found;
    }
    // Each group on the bar at rest: its background's height, and for each pill in it, its icons,
    // rings and texts left to right, in the bar's coordinates. An icon's middle is where a Material
    // Symbol draws it, half its size above its baseline; a text's is its capitals' (AlignUtils).
    function metrics(item, groups) {
        for (const child of item.children) {
            if (child.hoverTarget !== undefined || !harnessRoot.shown(child))
                continue;
            if (harnessRoot.typeName(child) === "BarGroup") {
                const background = child.children[0];
                const pills = [];
                for (const pill of child.items) {
                    const shownPill = pill.item !== undefined && pill.item !== null && pill.sourceComponent !== undefined ? pill.item : pill;
                    if (shownPill && harnessRoot.shown(pill)) {
                        const at = shownPill.mapToItem(bar, 0, 0);
                        pills.push({ type: harnessRoot.typeName(shownPill), x: at.x, right: at.x + shownPill.width, parts: harnessRoot.parts(shownPill, []) });
                    }
                }
                groups.push({ height: background.height, pills: pills });
                continue;
            }
            harnessRoot.metrics(child, groups);
        }
        return groups;
    }
    function parts(item, found) {
        for (const child of item.children) {
            if (child.hoverTarget !== undefined || !child.visible || child.width <= 0 || child.shown === false) // A resource slid away
                continue;
            const name = harnessRoot.typeName(child);
            const at = child.mapToItem(bar, 0, 0);
            if (child.objectName === "island:pager") { // The island's page dots, a step apart from the page (DESIGN.md), not a figure's dot
                found.push({ kind: "pager", x: at.x, right: at.x + child.width, middle: at.y + child.height / 2, size: child.height });
                continue;
            }
            if (name === "QQuickRectangle" && child.width <= 10 && child.radius >= child.width / 2) { // A status dot, unless it's clear
                if (child.color.a > 0)
                    found.push({ kind: "dot", x: at.x, right: at.x + child.width, middle: at.y + child.height / 2, size: child.width });
                continue;
            }
            if (name === "ClippedFilledCircularProgress") {
                found.push({ kind: "ring", x: at.x, right: at.x + child.width, middle: at.y + child.height / 2, size: child.implicitSize });
                continue;
            }
            if (name === "RowIcon") { // Its box, and where its glyph or mark is drawn in it
                const glyph = harnessRoot.glyph(child);
                const middle = glyph.iconSize !== undefined ? glyph.mapToItem(bar, 0, glyph.baselineOffset).y - glyph.iconSize / 2
                    : glyph.mapToItem(bar, 0, glyph.height / 2).y;
                found.push({ kind: "icon", name: child.mark || child.icon, x: at.x, right: at.x + child.width, middle: middle, size: child.size,
                    font: child.mark ? "mark" : String(glyph.fontInfo.family) });
                continue;
            }
            if (child.iconSize !== undefined && child.text !== undefined) {
                found.push({ kind: "icon", name: child.text, objectName: child.objectName, x: at.x, right: at.x + child.width,
                    middle: at.y + child.baselineOffset - child.iconSize / 2, size: child.iconSize, font: String(child.fontInfo.family) });
                continue;
            }
            // A text, or a figure's room kept empty (a CounterText with its room and nothing to show: Today's time once the day is done)
            if (child.font !== undefined && typeof child.text === "string" && (child.text.length > 0 || (child.room ?? "").length > 0) && child.contentWidth !== undefined) {
                const spare = child.width - child.contentWidth;
                const left = at.x + (child.horizontalAlignment === Text.AlignHCenter ? spare / 2 : child.horizontalAlignment === Text.AlignRight ? spare : 0);
                found.push({ kind: "text", text: child.text, x: left, right: left + child.contentWidth, size: child.font.pixelSize, truncated: !!child.truncated,
                    room: Math.max(0, spare), // A figure's steady room past its digits (CounterText)
                    reservedFormat: child.room ?? "",
                    font: String(child.fontInfo.family),
                    baseline: at.y + child.baselineOffset, middle: AlignUtils.capMiddle(child, bar) });
                continue;
            }
            harnessRoot.parts(child, found);
        }
        return found.sort((a, b) => a.x - b.x);
    }
    // The deepest shown glyph (a MaterialSymbol) or picture in a RowIcon.
    function glyph(item) {
        for (const child of item.children) {
            if (!child.visible)
                continue;
            if (child.iconSize !== undefined || child.sourceSize !== undefined)
                return child;
            const inner = harnessRoot.glyph(child);
            if (inner)
                return inner;
        }
        return null;
    }
    function find(item, name) {
        for (const child of item.children) {
            const found = harnessRoot.typeName(child) === name ? child : harnessRoot.find(child, name);
            if (found)
                return found;
        }
        return null;
    }
    // Three stages, each on from the last: the readings, the bar at rest, the bar with its alerts. A stage ends once
    // the bar's measures read the same twice, 250 ms apart, no sooner than its own wait and at most ten seconds in: a
    // group fades in and a pill's width eases, and on a loaded machine (CI's two cores) a read at a fixed time came
    // before the Updates pill had shown.
    property int stage: 0
    property int ticks: 0
    property string last: ""
    function settled(least) {
        const seen = JSON.stringify(harnessRoot.metrics(bar, []));
        const same = seen === harnessRoot.last;
        harnessRoot.last = seen;
        if (!(++harnessRoot.ticks >= least && same) && harnessRoot.ticks < 40)
            return false;
        harnessRoot.ticks = 0;
        harnessRoot.last = "";
        harnessRoot.stage++;
        return true;
    }
    StepTimer {
        interval: 250
        running: Config.ready
        onFired: {
            if (harnessRoot.stage === 0 && harnessRoot.settled(10)) {
                // Readings for every pill, set just before it's measured so no service's own refresh undoes them.
                Homeserver.statusLoad.succeed({ monitors: [] });
                HomeAssistant.load.succeed({ "sensor.visits": { "state": "8", "unit": "", "name": "" }, "light.strip": { "state": "off", "unit": "", "name": "" } });
                Vikunja.list = [{ "content": "Late", "done": false, "dueAt": 0, "projectId": 1, "status": "todo" },
                    { "content": "Open", "done": false, "dueAt": null, "projectId": 1, "status": "todo" }];
                SystemUpdates.pacman.succeed([]);
                // Two pull requests of the user's open, their checks passing: the GitHub pill shows throughout
                Github.own.succeed([1, 2].map(number => ({ number, title: "PR " + number, repo: "user/dots", author: "user",
                    url: "https://example.com/" + number, updatedAt: new Date().toISOString(), checkStatus: "SUCCESS", isDraft: false })));
            } else if (harnessRoot.stage === 1 && harnessRoot.settled(6)) {
                // At rest, then with CPU past its warning and three updates waiting, so every pill is measured.
                console.log("TEST bar: " + JSON.stringify(harnessRoot.walk(bar, { pills: [], groups: [], actions: null, tray: null })));
                const status = harnessRoot.find(bar, "StatusPill").children[0];
                // The pointer on the empty bar, in the widest stretch between two groups of its right half, then on the
                // pill: the pill's fill at each, and what a press on the empty bar does
                const groups = Array.from(bar.children).filter(child => harnessRoot.typeName(child) === "BarGroup" && child.visible)
                    .sort((a, b) => a.x - b.x).filter(group => group.x + group.width > bar.width / 2);
                const widest = groups.slice(1).map((group, i) => [groups[i].x + groups[i].width, group.x]).sort((a, b) => (b[1] - b[0]) - (a[1] - a[0]))[0];
                const empty = [bar, (widest[0] + widest[1]) / 2, bar.height / 2];
                pointer.mouseMove(...empty);
                const lit = { empty: status.buttonColor.a };
                pointer.mouseClick(...empty);
                lit.emptyOpens = GlobalStates.sidebarRightOpen;
                pointer.mouseClick(...empty);
                pointer.mouseMove(status, status.width / 2, status.height / 2);
                lit.onPill = status.buttonColor.a;
                console.log("TEST status lit: " + JSON.stringify(lit));
                // A press on the status pill, in the corner, opens the right sidebar, and a second closes it
                const opened = [GlobalStates.sidebarRightOpen];
                pointer.mouseClick(status, status.width / 2, status.height / 2);
                opened.push(GlobalStates.sidebarRightOpen);
                pointer.mouseClick(status, status.width / 2, status.height / 2);
                opened.push(GlobalStates.sidebarRightOpen);
                console.log("TEST status opens: " + JSON.stringify(opened));
                Config.options.bar.resources.cpuWarningThreshold = 0;
                SystemUpdates.pacman.succeed(["linux", "mesa", "qt6-base"].map(name => ({ "name": name, "oldVer": "1", "newVer": "2" })));
            } else if (harnessRoot.stage === 2 && harnessRoot.settled(6)) {
                console.log("TEST hot: " + JSON.stringify(harnessRoot.walk(bar, { pills: [], groups: [], actions: null, tray: null })));
                console.log("TEST metrics: " + JSON.stringify(harnessRoot.metrics(bar, [])));
                console.log("TEST tabs: " + JSON.stringify(LeftSidebar.allTabs));
                console.log("TEST load ok: true");
                Qt.quit();
            }
        }
    }
}
'''

AT_REST = ['Workspaces', 'ClockWidget+date', 'WeatherBar', 'HomeserverBar', 'WatchingBar', 'ReadingBar', 'MusicBar', 'PhotosBar', 'DocumentsBar', 'HomeBar', 'BitwardenBar',
           'LiveIsland', 'CaptureBar', 'GithubBar']
# The pill that opens each of the left sidebar's tabs
TAB_PILLS = {'read': 'ReadingBar', 'watch': 'WatchingBar', 'music': 'MusicBar', 'photos': 'PhotosBar', 'documents': 'DocumentsBar', 'home': 'HomeBar'}


class BarRegroupTest(ShellHarnessTest):
    WIDTH = None
    # The updates' own check off: it reads this machine's pacman. The harness says what's waiting.
    CONFIG = {'updates': {'enableCheck': False}, 'library': {'kavitaUrl': 'http://127.0.0.1:9', 'photos': True, 'immichUrl': 'http://127.0.0.1:9',
                                                   'documents': True, 'paperlessUrl': 'http://127.0.0.1:9'},
              'bar': {'weather': {'enable': True}, 'updates': {'enable': True}, 'github': {'enable': True},
                      'resources': {'cpuWarningThreshold': 101, 'memoryWarningThreshold': 101, 'swapWarningThreshold': 101},
                      'bitwarden': {'enable': True}, 'jellyfin': {'enable': True}, 'homeserver': {'enable': True},
                      'homeAssistant': {'enable': True, 'url': 'http://127.0.0.1:9'},
                      'utilButtons': {'showScreenSnip': True, 'showScreenRecord': True, 'showColorPicker': False,
                                      'showKeyboardToggle': False, 'showDarkModeToggle': False, 'showMicToggle': False}}}

    @classmethod
    def setUpClass(cls):
        if cls.WIDTH is None:
            raise unittest.SkipTest('a width is set by the subclasses')
        cls.SCREEN_WIDTH = cls.WIDTH
        cls.SHELL = HARNESS % {'width': cls.WIDTH}
        super().setUpClass()

    # The bar reaches for nearly every service, so they stay real, but for the ones that would take
    # something from the running shell (its notification server) or need the desktop.
    def install_services(self):
        super().install_services()
        services = self.config / 'services'
        shutil.copytree(SOURCE / 'services', services, dirs_exist_ok=True,
                        ignore=shutil.ignore_patterns('IdleInhibit.qml', 'KeyringStorage.qml', 'Translation.qml'))
        (services / 'ResourceUsage.qml').write_text(RESOURCE_USAGE)  # The island's figures, the same at each read
        self.install_agenda()
        (services / 'Notifications.qml').write_text('pragma Singleton\nimport QtQuick\nimport Quickshell\nSingleton {\n'
                                                     '    property bool silent: false\n    property int unread: 3\n'
                                                     '    property list<var> list: []\n'
                                                     '    function timeoutAll() {}\n    function markAllRead() {}\n}\n')

    # There is no Hyprland offscreen to answer hyprctl, so its services read nothing.
    def assert_no_qml_errors(self, output):
        super().assert_no_qml_errors('\n'.join(line for line in output.splitlines()
                                               if not ('JSON.parse' in line and '@services/Hyprland' in line)))

    # The day's next item, which the island shows: the only live thing here, as no player can reach the shell.
    NEXT_TITLE = "Cats' meal \u00b7 20 g"

    def install_agenda(self):
        (self.config / 'services' / 'Agenda.qml').write_text(
            'pragma Singleton\nimport QtQuick\nimport Quickshell\nimport qs.modules.common\nSingleton {\n'
            '    readonly property var entries: [next]\n'
            '    readonly property LoadState load: LoadState { Component.onCompleted: succeed([], Date.now()) }\n'  # The day, answered
            '    readonly property bool retrying: false\n'
            '    readonly property var overdue: []\n    readonly property var asked: [{}]\n    readonly property LoadState otherLoad: load\n'
            '    function entriesOn(day) { return []; }\n    function retry() {}\n    function refresh() {}\n'
            '    readonly property var next: ({ kind: "meal", at: Date.now() + 1200000, timed: true, title: "%s",'
            ' icon: "restaurant", overdue: false, status: "pending", label: "18:00" })\n}\n' % self.NEXT_TITLE)

    def run_once(self):
        # A session bus of the test's own, with no player on it: whatever this machine plays stays out of the island
        if shutil.which('dbus-daemon'):
            bus, address = private_bus(self.scratch)
            self.addCleanup(bus.kill)
            self.enterContext(mock.patch.dict(os.environ, {'DBUS_SESSION_BUS_ADDRESS': address}))
        self.stub_bar_popups(up=False)
        values = self.run_harness()
        self.bar = json.loads(values['bar'])
        self.hot = json.loads(values['hot'])
        self.metrics = json.loads(values['metrics'])
        self.tabs = json.loads(values['tabs'])
        self.status_opens = json.loads(values['status opens'])
        self.status_lit = json.loads(values['status lit'])


def steady_room(part):
    """Exclude the explicit cap's reserved space, or a figure's whole room while it's kept empty; ordinary figures
    still only get their digit spread."""
    if part.get('reservedFormat') in ('99+', '100', '1000+') or (part.get('reservedFormat') and not part.get('text')):
        return part['room']
    return min(part.get('room', 0), 3 * sum(ch.isdigit() for ch in part.get('text', '')))


class PillMetrics:
    """Every pill on the bar at rest, measured (the harness's metrics): one height, one gap from an icon to
    its figure and between the pairs in a pill, one gap between pills (past any explicitly reserved
    count cap or the digits' own width difference), one icon size, and every text on
    one baseline with its icon centred on its capitals. The status pill (wifi, bluetooth: end-4's
    indicators) keeps its own spacing and size."""
    OWN_METRICS = ('RippleButton', 'StatusPill')

    def pills(self):
        return [pill for group in self.metrics for pill in group['pills'] if pill['type'] not in self.OWN_METRICS]

    def test_groups_are_one_height(self):
        self.assertEqual({group['height'] for group in self.metrics}, {32})

    def test_one_gap_from_an_icon_to_its_figure_and_between_pairs(self):
        for pill in self.pills():
            for a, b in zip(pill['parts'], pill['parts'][1:]):
                gap = b['x'] - a['right'] - steady_room(a)
                with self.subTest(pill=pill['type'], between=(a.get('name') or a.get('text'), b.get('name') or b.get('text'))):
                    if a['kind'] != 'text' and b['kind'] == 'text' or a['kind'] == b['kind'] == 'text' or b['kind'] == 'dot':
                        self.assertAlmostEqual(gap, 4, delta=1)  # Icon to figure (a dot is the server's figure)
                    else:
                        self.assertAlmostEqual(gap, 8, delta=1)  # One pair to the next, in one pill

    def test_one_gap_between_pills(self):
        for group in self.metrics:
            pills = [pill for pill in group['pills'] if pill['parts']]
            for a, b in zip(pills, pills[1:]):
                if a['type'] in self.OWN_METRICS or b['type'] in self.OWN_METRICS:
                    continue
                with self.subTest(between=(a['type'], b['type'])):
                    last = a['parts'][-1]
                    self.assertAlmostEqual(b['parts'][0]['x'] - last['right'] - steady_room(last), 24, delta=1)

    def test_a_pill_keeps_equal_insets_either_side_of_what_it_shows(self):
        for pill in self.pills():
            if not pill['parts']:
                continue
            last = pill['parts'][-1]
            with self.subTest(pill=pill['type']):
                self.assertAlmostEqual(pill['parts'][0]['x'] - pill['x'], pill['right'] - last['right'] - steady_room(last), delta=1)

    def test_the_status_pills_icons_keep_the_gap_between_pills(self):
        status = next(pill for group in self.metrics for pill in group['pills'] if pill['type'] == 'StatusPill')
        network = next(i for i, part in enumerate(status['parts']) if part.get('objectName') == 'networkIcon')
        self.assertGreater(network, 0, status['parts'])  # The unread count before it (the harness has three)
        self.assertAlmostEqual(status['parts'][network]['x'] - status['parts'][network - 1]['right'], 24, delta=1, msg=status['parts'])

    def test_capture_is_one_pill(self):
        capture = next(pill for group in self.metrics for pill in group['pills'] if pill['type'] == 'CaptureBar')
        self.assertEqual([part.get('name') for part in capture['parts']], ['screenshot_region'])

    def test_the_workspaces_then_the_sidebars_tabs_then_the_homeserver_then_the_island(self):
        # In the tab strip's order: Read, Watch, Music, Photos, Documents, Home; GitHub's pill is with this PC's (below)
        tabs = [TAB_PILLS[tab] for tab in self.tabs if tab not in ('server', 'github')]  # Their pills are groups of their own
        self.assertEqual(pill_groups(self.metrics)[:4], [['Workspaces'], tabs, ['HomeserverBar'], ['LiveIsland']])

    def test_github_then_the_apps_then_the_day_then_the_system_in_the_corner(self):  # Measured with updates waiting
        groups = pill_groups(self.metrics)
        self.assertEqual(groups[-4:-2], [['GithubBar'], ['CaptureBar', 'BitwardenBar']])
        self.assertEqual(groups[-2][1:], ['WeatherBar'])  # After the clock: test_the_time_is_in_the_group_before_the_corner
        self.assertEqual(groups[-1], ['UpdatesBar', 'StatusPill'])

    def test_the_updates_come_and_go_without_moving_the_status_icons(self):
        self.assertNotIn('UpdatesBar', self.bar['pills'])
        self.assertIn('UpdatesBar', self.hot['pills'])
        self.assertEqual(self.bar['StatusPill'], self.hot['StatusPill'])

    def test_a_press_on_the_status_opens_the_right_sidebar(self):
        self.assertEqual(self.status_opens, [False, True, False])

    def test_the_status_lights_only_under_the_pointer(self):  # Not from the empty bar, whose press still opens
        self.assertEqual(self.status_lit['empty'], 0)
        self.assertGreater(self.status_lit['onPill'], 0)
        self.assertTrue(self.status_lit['emptyOpens'])

    def test_one_icon_size(self):
        sizes = {part['kind']: set() for pill in self.pills() for part in pill['parts']}
        for pill in self.pills():
            for part in pill['parts']:
                sizes[part['kind']].add(part['size'])
        self.assertEqual(sizes.get('icon'), {18})
        self.assertEqual(sizes.get('ring', {20}), {20})

    def test_texts_share_a_baseline_and_icons_their_middle(self):
        texts = [part for pill in self.pills() for part in pill['parts'] if part['kind'] == 'text' and part['size'] >= 15]
        baselines = [part['baseline'] for part in texts]
        self.assertLessEqual(max(baselines) - min(baselines), 0.5, baselines)
        for pill in self.pills():
            for a, b in zip(pill['parts'], pill['parts'][1:]):
                icon, text = (a, b) if b['kind'] == 'text' else (b, a)
                if text['kind'] != 'text' or icon['kind'] == 'text' or 'Material' not in icon.get('font', 'Material') \
                        or 'DejaVu' in text['font']:
                    continue  # CI's fallbacks (no Material Symbols, DejaVu's capitals) sit elsewhere
                with self.subTest(pill=pill['type'], icon=icon.get('name')):
                    self.assertLessEqual(abs(icon['middle'] - text['middle']), 0.5)


def pill_groups(metrics):
    """Each group's pills by type, the groups left to right (measured with CPU past its warning and updates waiting)."""
    ordered = sorted((group for group in metrics if group['pills']), key=lambda g: g['pills'][0]['x'])
    return [[pill['type'] for pill in group['pills']] for group in ordered]


def assert_apart(test, groups, width):
    spans = sorted(groups)
    test.assertGreaterEqual(len(spans), 5, spans)
    for (_, right), (left, _) in zip(spans, spans[1:]):
        test.assertLessEqual(right, left, spans)
    test.assertGreaterEqual(spans[0][0], 0, spans)
    test.assertLessEqual(spans[-1][1], width, spans)




# Four apps' tray icons, as TrayService lists them (a StatusNotifierItem needs a session bus; these are
# plain objects with the fields the tray reads, the tray's types loosened to take them).
TRAY_STUB = '''pragma Singleton
import QtQuick
import Quickshell
Singleton {
    function app(id) {
        return { "id": id, "title": id, "tooltipTitle": id, "tooltipDescription": "", "icon": "", "hasMenu": false, "menu": null };
    }
    // They register a moment after the shell has started, as apps do, and one goes once updates wait.
    property list<var> pinnedItems: []
    property list<var> unpinnedItems: []
    property Timer arrive: Timer {
        running: true
        interval: 500
        onTriggered: parent.pinnedItems = ["Cryptomator", "zapfast", "a", "b"].map(parent.app)
    }
    readonly property int updates: SystemUpdates.count
    onUpdatesChanged: if (updates > 0) pinnedItems = pinnedItems.slice(0, 3)
    function getTooltipForItem(item) { return item.id; }
}
'''


class TrayTest(BarRegroupTest):
    """Four apps in the tray: their icons are on the bar, first in the group of capture and the vault, and no longer
    buttons in the Actions menu, which the on-screen keyboard's switch keeps on the bar. On the narrower screen, where
    room is shortest, every pill on."""
    WIDTH = 1920
    CONFIG = merged(BarRegroupTest.CONFIG, {'bar': {'utilButtons': {'showKeyboardToggle': True}}})

    def install_services(self):
        super().install_services()
        (self.config / 'services/TrayService.qml').write_text(TRAY_STUB)
        for name in ('SysTray.qml', 'SysTrayItem.qml'):
            path = self.config / 'modules/ii/bar' / name
            path.write_text(path.read_text().replace('required property SystemTrayItem', 'required property var'))

    def test_the_tray_leads_the_apps_group(self):
        self.assertIn(['SysTray', 'CaptureBar', 'BitwardenBar', 'ActionsBar'], pill_groups(self.metrics))

    def test_its_icons_keep_the_bars_one_gap(self):
        left, right = self.bar['tray']
        self.assertEqual(right - left, 4 * 20 + 3 * 24)  # Four icons 20 px wide, 24 between any two
        self.assertEqual(self.bar['CaptureBar'][0] + 10 - right, 24)  # The next icon, a pill's padding in
        group = next(span for span in self.bar['groups'] if span[0] <= left and right <= span[1])
        self.assertEqual(left - group[0], 18)  # In from the group's round end, as any first icon

    def test_an_app_that_goes_moves_neither_capture_nor_the_vault_in_their_group(self):
        def from_the_groups_end(state, pill):
            group = next(span for span in state['groups'] if span[0] <= state[pill][0] and state[pill][1] <= span[1])
            return group[1] - state[pill][1]
        self.assertEqual(self.hot['tray'][1] - self.hot['tray'][0], 3 * 20 + 2 * 24)  # Three left
        for pill in ('CaptureBar', 'BitwardenBar'):
            self.assertEqual(from_the_groups_end(self.hot, pill), from_the_groups_end(self.bar, pill), pill)

    def test_groups_do_not_overlap(self):
        assert_apart(self, self.bar['groups'], self.WIDTH)
        assert_apart(self, self.hot['groups'], self.WIDTH)

    def test_the_actions_menu_lists_no_app(self):
        self.assertEqual(self.bar['actions'], ['keyboard', 'resources'])


class BarPlacement:
    """Where the groups sit, which is all that changes with the screen's width."""

    def test_groups_do_not_overlap(self):
        assert_apart(self, self.bar['groups'], self.WIDTH)
        assert_apart(self, self.hot['groups'], self.WIDTH)

    def test_the_island_sits_on_the_screens_centre(self):
        for state in (self.bar, self.hot):
            self.assertAlmostEqual(state['island'], self.WIDTH / 2, delta=1)

    def test_the_time_is_in_the_group_before_the_corner(self):
        for state in (self.bar, self.hot):  # The date at its left, in the same pill; the status after it
            day = sorted(state['groups'])[-2]
            self.assertTrue(day[0] <= state['clock'] <= day[1], (state['clock'], state['groups']))


class BarChecks(BarPlacement, PillMetrics):
    """What the bar shows, the same on either screen (the wide one logs the same pills and metrics): checked once."""

    def test_shows_every_state_and_no_action(self):
        self.assertEqual(sorted(self.bar['pills']), sorted(AT_REST))

    def test_updates_waiting_come_on(self):
        self.assertEqual(sorted(self.hot['pills']), sorted(AT_REST + ['UpdatesBar']))

    def test_the_capture_card_names_four_ways_and_only_stop_while_recording(self):
        self.assertEqual(self.bar['capture'], ['screenshotArea', 'screenshotScreen', 'recordArea', 'recordScreen'])
        self.assertEqual(self.bar['recordingCapture'], ['stop'])
        self.assertEqual(self.bar['recordingIcon'], 'stop_circle')


class WideBarTest(BarPlacement, BarRegroupTest):
    WIDTH = 2560

    def test_the_weather_ends_the_day_with_everything_on(self):  # After the clock: test_the_time_is_in_the_group_before_the_corner
        self.assertEqual(sorted(self.hot['pills']), sorted(AT_REST + ['UpdatesBar']))
        groups = pill_groups(self.metrics)
        self.assertEqual(groups[-2][-1], 'WeatherBar')
        self.assertEqual(sum(group.count('WeatherBar') for group in groups), 1)


class NarrowBarTest(BarChecks, BarRegroupTest):
    WIDTH = 1920


class BusyWorkspacesTest(BarPlacement, BarRegroupTest):
    """Six apps on each of the first three workspaces of a laptop's screen, and an island as wide as it gets (its texts
    elide at a maximum): the workspaces take their room from the empty bar before the island, which stays on the centre."""
    WIDTH = 1920
    NEXT_TITLE = 'Quarterly planning with the infrastructure platform operations team'

    def install_services(self):
        super().install_services()
        data = self.config / 'services/HyprlandData.qml'
        windows = [{'class': f'app{n}', 'workspace': {'id': workspace}} for workspace in (1, 2, 3) for n in range(6)]
        text = data.read_text()
        self.assertIn('property var windowList: []', text)
        data.write_text(text.replace('property var windowList: []', f'property var windowList: {json.dumps(windows)}'))

    def test_the_workspaces_are_wide(self):
        self.assertGreater(min(self.bar['groups'])[1] - min(self.bar['groups'])[0], 250)


class CrampedBarTest(BarRegroupTest):
    """A screen too narrow for everything once CPU is past its warning and updates wait, the day's next item a long one:
    nothing on the right gives way, the day's weather and the clock included, and the island keeps between the groups
    at either end, off the screen's centre and its title elided rather than running into them."""
    WIDTH = 1366
    NEXT_TITLE = 'Quarterly planning with the infrastructure platform operations team'

    def test_the_day_and_the_clock_stay(self):
        self.assertIn('WeatherBar', self.hot['pills'])
        self.assertIn('ClockWidget+date', self.hot['pills'])

    def test_the_island_keeps_between_the_groups(self):
        assert_apart(self, self.hot['groups'], self.WIDTH)
        self.assertIn('LiveIsland', self.hot['pills'])
        title = next(part for group in self.metrics for pill in group['pills'] if pill['type'] == 'LiveIsland'
                     for part in pill['parts'] if part['kind'] == 'text')
        self.assertEqual(title['text'], self.NEXT_TITLE)
        self.assertTrue(title['truncated'], title)


if __name__ == '__main__':
    unittest.main()
