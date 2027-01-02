#!/usr/bin/env python3
"""The tray's menus (SysTrayMenu, opened by SysTray's items), in isolated, offscreen Quickshell, on real tray items
(tests/fake_tray.py) on a session bus of the test's own: a menu waits for its app's entries and comes at its size,
grows from its icon, fades out showing what it showed, turns round when asked back on its way out and is there at once
as another item's gives way to it. Its focus grab and how it looks are Hyprland's and by eye.
Run with: python3 tests/run.py tray_menu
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

from bar_fakes import private_bus
from shell_harness import ShellHarnessTest

ENTRIES = [{'label': 'Open'}, {'label': 'More', 'menu': [{'label': 'Inside'}]}, {'label': 'Settings'}, {'label': 'Quit'}]
ITEMS = [
    {'id': 'zzquick', 'title': 'Quick', 'menu': ENTRIES},
    {'id': 'zzslow', 'title': 'Slow', 'menu': [*ENTRIES[:3], {'label': 'Quit', 'icon': 'application-exit'}], 'slow': 0.18},
    {'id': 'zzlisted', 'title': 'Listed', 'menu': ENTRIES, 'slow': 0.18},
    {'id': 'zzsilent', 'title': 'Silent', 'menu': [{'label': 'Late'}], 'slow': 1},
    {'id': 'zzlong', 'title': 'Long', 'menu': [{'label': f'Server {n}'} for n in range(80)]},
]

HARNESS = '''//@ pragma UseQApplication
//@ pragma Env QT_QUICK_CONTROLS_STYLE=Basic
import qs
import qs.services
import qs.modules.common
import qs.modules.ii.bar
import QtQuick
import QtTest
import Quickshell
import Quickshell.Services.SystemTray

ShellRoot {
    id: harness
    property var seen: ({})
    TestCase { id: input; when: false }
    FloatingWindow {
        id: bar
        implicitWidth: 900
        implicitHeight: 60
        BarKeys { id: keys }
        SysTray { id: tray; onBar: true; x: 820; pinnedItems: SystemTray.items.values.filter(i => !["zzlisted", "zzlong"].includes(i.id)); unpinnedItems: SystemTray.items.values.filter(i => ["zzlisted", "zzlong"].includes(i.id)); showSeparator: false }
    }
    function all(item, test, out) {
        for (const child of item?.children ?? []) {
            if (test(child))
                out.push(child);
            harness.all(child, test, out);
        }
        return out;
    }
    function icon(id) {
        return harness.all(tray, c => c.item?.id === id && c.menuOpened !== undefined, [])[0];
    }
    function rightClick(id) {
        const icon = harness.icon(id);
        input.mouseClick(icon, 10, 10, Qt.RightButton);
    }
    readonly property var list: harness.all(tray, c => c.hoverTarget !== undefined, [])[0]
    function press() { // Outside the tray's windows, as Hyprland's focus grab tells of it
        Array.from(tray.data).find(c => c.cleared !== undefined).cleared();
    }
    readonly property var motion: tray.activeMenu?.contentItem.children[0] ?? null // The menu's MenuMotion
    function look() {
        const motion = harness.motion;
        return motion ? { opacity: motion.opacity, scale: motion.transform[0].xScale, origin: motion.origin.x, width: motion.width,
            card: harness.all(motion, c => c.clip && c.radius > 0, [])[0].height,
            window: tray.activeMenu.visible, entries: harness.all(motion, c => c.opensSubmenu !== undefined && c.visible, []).map(c => c.label),
            edges: [...new Set(harness.all(motion, c => (c.text ?? "") !== "" && c.elide === Text.ElideRight && c.visible, []).map(c => c.mapToItem(motion, 0, 0).x))],
            fromTheEdge: (Appearance.sizes.barHeight + tray.activeMenu.anchor.item.height) / 2 - tray.activeMenu.anchor.margins.bottom + Appearance.sizes.elevationMargin,
            margin: tray.activeMenu.anchor.margins.bottom, title: harness.all(motion, c => c.textEdge !== undefined && c.visible, []).map(c => c.text)[0] ?? "" } : null;
    }
    // The keyboard goes where Hyprland would give it
    function give() {
        const item = keys.at === "tray" ? tray.activeMenu.contentItem : tray;
        item.Window.window.requestActivate();
        input.tryVerify(() => item.Window.active && (item === tray || item.Window.activeFocusItem?.label !== undefined));
    }
    function type(...presses) {
        for (const press of presses) {
            harness.give();
            input.keyClick(press);
        }
    }
    function askSilent() {
        GlobalStates.toggleBarKeys();
        for (let n = 0; n < 9 && keys.stop.Accessible.name !== "Silent"; n++)
            harness.type(Qt.Key_Right);
        harness.seen.silentOne = keys.stop.Accessible.name;
        harness.type(Qt.Key_Down);
    }
    function hands() {
        return [keys.at, keys.stop?.Accessible.name ?? "", tray.activeMenu?.contentItem.Window.activeFocusItem?.label ?? ""];
    }
    property var steps: [
        () => { harness.rightClick("zzslow"); },
        () => { harness.seen.beforeItsEntries = harness.look(); return 0; },
        // From the first moment it's up until it has settled
        () => { if (!harness.motion) return 5; recorder.looks = [harness.look()]; recorder.start(); return 650; },
        () => { recorder.stop(); harness.seen.opening = recorder.looks; harness.seen.open = harness.look();
                const x = harness.icon("zzslow").mapToItem(null, 10, 0).x; harness.seen.iconAt = x;
                // A submenu, then away
                input.mouseClick(harness.all(harness.motion, c => c.label === "More", [])[0]); return 400; },
        () => { harness.seen.submenu = harness.look(); harness.rightClick("zzslow"); return 20; },
        () => { harness.seen.leaving = harness.look(); if (harness.motion?.opacity === 1) return 5; harness.rightClick("zzslow"); return 10; },
        () => { harness.seen.turned = harness.look(); return harness.motion?.opacity === harness.seen.leaving?.opacity ? 5 : 650; },
        () => { harness.seen.back = harness.look(); harness.rightClick("zzslow"); return 650; },
        () => { harness.seen.gone = harness.look(); harness.rightClick("zzquick"); return 650; },
        // From one item's menu to the next one's
        () => { harness.seen.quick = harness.look(); harness.seen.first = tray.activeMenu; harness.rightClick("zzslow"); return 0; },
        () => { if (tray.activeMenu === harness.seen.first) return 5; harness.seen.first = undefined; harness.seen.switched = harness.look(); return 400; },
        () => { harness.seen.settled = harness.look(); harness.rightClick("zzslow"); return 650; },
        () => { harness.seen.goneAgain = harness.look(); harness.rightClick("zzsilent"); harness.rightClick("zzsilent"); return 500; },
        () => { harness.seen.clickedTwice = harness.look(); harness.rightClick("zzslow"); harness.rightClick("zzquick"); return 650; },
        // The one asked for last stays, though the first one's entries come after it
        () => { harness.seen.lastAsked = tray.activeMenu?.trayItemId; harness.press(); harness.seen.pressedOutside = harness.look(); return 650; },
        () => { harness.rightClick("zzquick"); return 650; },
        () => { tray.trayOverflowOpen = true; harness.press(); harness.seen.withTheList = harness.look(); harness.seen.list = tray.trayOverflowOpen; return 650; },
        () => { harness.rightClick("zzsilent"); return 700; },
        () => { harness.seen.silent = harness.look(); harness.rightClick("zzsilent"); return 650; },
        // One of the list's, up; then one still waiting as the list closes
        () => { harness.list.x = -500; tray.trayOverflowOpen = true; harness.rightClick("zzlisted"); return 650; },
        () => { harness.seen.listed = harness.look(); harness.press(); return 650; },
        () => { tray.trayOverflowOpen = true; harness.rightClick("zzlisted"); return 50; },
        () => { tray.trayOverflowOpen = false; return 650; },
        () => { harness.seen.calledOff = harness.look(); },
        // More entries than the screen has room for
        () => { tray.trayOverflowOpen = true; harness.rightClick("zzlong"); return 650; },
        () => { const list = input.findChild(harness.motion, "menuEntries");
                harness.seen.long = {height: tray.activeMenu.height, screen: bar.screen.height, scrolls: list.scrolls, from: list.contentY};
                for (let n = 0; n < 8; n++) { input.mouseWheel(list, 40, 40, 0, -120); input.wait(8); }
                input.wait(300);
                input.mouseClick(list, 60, -2); // The padding, under which an entry is scrolled out
                harness.seen.longPadding = tray.activeMenu?.up ?? false;
                for (let n = 0; n < 200; n++) { input.mouseWheel(list, 40, 40, 0, -120); input.wait(8); }
                return 600; },
        () => { const list = input.findChild(harness.motion, "menuEntries"), last = harness.all(harness.motion, c => c.label === "Unpin" || c.label === "Pin", [])[0];
                const at = last.mapToItem(list, 0, 0).y; harness.seen.longEnd = at >= 0 && at + last.height <= list.height + 1;
                harness.press(); return 650; },
        // From the bar's keys: past the listed ones, which the stand-in draws here, and the list's button
        () => { GlobalStates.toggleBarKeys(); harness.type(Qt.Key_Right, Qt.Key_Right, Qt.Key_Right, Qt.Key_Down); return 20; },
        () => { if (!harness.motion) return 5; harness.give(); harness.seen.byKeys = [harness.look().opacity, ...harness.hands()];
                harness.type(Qt.Key_Down); harness.seen.down = harness.hands();
                harness.type(Qt.Key_Up, Qt.Key_Up); harness.seen.round = harness.hands();
                harness.type(Qt.Key_Home, Qt.Key_Down, Qt.Key_Right); return 100; },
        () => { harness.seen.inSubmenu = [...harness.look().entries, ...harness.hands()];
                harness.type(Qt.Key_Escape); harness.seen.outOfSubmenu = harness.look().entries;
                harness.type(Qt.Key_Escape); harness.seen.escaped = harness.hands(); return 100; },
        () => { harness.seen.menuGone = harness.look(); harness.type(Qt.Key_Down); return 20; },
        () => { if (!harness.motion) return 5; harness.type(Qt.Key_Return); return 100; },
        () => { harness.seen.chosen = harness.hands(); GlobalStates.toggleBarKeys(); harness.type(Qt.Key_Right, Qt.Key_Right, Qt.Key_Right, Qt.Key_Return);
                harness.seen.activated = harness.hands(); return 100; },
        () => { GlobalStates.toggleBarKeys(); harness.type(Qt.Key_Right, Qt.Key_Right, Qt.Key_Right, Qt.Key_Down); return 20; },
        () => { if (!harness.motion) return 5; GlobalStates.toggleBarKeys(); return 100; },
        () => { harness.seen.shortcut = [harness.hands()[0], harness.look().window]; return 650; },
        // Left before it came, each way
        () => { harness.askSilent(); GlobalStates.toggleBarKeys(); return 700; },
        () => { harness.seen.leftWaiting = [harness.look(), harness.hands()[0]]; harness.askSilent(); harness.type(Qt.Key_Escape); return 700; },
        () => { harness.seen.escapedWaiting = [harness.look(), harness.hands()[0]]; harness.askSilent(); harness.type(Qt.Key_Left); return 700; },
        () => { harness.seen.movedOnWaiting = [harness.look(), harness.hands()[0]]; }
    ]
    StepTimer {
        id: recorder
        property var looks: []
        interval: 8
        onFired: looks.push(harness.look())
    }
    property int step: 0
    StepTimer {
        interval: 50
        running: Config.ready && ForkConfig.ready && SystemTray.items.values.length >= 5
        onFired: {
            if (harness.step >= harness.steps.length) {
                console.log("TEST seen: " + JSON.stringify(harness.seen));
                console.log("TEST load ok: true");
                return Qt.quit();
            }
            const wait = harness.steps[harness.step]();
            if (wait !== 5) // Else it waits for what it looks for
                harness.step++;
            interval = Math.max(5, wait ?? 50);
        }
    }
}
'''


@unittest.skipUnless(shutil.which('dbus-daemon'), 'dbus-daemon is required')
class TrayMenuTest(ShellHarnessTest):
    SHELL = HARNESS
    KEPT_SERVICES = (*ShellHarnessTest.KEPT_SERVICES, 'TrayService.qml')

    # Fades slow enough to read one midway on a loaded machine
    def install_services(self):
        super().install_services()
        path = self.config / 'modules/ii/bar/MenuMotion.qml'
        text = path.read_text()
        for token in ('standard.defaultEffects', 'exit'):
            self.assertEqual(text.count(f'duration: Tokens.motion.{token}.duration'), 1)
            text = text.replace(f'duration: Tokens.motion.{token}.duration', 'duration: 400')
        path.write_text(text)

    def run_once(self):
        try:
            import dbus  # noqa: F401
            import gi  # noqa: F401
        except ImportError:
            self.skipTest('python-dbus and PyGObject are required for the fake tray items')
        self.stub_bar_popups()  # The overflow list, laid out in the bar's own window
        (self.scratch / 'items.json').write_text(json.dumps(ITEMS))
        bus, address = private_bus(self.scratch)
        self.addCleanup(bus.kill)
        self.enterContext(mock.patch.dict(os.environ, {'DBUS_SESSION_BUS_ADDRESS': address}))
        time.sleep(0.5)
        fake = subprocess.Popen([sys.executable, str(Path(__file__).parent / 'fake_tray.py'), str(self.scratch / 'items.json'),
                                 str(self.scratch / 'tray.log')])
        self.addCleanup(fake.kill)
        self.seen = json.loads(self.run_harness()['seen'])
        self.log = (self.scratch / 'tray.log').read_text().splitlines()

    def test_it_waits_for_its_apps_entries_and_comes_with_them_all(self):
        self.assertIsNone(self.seen['beforeItsEntries'], self.seen)
        self.assertEqual(self.seen['open']['entries'], ['Open', 'More', 'Settings', 'Quit', 'Unpin'])
        self.assertEqual({tuple(look['entries']) for look in self.seen['opening']}, {tuple(self.seen['open']['entries'])})

    def test_its_apps_name_heads_it_on_the_edge_of_the_entries_text(self):
        self.assertEqual([self.seen['quick']['title'], self.seen['open']['title'], self.seen['submenu']['title']], ['Quick', 'Slow', ''])
        plain, icons = self.seen['quick']['edges'], self.seen['open']['edges']
        self.assertEqual([len(plain), len(icons)], [1, 1], 'one edge for them all')
        self.assertLess(plain[0], icons[0], 'with no icon in the menu, no room is left for one')

    def test_it_stands_off_the_bar_as_a_card_does_and_the_lists_under_its_row(self):
        self.assertEqual(self.seen['quick']['fromTheEdge'], 40 + 5, 'the bar and a gap')
        self.assertEqual(self.seen['listed']['margin'], 0)

    def test_it_comes_at_its_size(self):
        cards = [look['card'] for look in self.seen['opening'] if look['opacity'] > 0.1]
        self.assertEqual(set(cards), {self.seen['open']['card']}, self.seen['opening'])

    def test_it_grows_from_its_icon(self):
        opening, rest = self.seen['opening'], self.seen['open']
        self.assertLess(opening[0]['opacity'], 1)
        self.assertLess(opening[0]['scale'], 1)
        self.assertEqual([look['scale'] for look in opening], sorted(look['scale'] for look in opening))
        self.assertEqual([rest['opacity'], rest['scale']], [1, 1])
        self.assertEqual(rest['origin'], self.seen['iconAt'] - (900 - rest['width']), "slid to end with its bar, it still grows from its icon's middle")

    def test_it_fades_out_showing_the_submenu_it_showed(self):
        self.assertEqual(self.seen['submenu']['entries'], ['More', 'Inside'])
        leaving = self.seen['leaving']
        self.assertTrue(0 < leaving['opacity'] < 1, leaving)
        self.assertEqual([leaving['scale'], leaving['window'], leaving['entries']], [1, True, ['More', 'Inside']])
        self.assertIsNone(self.seen['gone'], 'and then its window is gone')

    def test_asked_back_on_its_way_out_it_turns_round_on_its_first_page(self):
        turned = self.seen['turned']
        self.assertTrue(self.seen['leaving']['opacity'] < turned['opacity'] < 1, self.seen)
        self.assertEqual([turned['scale'], turned['entries']], [1, self.seen['open']['entries']])
        self.assertEqual(self.seen['back']['opacity'], 1)

    def test_from_one_items_menu_to_the_next_it_is_there_at_once(self):
        self.assertEqual([self.seen['switched']['opacity'], self.seen['switched']['scale']], [1, 1], self.seen)
        self.assertEqual(self.seen['switched']['card'], self.seen['settled']['card'], 'and at its size')
        self.assertIsNone(self.seen['goneAgain'])

    def test_an_app_that_does_not_answer_still_gets_its_menu_with_pin(self):
        self.assertEqual(self.seen['silent']['entries'], ['Unpin'])

    def test_of_two_asked_for_together_the_last_one_stays(self):
        self.assertEqual(self.seen['lastAsked'], 'zzquick')

    def test_a_press_outside_fades_it_out_but_one_of_the_lists_goes_at_once_with_it(self):
        self.assertTrue(self.seen['pressedOutside']['window'])
        self.assertEqual([self.seen['withTheList']['window'], self.seen['list']], [False, False])

    def test_one_still_waiting_as_its_list_closes_never_opens(self):
        self.assertEqual(self.seen['listed']['entries'], ['Open', 'More', 'Settings', 'Quit', 'Unpin'])
        self.assertIsNone(self.seen['calledOff'])

    def test_from_the_bars_keys_it_is_there_at_once_and_its_entries_take_the_arrows_round(self):
        self.assertEqual(self.seen['byKeys'], [1, 'tray', 'Quick', 'Open'])
        self.assertEqual(self.seen['down'][2], 'More')
        self.assertEqual(self.seen['round'][2], 'Unpin')

    def test_escape_goes_out_of_a_submenu_then_back_to_its_icon(self):
        self.assertEqual(self.seen['inSubmenu'], ['More', 'Inside', 'tray', 'Quick', 'More'])
        self.assertEqual(self.seen['outOfSubmenu'], self.seen['open']['entries'])
        self.assertEqual(self.seen['escaped'][:2], ['bar', 'Quick'])
        self.assertFalse(self.seen['menuGone']['window'])

    def test_what_enter_picks_goes_to_the_app_with_the_keyboard(self):
        self.assertEqual([line for line in self.log if line.startswith(('clicked', 'activate'))], ['clicked zzquick Open', 'activate zzquick'])
        self.assertEqual([self.seen['chosen'][0], self.seen['activated'][0]], ['', ''])

    def test_the_shortcut_again_closes_it(self):
        self.assertEqual(self.seen['shortcut'], ['', False])

    def test_left_before_it_came_it_never_opens(self):
        self.assertEqual(self.seen['silentOne'], 'Silent')
        self.assertEqual([self.seen['leftWaiting'], self.seen['escapedWaiting'], self.seen['movedOnWaiting']], [[None, ''], [None, ''], [None, 'bar']])

    def test_one_longer_than_the_screen_scrolls_to_its_end(self):
        seen = self.seen['long']
        self.assertLess(seen['height'], seen['screen'])
        self.assertEqual([seen['scrolls'], seen['from'], self.seen['longEnd']], [True, 0, True])
        self.assertTrue(self.seen['longPadding'], 'a click on its padding reaches no entry scrolled out')

    def test_a_second_click_before_it_came_calls_it_off(self):
        self.assertIsNone(self.seen['clickedTwice'])


if __name__ == '__main__':
    unittest.main()
