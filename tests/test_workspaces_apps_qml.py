#!/usr/bin/env python3
"""The apps on each of the bar's workspaces, in isolated, offscreen Quickshell (tests/shell_harness.py): up to three
icons and the count of the rest, one for all of an app's windows, in the order they opened whatever their place on the
screen or in Hyprland's list; and what goes by a slot's place now that slots have widths of their own: a click, the
hover, the active pill, the pill of each in use and Super's numbers. The apps are desktop entries of the test's
own, the windows and the monitor the harness's, and what the widget asks of Hyprland is written down.
Run with: python3 tests/run.py workspaces_apps
"""
import json
import shutil
import unittest

from shell_harness import ShellHarnessTest, SOURCE

HARNESS = '''//@ pragma UseQApplication
//@ pragma Env QT_QUICK_CONTROLS_STYLE=Basic
import qs
import qs.services
import qs.modules.common
import qs.modules.ii.bar
import QtQuick
import QtTest
import Quickshell

ShellRoot {
    id: harness
    TestCase {
        id: pointer
        name: "pointer"
        when: false
    }
    FloatingWindow {
        implicitWidth: 500
        implicitHeight: 40
        Workspaces {
            id: bar
            monitor: harness.showing(1)
            height: 40
            width: implicitWidth
        }
    }
    function showing(id) {
        return { id: 1, name: "S", activeWorkspace: { id: id } };
    }
    // [class, workspace, when it opened, its left edge, its width] each, in the order Hyprland lists them
    function windows(list) {
        HyprlandData.windowList = list.map(([name, workspace, opened, x, width]) => ({ class: name, title: "A title",
            workspace: { id: workspace }, stableId: (0x18000000 + opened).toString(16), at: [x, 0], size: [width, 600] }));
    }
    function walk(item, found) {
        for (const child of item.children) {
            found.push(child);
            harness.walk(child, found);
        }
        return found;
    }
    function shows(item) {
        for (let at = item; at && at !== bar; at = at.parent)
            if (!at.visible || at.opacity === 0)
                return false;
        return true;
    }
    function state() {
        const all = harness.walk(bar, []);
        const typed = type => all.filter(item => String(item).startsWith(type));
        const box = item => { const p = item.mapToItem(bar, 0, 0); return [p.x, p.x + item.width]; };
        const texts = typed("StyledText").filter(item => item.text !== "" && harness.shows(item)).map(item => ({ text: item.text, box: box(item) }));
        return {
            icons: typed("Colorizer").filter(item => item.parent instanceof Loader && String(item.source.source) !== "" && harness.shows(item))
                .map(item => ({ app: String(item.source.source).split("/").pop().replace(".svg", ""), box: box(item) })),
            symbols: typed("MaterialSymbol").filter(item => harness.shows(item)).map(item => ({ text: item.text, box: box(item) })),
            counts: texts.filter(item => item.text.startsWith("+")), numbers: texts.filter(item => !item.text.startsWith("+")),
            dots: typed("Circle").filter(item => harness.shows(item)).map(box),
            active: typed("StyledRectangle").filter(item => harness.shows(item) && Qt.colorEqual(item.color, Tokens.color.primary)).map(box),
            lit: typed("StateOverlay").map(box),
            used: all.filter(item => item.objectName === "usedPill" && harness.shows(item)).map(box),
            narrowest: Math.min(...all.filter(item => item.objectName === "usedPill").map(item => item.width)),
            width: bar.width, name: bar.Accessible.name };
    }
    function press(x) { // What a click there asks of Hyprland
        HyprlandData.asked = [];
        pointer.mouseMove(bar, x, 20); // As a pointer comes: a press alone doesn't say where it is
        pointer.mouseClick(bar, x, 20);
        return HyprlandData.asked;
    }
    readonly property var steps: [
        () => harness.windows([["zzone", 1, 1, 0, 900], ["zztwo", 2, 5, 0, 900], ["zzone", 2, 3, 950, 300], ["zzthree", 3, 6, 0, 900],
            ["zzthree", 3, 7, 0, 900], ["zzfive-other", 3, 8, 0, 900], ["Zzfive", 3, 9, 0, 900], ["zztwo", 3, 10, 0, 900], ["zzone", 3, 11, 0, 900], ["zzfour", 3, 12, 0, 900]]),
        () => {
            seen.rest = harness.state();
            seen.clicks = {};
            for (const kind of ["icons", "counts"])
                seen.clicks[kind] = seen.rest[kind].map(each => harness.press((each.box[0] + each.box[1]) / 2));
            seen.clicks.dots = seen.rest.dots.map(each => harness.press((each[0] + each[1]) / 2));
            seen.clicks.end = harness.press(bar.width - 1);
            pointer.mouseMove(bar, (seen.rest.icons[1].box[0] + seen.rest.icons[1].box[1]) / 2, 20);
        },
        () => {
            seen.hovered = harness.state();
            pointer.mouseMove(bar, bar.width + 20, 20);
            bar.monitor = harness.showing(3);
            GlobalStates.superDown = true;
        },
        () => {
            seen.held = harness.state();
            GlobalStates.superDown = false;
        },
        () => {
            seen.third = harness.state();
            // The same windows of 2: the later one now the larger, at the left, and last in the list
            harness.windows([["zzone", 2, 3, 950, 900], ["zztwo", 2, 5, 0, 300]]);
        },
        () => {
            seen.moved = harness.state();
            harness.windows([["zztwo", 2, 5, 0, 900], ["zzone", 2, 3, 0, 900]]);
        },
        () => {
            seen.maximised = harness.state();
            harness.windows([["zznobody", 1, 1, 0, 900], ["zzone", 1, 2, 0, 900], ["", 2, 3, 0, 900], ["zzone", 3, 4, 0, 900], ["zztwo", 3, 5, 0, 900], ["zzthree", 3, 6, 0, 900]]);
        },
        () => {
            seen.unknown = harness.state();
            Config.options.bar.workspaces.showAppIcons = false;
            seen.turnedOff = harness.state(); // That very moment
        },
        () => {
            seen.off = harness.state();
            seen.clicks.off = seen.off.dots.map(each => harness.press((each[0] + each[1]) / 2));
            Config.options.bar.workspaces.showAppIcons = true;
            harness.windows([["zzone", 1, 1, 0, 900], ["zztwo", 2, 2, 0, 900]]);
            bar.monitor = harness.showing(4);
        },
        () => {
            seen.onLast = harness.state();
            bar.monitor = harness.showing(3); // The fourth, empty and past the first three, goes with this
            seen.leaving = harness.state();
        },
        () => {
            seen.left = harness.state();
            console.log("TEST seen: " + JSON.stringify(seen));
            console.log("TEST load ok: true");
            Qt.quit();
        }
    ]
    property var seen: ({})
    property int step: 0
    property int ticks: 0
    StepTimer {
        interval: 450 // Past the pill's travel and the icons' fade
        running: Config.ready
        onFired: {
            if (harness.step === 0 && ++harness.ticks < 20 && DesktopEntries.applications.values.length < 5)
                return; // The entries are read a moment after the shell starts
            harness.steps[harness.step++]();
        }
    }
}
'''

HYPRLAND_DATA = '''pragma Singleton
import QtQuick
import Quickshell
Singleton {
    property var windowList: []
    property var monitors: [{ id: 1, specialWorkspace: { name: "" } }]
    property var asked: []
    function workspaceGroup(monitor, id, size) { return { first: 1, last: size, offset: 0 }; }
}
'''
ICON = '<svg xmlns="http://www.w3.org/2000/svg" width="16" height="16"><rect width="16" height="16"/></svg>\n'
GO = 'hl.dsp.focus({workspace = %d})'


def inside(inner, outer):
    return outer[0] <= inner[0] and inner[1] <= outer[1]


class WorkspacesAppsTest(ShellHarnessTest):
    SHELL = HARNESS
    CONFIG = {'bar': {'workspaces': {'showAppIcons': True, 'alwaysShowNumbers': False}}}

    def install_services(self):
        super().install_services()
        shutil.copytree(SOURCE / 'services', self.config / 'services', dirs_exist_ok=True,
                        ignore=shutil.ignore_patterns('IdleInhibit.qml', 'KeyringStorage.qml', 'Translation.qml'))
        (self.config / 'services/HyprlandData.qml').write_text(HYPRLAND_DATA)
        widget = self.config / 'modules/ii/bar/Workspaces.qml'
        text = widget.read_text()
        for real, given in (('readonly property HyprlandMonitor monitor: Hyprland.monitorFor(root.QsWindow.window?.screen)', 'property var monitor'),
                            ('Hyprland.dispatch(', 'HyprlandData.asked.push(')):
            self.assertIn(real, text)
            text = text.replace(real, given)
        widget.write_text(text)
        applications = self.home / '.local/share/applications'
        applications.mkdir(parents=True)
        for name in ('one', 'two', 'three', 'four', 'five'):
            icon = self.config / f'{name}.svg'  # A file: CI's Qt has no icon theme
            icon.write_text(ICON)
            (applications / f'zz{name}.desktop').write_text(f'[Desktop Entry]\nType=Application\nName=Zz {name}\nExec=zz{name}\nIcon={icon}\n'
                                                            + ('StartupWMClass=zzfive-other\n' if name == 'five' else ''))

    def run_once(self):
        self.seen = json.loads(self.run_harness()['seen'])

    def apps(self, state):
        return [icon['app'] for icon in self.seen[state]['icons']]

    def test_each_shows_its_apps_once_each_three_at_most_then_how_many_more(self):
        # 1 has one; 2 two; 3 has five in seven windows, two of them one app's under two classes
        self.assertEqual(self.apps('rest'), ['one', 'one', 'two', 'three', 'five', 'two'])
        self.assertEqual([count['text'] for count in self.seen['rest']['counts']], ['+2'])
        self.assertEqual(len(self.seen['rest']['dots']), 1, 'the empty one, and no dot behind an icon')

    def test_they_keep_the_order_they_opened_in(self):
        for state in ('moved', 'maximised'):  # Resized and swapped round, then at one place and listed the other way
            self.assertEqual(self.apps(state), ['one', 'two'], state)

    def test_three_apps_need_no_count_and_one_with_no_icon_keeps_its_place(self):
        unknown = self.seen['unknown']
        self.assertEqual(self.apps('unknown'), ['one', 'one', 'two', 'three'])
        self.assertEqual(unknown['counts'], [])
        self.assertEqual(len(unknown['symbols']), 2)
        self.assertLess(unknown['symbols'][0]['box'][1], unknown['icons'][0]['box'][0], 'it opened first')

    def test_nothing_in_a_slot_covers_another_thing(self):
        rest = self.seen['rest']
        boxes = sorted([each['box'] for each in rest['icons'] + rest['counts']] + rest['dots'])
        for before, after in zip(boxes, boxes[1:]):
            self.assertLess(before[1], after[0], boxes)
        self.assertGreaterEqual(boxes[0][0], 0)
        self.assertLessEqual(boxes[-1][1], rest['width'])

    def test_a_click_goes_to_the_workspace_under_it(self):
        clicks = self.seen['clicks']
        self.assertEqual(clicks['icons'], [[GO % n] for n in (1, 2, 2, 3, 3, 3)])
        self.assertEqual(clicks['counts'], [[GO % 3]])
        self.assertEqual(clicks['dots'], [[GO % 4]])
        self.assertEqual(clicks['end'], [GO % 4])

    def test_the_active_pill_is_round_its_workspaces_icons_and_no_other(self):
        for state, own in (('rest', slice(0, 1)), ('third', slice(3, 6))):
            (pill,), icons = self.seen[state]['active'], [icon['box'] for icon in self.seen[state]['icons']]
            self.assertEqual([icon for icon in icons if inside(icon, pill)], icons[own], state)
            self.assertEqual([icon for icon in icons if icon[1] > pill[0] and icon[0] < pill[1]], icons[own], state)
        self.assertTrue(inside(self.seen['third']['counts'][0]['box'], self.seen['third']['active'][0]))

    def test_the_hover_lights_the_whole_slot(self):
        (lit,), icons = self.seen['hovered']['lit'], [icon['box'] for icon in self.seen['hovered']['icons']]
        self.assertEqual([icon for icon in icons if inside(icon, lit)], icons[1:3])

    def test_each_in_use_has_a_pill_of_its_own_round_its_icons(self):
        rest = self.seen['rest']
        used, icons = sorted(rest['used']), [icon['box'] for icon in rest['icons']]
        self.assertEqual([[icon for icon in icons if inside(icon, pill)] for pill in used], [icons[:1], icons[1:3], icons[3:]])
        self.assertTrue(inside(rest['counts'][0]['box'], used[-1]))
        for before, after in zip(used, used[1:]):
            self.assertGreater(after[0] - before[1], 2, used)  # More than two icons of one workspace are apart

    def test_a_folded_slots_pill_has_no_width(self):
        self.assertEqual(self.seen['left']['narrowest'], 0)

    def test_the_active_pill_leaves_a_slot_that_goes_with_it_from_where_it_was(self):
        on_last, leaving, left = (self.seen[state] for state in ('onLast', 'leaving', 'left'))
        self.assertLess(left['width'], on_last['width'], 'the fourth slot went')
        self.assertEqual([leaving['active'], leaving['lit']], [on_last['active'], on_last['lit']])
        self.assertLess(left['active'][0][1], on_last['active'][0][0])

    def test_with_super_held_each_slot_keeps_its_width_and_shows_its_number(self):
        held, third = self.seen['held'], self.seen['third']
        self.assertEqual([number['text'] for number in held['numbers']], ['1', '2', '3', '4'])
        self.assertEqual([held['icons'], held['counts'], held['dots']], [[], [], []])
        self.assertEqual([held['width'], held['active']], [third['width'], third['active']])
        pill, number = held['active'][0], held['numbers'][2]['box']
        self.assertAlmostEqual(sum(number) / 2, sum(pill) / 2, delta=1)

    def test_with_the_icons_off_every_slot_is_a_dot_of_one_width(self):
        off, turned = self.seen['off'], self.seen['turnedOff']
        # A first icon fades over its own dot; the others would fade over the next slot's
        self.assertEqual([self.apps('turnedOff'), len(turned['symbols']), turned['counts']], [['one'], 2, []])
        self.assertEqual([off['icons'], off['symbols'], off['counts']], [[], [], []])
        self.assertEqual(self.seen['clicks']['off'], [[GO % n] for n in (1, 2, 3, 4)], off)
        starts = [dot[0] for dot in off['dots']]
        self.assertEqual(len({round(b - a, 3) for a, b in zip(starts, starts[1:])}), 1, starts)

    def test_a_screen_reader_hears_the_workspaces_apps_those_counted_too(self):
        self.assertEqual(self.seen['rest']['name'], 'Workspace, 1, Zz one')
        self.assertEqual(self.seen['third']['name'], 'Workspace, 3, Zz three, Zz five, Zz two, Zz one, Zz four')
        self.assertEqual(self.seen['off']['name'], 'Workspace, 3, Zz one, Zz two, Zz three')


if __name__ == '__main__':
    unittest.main()
