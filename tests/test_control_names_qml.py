#!/usr/bin/env python3
"""Every control has a name for a screen reader: each surface is opened in isolated, offscreen Quickshell
(tests/shell_harness.py) on the demo's invented data, and every control it shows (a button, a switch, a slider, a field,
whatever Tab stops at or a click acts on) must say what it is in Accessible.name, never by its icon's name. No screen
reader is turned on: the names are read off the items, as Qt hands them to one.
Run with: python3 tests/run.py control_names
"""
import json
import os
import re
import unittest
from pathlib import Path
from unittest import mock

import test_session_screen_qml as session
import test_welcome_qml as welcome
from shell_harness import SOURCE, ShellHarnessTest, merged
from test_bar_positions_qml import BATTERY_STUB
from test_bar_regroup_qml import TRAY_STUB
from test_page_buttons_qml import HEAD, DemoHarness

# The demo's settings, every module on
DEMO = merged(json.loads((Path(__file__).resolve().parents[1] / 'demo/fork.json').read_text()), {'updates': {'enableCheck': False}})
IMPORTS = 'import QtQuick.Templates as T\n'
# What a screen reader is told of the controls under an item. A MouseArea with the hand is what a click acts on where no
# button is; one inside a control is that control's own.
READ = '''
    function kind(item) {
        return String(item).split(/_QML|\\\\(/)[0];
    }
    function isControl(item) {
        return item instanceof T.AbstractButton || item instanceof T.Slider || item instanceof T.ComboBox || item instanceof T.SpinBox
            || item instanceof TextInput || item instanceof TextEdit || item.activeFocusOnTab
            || item.Accessible.role !== Accessible.NoRole;
    }
    // One over named controls that do nothing by themselves (Edit tiles' tiles) takes every button, and is no control
    function isClicked(item) {
        return item instanceof MouseArea && item.enabled && item.cursorShape === Qt.PointingHandCursor && (item.acceptedButtons & Qt.LeftButton)
            && item.acceptedButtons !== Qt.AllButtons;
    }
    // Icon names a glyph draws: a name made of one is the icon read out
    function glyphs(item, found) {
        if (item.iconSize !== undefined && typeof item.text === "string")
            found.push(item.text);
        for (const child of item.children)
            reader.glyphs(child, found);
        return found;
    }
    function where(item, top) { // The types it is in, from the nearest, to find it by
        const path = [reader.kind(item)];
        for (let node = item.parent; node && node !== top && path.length < 6; node = node.parent)
            if (!/^QQuick/.test(reader.kind(node)))
                path.push(reader.kind(node));
        return path.join(" < ") + " " + JSON.stringify(reader.glyphs(item, [])) + (item.objectName ? " #" + item.objectName : "");
    }
    // A click of its own inside a control: smaller than it, as a button's own area covers the button
    function isInner(item, owner) {
        return reader.isClicked(item) && item.width * item.height < 0.9 * owner.width * owner.height;
    }
    // Off itself or in something off: a MouseArea in a button says it is on
    function isOff(item) {
        return !item.enabled || !!item.parent && reader.isOff(item.parent);
    }
    // Whether a screen reader's press on it does something while it is off
    function pressedOff(item) {
        let presses = 0;
        const count = () => presses++;
        const does = ["clicked", "activated"].map(name => item[name]).filter(signal => typeof signal?.connect === "function");
        does.forEach(signal => signal.connect(count));
        item.Accessible.pressAction();
        does.forEach(signal => signal.disconnect(count));
        return presses > 0;
    }
    // What is under `top`: controls seen, those with no name or an icon's, the names, by name whether each switch is on,
    // the name, the place and the surface (a card of the bar's is its own) of each that a click acts on, those a
    // press works on while they are off, and by name whether each one of a list to pick from is chosen
    function read(top) {
        let seen = 0, cards = 0;
        const nameless = [], names = [], switches = {}, acting = [], off = [], picks = {};
        const walk = (item, owner, surface) => {
            if (!item.visible || item.opacity === 0)
                return;
            if (item.hoverTarget !== undefined)
                surface = ++cards;
            const control = reader.isControl(item);
            if ((control || (owner ? reader.isInner(item, owner) : reader.isClicked(item))) && item.width > 0 && item.height > 0) {
                const hidden = item.Accessible.ignored;
                const stop = item.activeFocusOnTab || (item.focusPolicy & Qt.TabFocus);
                seen += hidden ? 0 : 1;
                const name = item.Accessible.name;
                if (!hidden)
                    names.push(name);
                if ([Accessible.Switch, Accessible.CheckBox].includes(item.Accessible.role))
                    switches[name] = item.Accessible.checked;
                if (item.Accessible.selectable)
                    picks[name] = item.Accessible.selected;
                if (!hidden && item.enabled && (item instanceof T.AbstractButton || item instanceof MouseArea && item.Accessible.role !== Accessible.StaticText))
                    acting.push([name, reader.where(item, top), surface]);
                if (reader.isOff(item) && reader.pressedOff(item))
                    off.push(reader.where(item, top));
                if (hidden ? stop : name.trim().length === 0 || /undefined|null|<\\\\/?[a-z]/.test(name) || (/_/.test(name) && reader.glyphs(item, []).includes(name)))
                    nameless.push(reader.where(item, top) + (hidden ? " hidden, though Tab stops at it" : name ? " says " + name : ""));
            }
            for (const child of item.children)
                walk(child, control ? item : owner, surface);
        };
        walk(top, null, 0);
        return [seen, nameless, names, switches, acting, off, picks];
    }
'''.replace('\\\\', '\\')


def with_reader(shell, name='harness'):
    """`shell`'s root (its id `name`) gets READ's functions, and the types they ask about"""
    shell = shell.replace('import QtQuick\n', 'import QtQuick\n' + IMPORTS, 1)
    return shell[:shell.rindex('}')] + READ.replace('reader.', name + '.') + '}\n'


# Two controls of a surface may share a name where they do the same: a work, a document or an event in two of its lists,
# or a field and the button in it
SAME = re.compile(r'< (VideoRow|DocumentRow|EntryRow|EventRow|Field)\b|< CoverRow <.* (Watch|Read)Tab|#libraryCover$')


class NamesHarness:
    """What every surface's test asserts of the pages its harness read, by page."""

    def assert_named(self, least):
        for page, (seen, nameless, names, _, acting, off, *_) in self.pages.items():
            with self.subTest(page=page, what='pressed while off'):
                self.assertEqual(off, [])
            with self.subTest(page=page, what='told apart'):
                alike = {}
                for name, where, surface in acting:
                    alike.setdefault((surface, name), []).append(where)
                found = [f'{name}: {" | ".join(where)}' for (_, name), where in alike.items() if len(where) > 1 and not all(map(SAME.search, where))]
                self.assertEqual(found, [], 'two controls with one name:\n' + '\n'.join(found))
            with self.subTest(page=page):
                self.assertEqual([name for name in names if name.strip() and not any(map(str.isalpha, name))], [], 'a glyph or a number alone says nothing')
                self.assertGreaterEqual(seen, least.get(page, 1), 'too few controls: the page never showed')
                if nameless:
                    self.fail(f'{len(nameless)} of {seen} controls have no name:\n' + '\n'.join(nameless))


class DemoNamesHarness(NamesHarness, DemoHarness):
    CONFIG = DEMO

    def assert_no_qml_errors(self, output):
        super().assert_no_qml_errors('\n'.join(line for line in output.splitlines() if 'JSON.parse' not in line))


STEP = '''
    property var pages: ({})
    function each(list, steps) { return [].concat(...list.map(steps)); }
    function note(page, top) {
        harness.pages[page] = harness.read(top);
    }
'''

BAR = HEAD.replace('import qs.modules.ii.sidebarLeft\nimport qs.modules.ii.sidebarRight\n', 'import qs.modules.ii.bar\n') + STEP + '''
    readonly property Item bar: loader.item
    FloatingWindow {
        implicitWidth: 2560
        implicitHeight: 1400
        Loader {
            id: loader
            active: Config.ready
            sourceComponent: CalmBar {
                width: 2560
                height: Appearance.sizes.barHeight
            }
        }
    }
    function unmade() { return harness.bar ? [] : ["bar"]; }
    readonly property var steps: [
        () => {}, () => {}, () => {}, () => {}, () => {}, () => {},
        () => { harness.note("bar", harness.bar); harness.say("pages", harness.pages); }
    ]
}
'''


class BarNamesTest(DemoNamesHarness):
    """The bar with each pill on, and its cards, all up at once (stand-ins for their windows)."""
    SHELL = with_reader(BAR)
    SCREEN_WIDTH = 2560
    CONFIG = merged(DEMO, {'bar': {'updates': {'enable': True}, 'weather': {'enable': True, 'enableGPS': False},
                                   'utilButtons': {name: True for name in ('showColorPicker', 'showMicToggle', 'showKeyboardToggle', 'showDarkModeToggle')}}})

    def install_services(self):
        super().install_services()
        self.stub_bar_popups()
        services = self.config / 'services'
        (services / 'TrayService.qml').write_text(TRAY_STUB)
        (services / 'Battery.qml').write_text(BATTERY_STUB)
        apps = {'apps': [{'key': f'scope:{memory}', 'name': 'chrome', 'appId': 'chrome', 'memory': memory, 'cpu': 1, 'endable': True}
                         for memory in (1283286, 1283200, 967124)]}  # Not this machine's: the same app, three times, two of them 1.2 GB
        (self.config / 'scripts/resources/apps.py').write_text(f'print({json.dumps(apps)!r})\n')
        for name in ('SysTray.qml', 'SysTrayItem.qml'):
            path = self.config / 'modules/ii/bar' / name
            path.write_text(path.read_text().replace('required property SystemTrayItem', 'required property var'))

    def assert_no_qml_errors(self, output):  # What a card says of a source it has none of is not this test's
        pass

    def test_every_pill_and_every_control_in_its_card_has_a_name(self):
        self.pages = self.values['pages']
        self.assert_named({'bar': 60})
        self.assertEqual({name for name in self.pages['bar'][2] if name.startswith('End, ')},
                         {'End, chrome, 1.2 GB, 1 of 2', 'End, chrome, 1.2 GB, 2 of 2', 'End, chrome, 944 MB'}, 'the same app, in each Resources card')

    def test_a_pill_says_what_it_is_and_what_it_shows(self):
        names = self.values['pages']['bar'][2]
        for said in (r'Updates, \d+', r'Right sidebar\b.*', r'Battery, \d+%', r'Workspace, \d+', r'Clock, \d+:\d+.*', r'Resources, Memory \d+%(, Swap \d+%)?(, CPU \d+%)?'):
            with self.subTest(said=said):
                self.assertTrue([name for name in names if re.fullmatch(said, name)], names[:40])



LEFT = HEAD.replace('import qs.modules.ii.sidebarRight\n', '') + STEP + '''
    FloatingWindow {
        implicitWidth: 745
        implicitHeight: 1000
        HomeSidebarContent {
            id: content
            scopeRoot: harness
        }
    }
    readonly property var tabs: ["read", "watch", "photos", "documents", "home", "github"]
    function page(tab) {
        const find = item => item.objectName === "page-" + tab ? item : item.children.map(find).find(found => found) ?? null;
        return find(content);
    }
    function unmade() { return harness.tabs.filter(tab => !harness.page(tab)?.item); }
    readonly property var steps: [
        () => {}, ...harness.each(harness.tabs, tab => [() => LeftSidebar.open(tab), () => {}, () => harness.note(tab, content)]),
        () => GithubPull.open(Github.ownPrs[0]), () => {}, () => harness.note("a pull request", content),
        () => { LeftSidebar.open("home"); ForkConfig.options.bar.homeAssistant.dashboardPath = ""; }, () => {}, () => harness.note("home with no dashboard", content),
        () => { LeftSidebar.open("documents"); harness.page("documents").item.openDocument(Documents.waiting[0]); }, () => {}, () => {}, () => harness.note("a document", content),
        () => harness.page("documents").item.edit(), () => {}, () => harness.note("a document being edited", content),
        ...harness.each(["correspondent", "tags"], name => [() => harness.page("documents").item.pick(name), () => {}, () => harness.note(name + " to pick", content),
            () => harness.page("documents").item.closePicker(true), () => {}]),
        () => { LeftSidebar.open("read"); harness.page("read").item.openCollections(); }, () => {}, () => harness.note("collections", content),
        () => harness.say("pages", harness.pages)
    ]
}
'''


class LeftSidebarNamesTest(DemoNamesHarness):
    """Each tab of the left sidebar but Music, which has its own run."""
    SHELL = with_reader(LEFT)
    CONFIG = merged(DEMO, {'library': {'music': False}})  # The demo's Music tab keeps a harness busy for seconds at a time

    def test_every_control_of_each_tab_has_a_name(self):
        self.pages = self.values['pages']
        self.assert_named({'read': 10, 'watch': 15, 'photos': 8, 'documents': 10, 'a document': 8, 'a document being edited': 13, 'correspondent to pick': 12, 'tags to pick': 12, 'github': 8})

    def test_a_pickers_row_says_whether_it_is_chosen(self):
        for page in ('correspondent to pick', 'tags to pick'):
            with self.subTest(page=page):
                self.assertEqual(set(self.values['pages'][page][6].values()), {True, False})


MUSIC = LEFT.replace('["read", "watch", "photos", "documents", "home", "github"]', '["music"]').replace(
    LEFT[LEFT.index('        () => GithubPull.open'):LEFT.index('        () => harness.say("pages"')], '''
        ...harness.each(["albums", "songs", "sets"], section => [() => { Music.section = section; Music.search(""); }, () => {}, () => harness.note(section, content)]),
        () => { Music.section = "playlists"; Music.openPlaylist(Music.playlists[0].id); }, () => {}, () => harness.note("a playlist", content),
''')


class MusicNamesTest(DemoNamesHarness):
    SHELL = with_reader(MUSIC)

    def test_every_control_of_the_music_tab_has_a_name(self):
        self.pages = self.values['pages']
        self.assert_named({'music': 8, 'albums': 8, 'songs': 8, 'sets': 5, 'a playlist': 8})


RIGHT = HEAD.replace('import qs.modules.ii.sidebarLeft\n', '') + STEP + '''
    FloatingWindow {
        implicitWidth: 505
        implicitHeight: 1100
        SidebarRightContent {
            id: content
            anchors.fill: parent
        }
    }
    function unmade() { return []; }
    function having(item, name) {
        if (!item.visible)
            return null;
        return item[name] !== undefined ? item : item.children.map(child => harness.having(child, name)).find(found => found) ?? null;
    }
    function named(item, name) {
        return !item.visible ? null : item.Accessible.name === name ? item : item.children.map(child => harness.named(child, name)).find(found => found) ?? null;
    }
    function switchOf(item) {
        return !item.visible ? null : item instanceof StyledSwitch ? item : item.children.map(harness.switchOf).find(found => found) ?? null;
    }
    readonly property var steps: [
        () => { GlobalStates.sidebarRightOpen = true; Persistent.states.sidebar.bottomGroup.tab = 0; }, () => {},
        () => harness.note("calendar", content),
        () => GoogleCalendar.calendars = [{ address: "/me/personal/", name: "Personal", writable: true }],
        () => harness.find(content, "newEvent").click(), () => {}, () => harness.note("a new event", content),
        () => Persistent.states.sidebar.bottomGroup.tab = 1, () => {}, () => harness.note("to do", content),
        () => {
            const step = (text, done) => `<li data-checked="${done}" data-type="taskItem"><p>${text}</p></li>`;
            Vikunja.list = Vikunja.list.map((task, at) => at ? task : Object.assign({}, task, { description: `<ul data-type="taskList">${step("Call", true)}${step("Pay", false)}</ul>` }));
            harness.having(content, "showAddDialog").openDetail(Vikunja.list[0].id);
        }, () => {}, () => harness.note("a task", content),
        () => harness.named(content, "Pay").Accessible.pressAction(), () => {}, () => harness.note("its step pressed", content),
        () => harness.back(), () => harness.having(content, "showAddDialog").openAddDialog(), () => {}, () => harness.note("a new task", content),
        () => Persistent.states.sidebar.bottomGroup.tab = 2, () => {}, () => harness.note("timer", content),
        ...harness.each(["wifi", "bluetooth", "audioOutput", "audioInput", "nightLight", "edit"], detail => [
            () => content.openDetail(detail), () => {}, () => harness.note(detail, content), () => content.showTiles(true)]),
        () => content.openDetail("nightLight"), () => {},
        () => {
            const plate = harness.switchOf(content).row, said = [plate.Accessible.checked];
            plate.Accessible.checked = !said[0]; // As Qt writes the button's own over it when a reader starts
            said.push(plate.Accessible.checked);
            plate.Accessible.pressAction();
            harness.say("a switch row", said.concat(plate.Accessible.checked));
        },
        () => harness.say("pages", harness.pages)
    ]
}
'''


class RightSidebarNamesTest(DemoNamesHarness):
    SHELL = with_reader(RIGHT)
    CONFIG = merged(DEMO, {'sidebar': {'quickSliders': {'enable': True, 'showMic': True, 'showVolume': True, 'showBrightness': True}},
                           'bar': {'googleCalendar': {'caldavUrl': 'https://calendar.invalid/me/'}}})

    def test_every_control_of_each_page_has_a_name(self):
        self.pages = self.values['pages']
        self.assert_named({'calendar': 60, 'to do': 20, 'timer': 15})
        self.assertIn('Title', self.pages['a new event'][2])

    def test_a_row_that_is_a_switch_says_whether_it_is_on_and_a_press_flips_it(self):
        at_first, once_qt_wrote_its_own, pressed = self.values['a switch row']
        self.assertEqual(once_qt_wrote_its_own, at_first)
        self.assertEqual(pressed, not at_first)
        self.assertIn('Automatic', ' '.join(self.values['pages']['nightLight'][3]))

    def test_a_tasks_step_says_whether_it_is_ticked_and_a_press_ticks_it(self):
        pages = self.values['pages']
        self.assertEqual(pages['a task'][3], {'Call': True, 'Pay': False})
        self.assertEqual(pages['its step pressed'][3], {'Call': True, 'Pay': True})


# The on-screen keyboard, its window an ordinary one. No key reaches ydotool, which would type in the user's session.
KEYBOARD = HEAD.replace('import qs.modules.ii.sidebarLeft\nimport qs.modules.ii.sidebarRight\n', 'import qs.modules.ii.onScreenKeyboard\n') + STEP + '''
    OnScreenKeyboard { id: osk }
    readonly property Item content: osk.shown?.contentItem ?? null
    function unmade() { GlobalStates.oskOpen = true; return harness.content ? [] : ["keyboard"]; }
    function named(name) {
        const find = item => item.visible && item.Accessible.name === name ? item : item.children.map(find).find(found => found) ?? null;
        return find(harness.content);
    }
    readonly property var steps: [
        () => harness.note("keyboard", content),
        () => { Ydotool.shiftMode = 1; harness.note("keyboard with Shift", content); Ydotool.shiftMode = 0; },
        () => {
            Ydotool.log = [];
            harness.named("Pin").click();
            harness.named("q").click();
            harness.say("pressed", [osk.pinned, harness.named("Pin").Accessible.checked, Ydotool.log]);
            pointer.mouseClick(harness.named("Pin"));
            pointer.mouseClick(harness.named("w"));
            harness.say("clicked", [osk.pinned, Ydotool.log]);
        },
        () => { harness.named("Hide").click(); harness.say("hidden", !GlobalStates.oskOpen); harness.say("pages", harness.pages); }
    ]
}
'''
YDOTOOL = '''pragma Singleton
import Quickshell
Singleton {
    property int shiftMode: 0
    property list<int> shiftKeys: [42, 54]
    property var log: []
    function releaseAllKeys() {}
    function releaseShiftKeys() { shiftMode = 0; }
    function press(keycode) { log.push(`${keycode} down`); }
    function release(keycode) { log.push(`${keycode} up`); }
}
'''


class KeyboardNamesTest(DemoNamesHarness):
    SHELL = with_reader(KEYBOARD)

    def install_services(self):
        super().install_services()
        (self.config / 'services/Ydotool.qml').write_text(YDOTOOL)
        path = self.config / 'modules/ii/onScreenKeyboard/OnScreenKeyboard.qml'
        lines = [line for line in path.read_text().splitlines() if not re.search(r'WlrLayershell\.|exclusiveZone:|GlobalFocusGrab\.', line)]
        text = '\n'.join(lines).replace('PanelWindow {', 'FloatingWindow {', 1).replace('    property bool pinned:', '    readonly property var shown: oskLoader.item\n    property bool pinned:', 1)
        text = re.sub(r'\n +anchors \{\n +bottom: true.*?\}|\n +mask: Region \{.*?\}', '', text, flags=re.S)
        path.write_text(text)

    def assert_no_qml_errors(self, output):
        pass

    def test_every_key_says_what_it_types(self):
        self.pages = self.values['pages']
        for page in self.pages.values():  # A key is its character, and its two Shifts, Ctrls and Alts do the same
            page[2] = [name for name in page[2] if len(name) > 1]
            page[4] = [said for said in page[4] if said[0] not in ('Shift', 'Ctrl', 'Alt')]
        self.assert_named({'keyboard': 60})

    def test_a_key_says_what_it_types_with_shift_on(self):
        plain, shifted = ({name for name, *_ in self.values['pages'][page][4]} for page in ('keyboard', 'keyboard with Shift'))
        self.assertLessEqual({'q', '1', ';'}, plain)
        self.assertLessEqual({'Q', '!', ':'}, shifted)

    def test_a_screen_readers_press_is_a_key_down_and_up_once_as_a_click_is(self):
        self.assertEqual(self.values['pressed'], [True, True, ['16 down', '16 up']])
        self.assertEqual(self.values['clicked'], [False, ['16 down', '16 up', '17 down', '17 up']])
        self.assertTrue(self.values['hidden'])


# What a press does, however it comes: Qt's own way of clicking (a screen reader's press), Enter, Space and the pointer
PRESSES = HEAD.replace('import qs.modules.ii.sidebarLeft\nimport qs.modules.ii.sidebarRight\n', '') + '''
    property var did: []
    FloatingWindow {
        implicitWidth: 400
        implicitHeight: 300
        Column {
            id: content
            RippleButton { id: ripple; objectName: "RippleButton"; buttonText: "a"; downAction: () => harness.did.push("down"); releaseAction: () => harness.did.push("release"); onClicked: harness.did.push("clicked") }
            GroupButton { id: group; objectName: "GroupButton"; buttonText: "a"; downAction: () => harness.did.push("down"); releaseAction: () => harness.did.push("release"); onClicked: harness.did.push("clicked") }
            StyledSlider { id: slider; width: 300; value: 0.5; stepSize: 0.1; onMoved: harness.did.push(Math.round(value * 10)) }
        }
    }
    function unmade() { return []; }
    function ways(button) {
        const said = {};
        for (const [way, press] of Object.entries({
            "a screen reader": () => button.click(),
            "Enter": () => pointer.keyClick(Qt.Key_Return),
            "Space": () => pointer.keyClick(Qt.Key_Space),
            "the pointer": () => pointer.mouseClick(button)
        })) {
            harness.did = [];
            button.forceActiveFocus();
            press();
            said[way] = harness.did.slice().sort();
        }
        return said;
    }
    readonly property var steps: [
        () => {}, () => harness.say("RippleButton", harness.ways(ripple)), () => harness.say("GroupButton", harness.ways(group)),
        () => {
            harness.did = [];
            slider.Accessible.increaseAction();
            slider.Accessible.decreaseAction();
            slider.enabled = false;
            slider.Accessible.increaseAction();
            harness.say("slider", harness.did);
        }
    ]
}
'''


class PressesTest(DemoHarness):
    SHELL = PRESSES
    CONFIG = DEMO

    def test_every_way_of_pressing_a_button_does_what_the_pointer_does_once(self):
        for button in ('RippleButton', 'GroupButton'):
            for way, did in self.values[button].items():
                with self.subTest(button=button, way=way):
                    self.assertEqual(did, ['clicked', 'down', 'release'])

    def test_a_screen_readers_step_on_a_slider_is_a_move(self):
        self.assertEqual(self.values['slider'], [6, 5])


LAUNCHER = HEAD.replace('import qs.modules.ii.sidebarLeft\nimport qs.modules.ii.sidebarRight\n', 'import qs.modules.ii.overview\n') + STEP + '''
    FloatingWindow {
        implicitWidth: 900
        implicitHeight: 1000
        SearchWidget { id: content }
    }
    function unmade() { return []; }
    readonly property var steps: [
        () => { GlobalStates.overviewOpen = true; }, () => harness.note("empty", content),
        ...harness.each(["a", "/", "=2+2", ":moon", "tide"], query => [() => LauncherSearch.query = query, () => {}, () => {}, () => harness.note(query, content)]),
        () => harness.say("pages", harness.pages)
    ]
}
'''


class LauncherNamesTest(DemoNamesHarness):
    SHELL = with_reader(LAUNCHER)

    def test_every_result_and_the_field_have_a_name(self):
        self.pages = self.values['pages']
        self.assert_named({'empty': 3, '/': 6})


SESSION = with_reader(session.NAMES[:session.NAMES.index('            const buttons = ')] + '''
            console.log("TEST pages: " + JSON.stringify({ session: harness.read(harness.content) }));
            console.log("TEST load ok: true");
            Qt.quit();
        }
    ]''' + session.NAMES[session.NAMES.index('    ]\n    StepTimer') + 5:])


class SessionScreenNamesTest(NamesHarness, session.SessionNamesTest):
    """The power screen, its actions and the commands behind them stood in for (test_session_screen_qml)."""
    SHELL = SESSION

    def run_once(self):
        with mock.patch.dict(os.environ, PATH=f'{self.home / "bin"}:{os.environ["PATH"]}'):
            self.pages = json.loads(self.run_harness()['pages'])

    def test_every_button_has_a_name(self):
        self.assert_named({'session': 8})


for inherited in [name for name in dir(session.SessionNamesTest) if name.startswith('test_')]:
    setattr(SessionScreenNamesTest, inherited, None)  # Its layout is test_session_screen_qml's


SETTINGS = (SOURCE / 'settings.qml').read_text()
SETTINGS = with_reader(SETTINGS[:SETTINGS.rindex('}')] + '''
    property var read_: ({})
    property var todo: []
    function subpages(item) {
        return (item.takeBack && item.body ? [item] : []).concat(...item.children.map(child => root.subpages(child)));
    }
    StepTimer {
        interval: 700
        running: Config.ready && pageLoader.item !== null
        onFired: {
            const page = pageLoader.item, name = root.pages[root.currentPage].component.replace(/.*\\/|\\.qml/g, "");
            if (!root.read_[name]) {
                root.read_[name] = root.read(root.contentItem);
                for (const row of root.subpages(page)) { // Each at once, as from the keys
                    page.open(row, true);
                    root.read_[name + " > " + row.title] = root.read(page);
                    page.back(true);
                }
            }
            if (root.currentPage + 1 < root.pages.length) {
                root.showPage(root.currentPage + 1, true);
                return;
            }
            console.log("TEST pages: " + JSON.stringify(root.read_));
            console.log("TEST load ok: true");
            Qt.quit();
        }
    }
}
'''.replace('\\\\', '\\'), 'root')


class SettingsNamesTest(NamesHarness, ShellHarnessTest):
    """Every page of the settings app, and each page a row of theirs opens."""
    SHELL = SETTINGS
    KEPT_SERVICES = ShellHarnessTest.KEPT_SERVICES + ('SystemInfo.qml', 'GoogleCloud.qml')
    LANGUAGE = 'en_US'

    def assert_no_qml_errors(self, output):  # The pages run on stand-ins for the services (test_settings_pages_qml)
        pass

    def run_once(self):
        self.pages = json.loads(self.run_harness()['pages'])

    def test_every_control_has_a_name(self):
        self.assertGreater(len(self.pages), 25)
        self.assert_named({'QuickConfig': 25})

    def test_a_switch_is_one_control_which_says_whether_it_is_on(self):
        switches = {name: on for _, _, _, said, *_ in self.pages.values() for name, on in said.items()}
        self.assertGreater(len(switches), 60)
        self.assertEqual(set(switches.values()), {True, False})


WELCOME = with_reader(welcome.WELCOME[:welcome.WELCOME.rindex('}')] + '''
    StepTimer {
        interval: 700
        running: Config.ready && ForkConfig.ready
        onFired: {
            console.log("TEST pages: " + JSON.stringify({ welcome: root.read(root.contentItem) }));
            console.log("TEST load ok: true");
            Qt.quit();
        }
    }
}
''', 'root')


class WelcomeNamesTest(NamesHarness, ShellHarnessTest):
    SHELL = WELCOME
    KEPT_SERVICES = ShellHarnessTest.KEPT_SERVICES + ('SystemInfo.qml',)
    LANGUAGE = 'en_US'

    def assert_no_qml_errors(self, output):  # It asks programs this harness doesn't stand in for (test_welcome_qml)
        pass

    def run_once(self):
        self.pages = json.loads(self.run_harness()['pages'])

    def test_every_control_has_a_name(self):
        self.assert_named({'welcome': 6})


# Buttons, which take their name from a text, a label or a tip of their own
BUTTONS = ('RippleButton', 'GroupButton', 'PopupButton', 'ConnectedButton', 'FloatingActionButton', 'ToolbarPairedFab', 'BarPill',
           'DockButton', 'QuickToggleButton', 'IconButton', 'MenuEntry', 'DialogListItem', 'StyledSlider')
NAMES = re.compile(r'Accessible\.name|\b(text|buttonText|label|tip|what)\s*:')


def unnamed_buttons(text):
    """The lines of `text` where a button is used (not where one is defined, a file's root) and nothing in it names it"""
    lines = text.split('\n')
    for number, line in enumerate(lines, 1):
        used = re.match(rf'( +)(?:\w+: )?(?:{"|".join(BUTTONS)}) \{{', line)
        if not used:
            continue
        own = [line]
        for inner in lines[number:]:
            if re.match(rf' {{0,{len(used[1])}}}\S', inner):
                break
            if re.match(rf' {{{len(used[1]) + 4}}}\S', inner):  # The button's own properties, not its children's
                own.append(inner)
        if not any(NAMES.search(said) for said in own):
            yield number


class ButtonNamesLintTest(unittest.TestCase):
    """The buttons of the surfaces no test here opens too: the dock, the lock screen, the pickers."""

    def test_every_button_is_given_a_name(self):
        found = [f'{path.relative_to(SOURCE)}:{line}' for path in sorted(SOURCE.rglob('*.qml')) if 'gallery' not in path.parts
                 for line in unnamed_buttons(path.read_text())]
        self.assertEqual(found, [], 'give it a tip (a tooltip and its name), or an Accessible.name in Translation.tr()')

    def test_a_childs_text_is_no_name(self):
        self.assertEqual(list(unnamed_buttons('A {\n    PopupButton {\n        symbol: "x"\n        StyledToolTip {\n            text: "Close"\n'
                                              '        }\n    }\n    PopupButton {\n        tip: "Close"\n    }\n}')), [2])


if __name__ == '__main__':
    unittest.main()
