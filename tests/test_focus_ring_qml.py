#!/usr/bin/env python3
"""Tab always shows where the focus is: each surface of the names test (test_control_names_qml) is opened in isolated,
offscreen Quickshell and walked with real Tab presses, all the way round. At each stop the control is in view, scrolled
to if need be, and wears the focus ring, or is a field with its cursor in it.
Run with: python3 tests/run.py focus_ring
"""
import json
import re
import unittest

import test_control_names_qml as names

DAY = re.compile(r'\w+, \d+ \w+ \d{4}')  # A day of the calendar's, by its name

WALK = '''
    TestCase { id: keys; when: false }
    function rings(item, found) {
        if (item.visible && item.opacity > 0) {
            if (item instanceof FocusRing && item.shown)
                found.push(item);
            for (const child of item.children)
                harness.rings(child, found);
        }
        return found;
    }
    // How much of `item` its views show, or how far past their edges it is
    function outOfView(item) {
        for (let view = item.parent; view; view = view.parent) {
            if (view.contentY === undefined || !view.contentItem)
                continue;
            const box = item.mapToItem(view, 0, 0, item.width, item.height);
            if (box.y < -1 && box.y + box.height < view.height || box.y + box.height > view.height + 1 && box.y > 0)
                return `${Math.round(box.y)}..${Math.round(box.y + box.height)} in ${harness.kind(view)} of ${Math.round(view.height)}`;
        }
        return "";
    }
    // [stops, those that show nothing, their names, those out of view], once round with Tab. Each Tab is the first after
    // a click, as far as KeyNav knows: a control that only shows a ring once the keys drive would show none
    function walk(top) {
        const stops = [], blind = [], hidden = [];
        for (let n = 0; n < 200; n++) {
            Walk.KeyNav.shown = false;
            keys.keyClick(Qt.Key_Tab);
            const at = top.Window.activeFocusItem;
            if (!at || stops.includes(at))
                break;
            stops.push(at);
            const marks = harness.rings(harness.top(at), []);
            if (at.width <= 0 || at.height <= 0 || !(at.cursorPosition !== undefined && at.cursorVisible !== false && !harness.numberBox(at)) && !marks.some(ring => ring.holder === at))
                blind.push(harness.where(at, null) + ` ${Math.round(at.width)}x${Math.round(at.height)} says ` + at.Accessible.name);
            const out = harness.outOfView(at);
            if (out)
                hidden.push(harness.where(at, null) + " " + out);
        }
        return [stops.length, blind, stops.map(stop => stop.Accessible.name), hidden];
    }
    function numberBox(field) { // Its cursor has no outline round it, as a field's has
        for (let node = field; node; node = node.parent)
            if (node instanceof StyledSpinBox)
                return true;
        return false;
    }
    function top(item) {
        while (item.parent)
            item = item.parent;
        return item;
    }
'''


def with_walker(shell, name='harness'):
    """The names test's `shell`, walked where it was read"""
    if 'import QtTest\n' not in shell:
        shell = shell.replace('import QtQuick\n', 'import QtQuick\nimport QtTest\n', 1)
    shell = shell.replace('import QtQuick\n', 'import QtQuick\nimport qs.modules.common.functions as Walk\n', 1)
    shell = shell.replace(name + '.read(', name + '.walk(')
    return shell[:shell.rindex('}')] + WALK.replace('harness.', name + '.') + '}\n'


class FocusHarness:
    def assert_named(self, least):
        for page, (stops, blind, names, hidden) in self.pages.items():
            with self.subTest(page=page):
                self.assertGreater(stops, 0)
                self.assertEqual((blind, hidden), ([], []), f'of {stops} stops: {names}')


class LeftSidebarFocusTest(FocusHarness, names.LeftSidebarNamesTest):
    SHELL = with_walker(names.LeftSidebarNamesTest.SHELL)
    test_a_pickers_row_says_whether_it_is_chosen = None

    def test_the_tabs_are_one_stop_on_each_after_the_keys_were_on_others(self):
        for page, (_, _, stops, _) in self.values['pages'].items():
            with self.subTest(page=page):
                self.assertEqual(len([name for name in stops if name in ('Read', 'Watch', 'Photos', 'Docs', 'Home', 'GitHub')]), 1, stops)


class MusicFocusTest(FocusHarness, names.MusicNamesTest):
    # The playlist opens with the focus in the search, not on a button that goes as it opens
    SHELL = with_walker(names.MusicNamesTest.SHELL.replace(
        'Music.openPlaylist(', 'KeyNav.focus(KeyNav.under(content, item => item.searchField === true)[0]); Music.openPlaylist(', 1))


class RightSidebarFocusTest(FocusHarness, names.RightSidebarNamesTest):
    SHELL = with_walker(names.RightSidebarNamesTest.SHELL)
    test_a_row_that_is_a_switch_says_whether_it_is_on_and_a_press_flips_it = None
    test_a_tasks_step_says_whether_it_is_ticked_and_a_press_ticks_it = None


    def test_the_calendars_days_are_one_stop_and_so_are_the_tabs_under_it(self):
        for page, (_, _, stops, _) in self.pages_read().items():
            with self.subTest(page=page):
                self.assertLessEqual(len([name for name in stops if DAY.match(name)]), 1, stops)
                self.assertLessEqual(len([name for name in stops if name in ('Calendar', 'To Do', 'Timer')]), 1, stops)
        self.assertTrue(any(DAY.match(name) for name in self.pages_read()['calendar'][2]))

    def pages_read(self):
        return self.values['pages']


class LauncherFocusTest(FocusHarness, names.LauncherNamesTest):
    SHELL = with_walker(names.LauncherNamesTest.SHELL)


class SettingsFocusTest(FocusHarness, names.SettingsNamesTest):
    SHELL = with_walker(names.SettingsNamesTest.SHELL, 'root')
    test_a_switch_is_one_control_which_says_whether_it_is_on = None

    def test_the_page_list_is_one_stop(self):
        for page in ('QuickConfig', 'BarConfig', 'InterfaceConfig'):
            stops = self.pages[page][2]
            self.assertEqual(len([name for name in stops if name in ('Quick', 'General', 'Bar', 'Background', 'Interface', 'Services', 'Advanced', 'About')]), 1, stops)


class WelcomeFocusTest(FocusHarness, names.WelcomeNamesTest):
    SHELL = with_walker(names.WelcomeNamesTest.SHELL, 'root')


class BarFocusTest(FocusHarness, names.BarNamesTest):
    SHELL = with_walker(names.BarNamesTest.SHELL)
    test_a_pill_says_what_it_is_and_what_it_shows = None


class SessionScreenFocusTest(FocusHarness, names.SessionScreenNamesTest):
    """The one the keys are on is the one filled, with no ring (screens-and-dialogs.md)."""
    SHELL = with_walker(names.SessionScreenNamesTest.SHELL).replace(
        'function rings(item, found) {', """function rings(item, found) {
        if (item.variant === "filled")
            return found.concat([{ holder: item }]);""", 1).replace(
        'harness.rings(child, found);', 'found = harness.rings(child, found);', 1)


class KeyboardFocusTest(FocusHarness, names.KeyboardNamesTest):
    """Its window takes no key in the session, which would steal them from the one typed in: here it does."""
    SHELL = with_walker(names.KeyboardNamesTest.SHELL).replace(
        'function walk(top) {', 'function walk(top) {\n        top.Window.window.requestActivate();', 1).replace(
        '() => harness.note("keyboard", content)', '() => {}, () => harness.note("keyboard", content)', 1)  # Once it has its window
    test_every_key_says_what_it_types = None
    test_a_key_says_what_it_types_with_shift_on = None
    test_a_screen_readers_press_is_a_key_down_and_up_once_as_a_click_is = None

    def test_tab_goes_round_every_key(self):
        self.pages = self.values['pages']
        self.assert_named({})
        self.assertGreater(self.pages['keyboard'][0], 60)


# Settings itself, worked with the keys and then with the pointer
KEYS_AND_POINTER = with_walker(names.SETTINGS[:names.SETTINGS.index('    property var read_:')] + '''
    property var steps: [
        () => {
            for (let n = 0; n < 40 && root.focused().showToggledHighlight === undefined; n++)
                keys.keyClick(Qt.Key_Tab);
            root.say("the list");
        },
        () => { keys.keyClick(Qt.Key_Down); root.say("down"); },
        () => { keys.keyClick(Qt.Key_End); root.say("end"); },
        () => { keys.keyClick(Qt.Key_Home); root.say("home", [0, 1, 7].map(index => root.rail(index).activeFocusOnTab)); },
        () => { keys.keyClick(Qt.Key_Tab); root.say("past the list"); },
        () => { keys.mouseClick(root.rail(2)); root.say("the list clicked"); },
        () => {},
        () => { keys.keyClick(Qt.Key_Tab); keys.keyClick(Qt.Key_Tab); root.say("keys again"); },
        () => root.showPage(0, true),
        () => {
            const plate = root.all(pageLoader.item, item => item instanceof ConfigSwitch)[0], was = plate.checked;
            CF.KeyNav.reveal(plate);
            keys.mouseClick(plate);
            root.say("a switch clicked", plate.checked !== was);
            keys.keyClick(Qt.Key_Space);
            root.say("the switch from the keys", plate.checked === was);
        },
        () => { // A click on what the keys are on already
            keys.keyClick(Qt.Key_Tab);
            keys.keyClick(Qt.Key_Backtab);
            root.say("the switch by Tab");
            keys.mouseClick(root.focused());
            root.say("the switch by Tab, clicked");
            for (let n = 0; n < 40 && root.focused().showToggledHighlight === undefined; n++)
                keys.keyClick(Qt.Key_Backtab);
            root.say("the list by Tab");
            keys.mouseClick(root.focused());
            root.say("the list by Tab, clicked");
            keys.keyClick(Qt.Key_Tab);
            keys.keyClick(Qt.Key_Backtab);
            root.say("the list by Tab again");
        },
        () => root.showPage(1, true),
        () => {
            const plate = root.all(pageLoader.item, item => item instanceof ConfigSwitch && item.text === "Earbang protection")[0];
            if (!plate.checked)
                keys.mouseClick(plate);
            else { // Off and on again, to end on
                keys.mouseClick(plate);
                keys.mouseClick(plate);
            }
            keys.keyClick(Qt.Key_Tab);
            root.say("a number after a click");
            keys.mouseClick(root.focused());
            root.say("the number clicked");
        },
        () => root.showPage(5, true),
        () => {
            const number = root.all(pageLoader.item, item => item instanceof StyledSpinBox)[0];
            CF.KeyNav.reveal(number);
            keys.mouseClick(number);
            keys.keyClick(Qt.Key_Tab, Qt.ControlModifier);
        },
        () => root.say("another page from a number"),
        () => root.showPage(5, true),
        ...[["Ctrl+Tab", Qt.Key_Tab, Qt.ControlModifier], ["Tab", Qt.Key_Tab, Qt.NoModifier], ["Shift+Tab", Qt.Key_Backtab, Qt.ShiftModifier],
            ["Ctrl+Shift+Tab", Qt.Key_Backtab, Qt.ControlModifier | Qt.ShiftModifier]].map(([name, key, modifiers]) => [
            () => root.showPage(5, true),
            () => { const area = root.all(pageLoader.item, item => item instanceof MaterialTextArea)[0]; CF.KeyNav.focus(area); root.areaName = area.Accessible.name; keys.keyClick(key, modifiers); },
            () => root.say(name + " from a text area", root.areaName)
        ]).reduce((all, steps) => all.concat(steps), [])
    ]
    property var said: ({})
    property string areaName: ""
    property int step: 0
    function focused() { return root.contentItem.Window.activeFocusItem; }
    function rail(index) { return root.all(root.contentItem, item => item.showToggledHighlight !== undefined)[index]; }
    function all(item, wanted) { return !item.visible ? [] : wanted(item) ? [item] : [].concat(...item.children.map(child => root.all(child, wanted))); }
    // The page shown, what has the focus and the holders of the rings shown
    function say(when, also) {
        const name = item => item.Accessible.name;
        root.said[when] = [root.currentPage, name(root.focused()), root.rings(root.contentItem, []).map(ring => name(ring.holder)), also ?? null];
    }
    StepTimer {
        interval: 400
        running: Config.ready && pageLoader.item !== null
        onFired: {
            if (root.step < root.steps.length) {
                root.steps[root.step++]();
                return;
            }
            console.log("TEST said: " + JSON.stringify(root.said));
            console.log("TEST load ok: true");
            Qt.quit();
        }
    }
}
''', 'root')


class SettingsKeysTest(names.ShellHarnessTest):
    SHELL = KEYS_AND_POINTER
    KEPT_SERVICES = names.SettingsNamesTest.KEPT_SERVICES
    LANGUAGE = 'en_US'

    def assert_no_qml_errors(self, output):  # As the names test's: the pages run on stand-ins for the services
        pass

    def run_once(self):
        self.said = json.loads(self.run_harness()['said'])

    def test_the_arrows_open_the_pages_of_the_list_the_ring_on_the_page_open(self):
        for when, page in (('the list', 0), ('down', 1), ('end', 7), ('home', 0)):
            with self.subTest(when=when):
                shown, focused, rings, _ = self.said[when]
                self.assertEqual((shown, rings), (page, [focused]))
        self.assertNotEqual(self.said['past the list'][1], self.said['home'][1])
        self.assertEqual(self.said['home'][3], [True, False, False], 'the pages the keys left are still stops')

    def test_a_click_leaves_no_ring_and_the_next_key_brings_it_back(self):
        for when in ('the list clicked', 'a switch clicked'):
            with self.subTest(when=when):
                self.assertEqual(self.said[when][2], [])
        self.assertEqual(self.said['the list clicked'][0], 2)
        self.assertEqual(self.said['keys again'][2], [self.said['keys again'][1]])

    def test_a_click_on_what_the_keys_are_on_takes_its_ring_and_tab_brings_it_back(self):
        for when in ('the switch by Tab', 'the list by Tab', 'the list by Tab again'):
            with self.subTest(when=when):
                self.assertEqual(self.said[when][2], [self.said[when][1]])
        for when in ('the switch by Tab, clicked', 'the list by Tab, clicked', 'the number clicked'):
            with self.subTest(when=when):
                self.assertEqual(self.said[when][2], [])

    def test_the_first_tab_after_a_click_shows_the_ring_on_a_number(self):
        self.assertEqual(self.said['a number after a click'][1:3], ['Max allowed increase', ['Max allowed increase']])

    def test_another_page_from_the_keys_leaves_the_focus_on_the_list_when_it_takes_what_had_it(self):
        self.assertEqual(self.said['another page from a number'][:3], [6, 'Advanced', ['Advanced']])

    def test_tab_leaves_a_text_area_and_with_ctrl_the_page(self):
        said = {key: self.said[key + ' from a text area'] for key in ('Tab', 'Shift+Tab', 'Ctrl+Tab', 'Ctrl+Shift+Tab')}
        self.assertEqual({key: page for key, (page, *_) in said.items()}, {'Tab': 5, 'Shift+Tab': 5, 'Ctrl+Tab': 6, 'Ctrl+Shift+Tab': 4})
        self.assertEqual(len({said['Tab'][1], said['Shift+Tab'][1], said['Tab'][3]}), 3, 'the control after it, the one before, and itself')
        for key, (_, focused, rings, _) in said.items():
            with self.subTest(key=key):
                self.assertEqual(rings, [focused])

    def test_a_switch_flips_once_for_a_click_and_once_for_space(self):
        self.assertTrue(self.said['a switch clicked'][3])
        self.assertTrue(self.said['the switch from the keys'][3])


CALENDAR = with_walker(names.with_reader(names.HEAD.replace('import qs.modules.ii.sidebarLeft\nimport qs.modules.ii.sidebarRight\n', 'import qs.modules.ii.sidebarRight.calendar\n') + '''
    property var said: ({})
    property var picked: []
    FloatingWindow {
        implicitWidth: 440
        implicitHeight: 500
        Item {
            id: content
            anchors.fill: parent
            PointerWatch {}
            StyledSlider {
                id: slider
                y: 450
                width: 400
            }
            CalendarMonth {
                id: month
                width: 400
                selectedIso: "2026-01-30"
                onPicked: iso => harness.picked.push(iso)
            }
        }
    }
    function unmade() { return []; }
    function type(key) {
        pointer.keyClick(key);
        const at = content.Window.activeFocusItem;
        harness.said.keys.push([at.Accessible.name, harness.rings(content, []).filter(ring => ring.holder === at).length]);
    }
    readonly property var steps: [
        () => { harness.said.keys = []; month.show("2026-01-30"); month.focusDay("2026-01-30"); },
        () => [Qt.Key_Right, Qt.Key_Right, Qt.Key_Up, Qt.Key_Down, Qt.Key_Left, Qt.Key_End, Qt.Key_Home].forEach(harness.type),
        () => { month.show("2026-01-31"); },
        () => { harness.said.keys.push("month"); month.focusDay("2026-01-31"); [Qt.Key_PageDown, Qt.Key_PageUp, Qt.Key_Return].forEach(harness.type); },
        () => harness.say("stops", harness.under(month, item => /^\\w+, \\d+ \\w+ \\d{4}$/.test(item.Accessible.name) && item.activeFocusOnTab).map(item => item.Accessible.name)),
        () => { pointer.mouseClick(harness.day("15")); harness.say("clicked", [harness.picked, harness.rings(content, []).length]); harness.say("keys", harness.said.keys); },
        () => {
            pointer.mouseClick(slider);
            const clicked = [slider.activeFocus, slider.focusRing.shown];
            pointer.keyClick(Qt.Key_Backtab);
            pointer.keyClick(Qt.Key_Tab);
            const tabbed = [slider.activeFocus, slider.focusRing.shown];
            pointer.mouseClick(slider);
            harness.say("slider", [clicked, tabbed, [slider.activeFocus, slider.focusRing.shown]]);
        }
    ]
    function under(item, wanted) { return (wanted(item) ? [item] : []).concat(...[...item.children].map(child => harness.under(child, wanted))); }
    function day(name, item) {
        item = item ?? content;
        return item.day === name && item.isToday >= 0 ? item : item.children.map(child => harness.day(name, child)).find(found => found) ?? null;
    }
}
'''))


class CalendarKeysTest(names.DemoNamesHarness):
    SHELL = CALENDAR
    CONFIG = names.merged(names.DEMO, {'bar': {'googleCalendar': {'caldavUrl': 'https://calendar.invalid/me/'}}})

    def test_the_arrows_move_by_a_day_and_a_week_on_into_the_next_month_the_ring_on_the_day(self):
        self.assertEqual(self.values['keys'], [
            ['Saturday, 31 January 2026', 1], ['Sunday, 1 February 2026', 1], ['Sunday, 25 January 2026', 1], ['Sunday, 1 February 2026', 1],
            ['Saturday, 31 January 2026', 1], ['Sunday, 1 February 2026', 1], ['Monday, 26 January 2026', 1], 'month',
            ['Saturday, 28 February 2026', 1], ['Wednesday, 28 January 2026', 1], ['Wednesday, 28 January 2026', 1]])

    def test_the_days_the_keys_left_are_no_stops(self):
        self.assertEqual(self.values['stops'], ['Wednesday, 28 January 2026'])

    def test_enter_and_a_click_pick_the_day_and_the_click_leaves_no_ring(self):
        self.assertEqual(self.values['clicked'], [['2026-01-28', '2026-01-15'], 0])

    def test_a_slider_wears_the_ring_for_the_keys_and_not_for_a_click(self):
        self.assertEqual(self.values['slider'], [[True, False], [True, True], [True, False]])


if __name__ == '__main__':
    unittest.main()
