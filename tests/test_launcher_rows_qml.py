#!/usr/bin/env python3
"""The launcher's result rows (modules/common/widgets/SearchItem.qml), the Pixel's search at the desktop's compact
density (DESIGN.md, "Visual language"): 48 tall for one line and 64 for two, a result's kind under its name unless
its section's heading says it or it is an app, and a group's corners (round at its ends, small between its rows,
the one Enter opens keeping them, in the selected fill), and the list's sections: a heading over a group that has one, a gap
between groups; the field's hint, whole in English and Spanish, and two apps whose names start the same, told apart. In isolated, offscreen Quickshell.

Run with: python3 tests/run.py launcher_rows
"""
import json
import unittest

from shell_harness import ShellHarnessTest, SOURCE
from test_shell_picker_qml import SERVICE_STUBS

HARNESS = '''//@ pragma UseQApplication
//@ pragma Env QT_QUICK_CONTROLS_STYLE=Basic

import qs.modules.common.models
import qs.modules.common.widgets
import QtQuick
import Quickshell

ShellRoot {
    id: harnessRoot

    Component {
        id: resultComp
        LauncherSearchResult {}
    }
    Component {
        id: rowComp
        SearchItem {
            horizontalMargin: 8
        }
    }
    function log(name, value) {
        console.log("TEST " + name + ": " + JSON.stringify(value));
    }
    function row(entry, place) {
        return rowComp.createObject(null, Object.assign({entry: entry, query: ""}, place ?? {}));
    }
    function corners(item) {
        return [item.background.topLeftRadius, item.background.topRightRadius,
                item.background.bottomLeftRadius, item.background.bottomRightRadius];
    }

    Timer {
        interval: 1500
        running: true
        onTriggered: {
            const app = resultComp.createObject(null, {type: "App", isApp: true, name: "Files", iconName: "folder",
                iconType: LauncherSearchResult.IconType.System});
            const film = resultComp.createObject(null, {name: "Night Train", type: "Film · 1977", section: "Library",
                iconName: "movie", iconType: LauncherSearchResult.IconType.Material});
            const action = resultComp.createObject(null, {name: ">todo", section: "Actions",
                iconName: "settings_suggest", iconType: LauncherSearchResult.IconType.Material});
            const web = resultComp.createObject(null, {name: "night", type: "Web search",
                iconName: "travel_explore", iconType: LauncherSearchResult.IconType.Material});
            const emoji = resultComp.createObject(null, {name: "crescent moon", type: "Emoji", section: "Emoji",
                iconName: "🌙", iconType: LauncherSearchResult.IconType.Text});
            harnessRoot.log("rows", [app, film, action, web, emoji].map(entry => {
                const item = harnessRoot.row(entry);
                return [entry.name, item.implicitHeight, item.subtitle];
            }));
            harnessRoot.log("between", harnessRoot.corners(harnessRoot.row(app, {first: false, last: false})));
            harnessRoot.log("group top", harnessRoot.corners(harnessRoot.row(app, {first: true, last: false})));
            harnessRoot.log("group bottom", harnessRoot.corners(harnessRoot.row(app, {first: false, last: true})));
            harnessRoot.log("current", harnessRoot.corners(harnessRoot.row(app, {first: false, last: false, current: true})));
            console.log("TEST load ok: true");
            Qt.quit();
        }
    }
}
'''


# The search in a window, so its list builds its rows; the action prefix lists the launcher's actions and the
# command, math and web rows after them, and no app
LIST_HARNESS = '''//@ pragma UseQApplication
//@ pragma Env QT_QUICK_CONTROLS_STYLE=Basic

import qs.modules.common
import qs.modules.ii.overview
import qs.services
import QtQuick
import Quickshell

ShellRoot {
    id: harnessRoot

    FloatingWindow {
        visible: true
        implicitWidth: 600
        implicitHeight: 800
        SearchWidget {
            id: searchWidget
        }
    }
    function rows(item, out) {
        for (const child of item.children ?? []) {
            if (child.hasOwnProperty("startsGroup"))
                out.push([child.index, child.modelData.section === "Actions", child.heading, child.startsGroup]);
            harnessRoot.rows(child, out);
        }
        return out;
    }
    Timer {
        interval: 1500
        running: true
        onTriggered: {
            LauncherSearch.query = Config.options.search.prefix.action;
            shown.start();
        }
    }
    Timer {
        id: shown
        interval: 500
        onTriggered: {
            console.log("TEST rows: " + JSON.stringify(harnessRoot.rows(searchWidget, []).sort((a, b) => a[0] - b[0])));
            console.log("TEST load ok: true");
            Qt.quit();
        }
    }
}
'''


# Two apps for any words, the first with a shortcut of its own, and what they launched
APP_SEARCH_STUB = '''pragma Singleton
import QtQuick
import Quickshell
Singleton {
    property var launched: []
    function app(name, actions) {
        return {id: name, name: name, icon: "folder", comment: "", genericName: "", keywords: [], runInTerminal: false,
                command: [], execute: () => launched.push(name), actions: actions};
    }
    function fuzzyQuery(search) {
        if (!search)
            return [];
        return [app("Files", [{name: "New Window", icon: "window-new", runInTerminal: false, command: [],
                               execute: () => launched.push("Files: New Window")}]),
                app("Fonts", [])];
    }
}
'''

APPS_HARNESS = LIST_HARNESS.replace(
    'LauncherSearch.query = Config.options.search.prefix.action;', 'LauncherSearch.query = "f";').replace(
    '''            console.log("TEST load ok: true");''', '''            console.log("TEST cells: " + JSON.stringify(harnessRoot.cells(searchWidget, [])));
            harnessRoot.rows(searchWidget, []);
            searchWidget.openSelected(); // what Enter in the field does
            console.log("TEST launched: " + JSON.stringify(AppSearch.launched));
            console.log("TEST load ok: true");''').replace(
    '''    function rows(item, out) {''', '''    property var first
    function labelled(item, text) {
        for (const child of item.children ?? []) {
            if (child.text === text)
                return child;
            const found = harnessRoot.labelled(child, text);
            if (found)
                return found;
        }
        return null;
    }
    function cells(item, out) {
        for (const child of item.children ?? []) {
            if (child.hasOwnProperty("entry") && !child.hasOwnProperty("first")) {
                // How far in from the tile its name and icon sit: left, right, top (the icon), bottom (the name's baseline, where its letters stand)
                const name = harnessRoot.labelled(child, child.entry.name);
                const at = name.mapToItem(child, 0, 0);
                const icon = name.parent.children[0].mapToItem(child, 0, 0);
                const surface = child.children.find(c => c.hasOwnProperty("contentRadius"));
                out.push([child.entry.name, child.current, [Math.round(at.x), Math.round(child.width - at.x - name.width),
                          Math.round(icon.y), Math.round(child.height - at.y - name.baselineOffset)], surface.radius]);
            }
            harnessRoot.cells(child, out);
        }
        return out;
    }
    function rows(item, out) {''').replace(
    '''            if (child.hasOwnProperty("startsGroup"))
                out.push([child.index, child.modelData.section === "Actions", child.heading, child.startsGroup]);''',
    '''            if (child.hasOwnProperty("startsGroup")) {
                out.push([child.index, child.modelData.apps ? child.modelData.apps.map(app => app.name) : child.modelData.name,
                          child.heading, child.startsGroup]);
                if (child.index === 0)
                    harnessRoot.first = child;
            }''')


class LauncherHarness(ShellHarnessTest):
    harness = HARNESS

    def setUp(self):
        super().setUp()
        services = self.config / 'services'
        for name in ('ShellPicker.qml', 'LauncherSearch.qml', 'AppSearch.qml'):
            (services / name).write_text((SOURCE / 'services' / name).read_text())
        for name, stub in SERVICE_STUBS.items():
            (services / name).write_text(stub)
        (self.config / 'shell.qml').write_text(self.harness)


class LauncherSectionsTest(LauncherHarness):
    harness = LIST_HARNESS

    def test_a_heading_over_each_group_that_has_one(self):
        rows = json.loads(self.run_harness()['rows'])
        actions = [row for row in rows if row[1]]
        others = [row for row in rows if not row[1]]
        self.assertTrue(actions and others, rows)
        self.assertEqual(actions[0][2:], ['Actions', True], 'the actions open under their heading')
        self.assertEqual([row[2:] for row in actions[1:]], [['', False]] * (len(actions) - 1), 'one heading a group')
        self.assertEqual(others[0][2:], ['', True], 'run, calculate and search are a group of their own, unheaded')
        self.assertEqual([row[2:] for row in others[1:]], [['', False]] * (len(others) - 1))


class LauncherAppsTest(LauncherHarness):
    harness = APPS_HARNESS

    def setUp(self):
        super().setUp()
        (self.config / 'services' / 'AppSearch.qml').write_text(APP_SEARCH_STUB)

    def test_apps_come_first_as_icons_and_the_top_ones_shortcuts_after(self):
        values = self.run_harness()
        rows = json.loads(values['rows'])
        self.assertEqual(rows[0], [0, ['Files', 'Fonts'], '', True], 'the apps are one grid at the top')
        self.assertEqual(rows[1], [1, 'New Window', 'Files', True], 'the top app\'s shortcuts under its name')
        self.assertEqual(rows[2][2:], ['', True], 'then run, calculate and search, a group of their own')
        cells = json.loads(values['cells'])
        self.assertEqual([cell[:2] for cell in cells], [['Files', True], ['Fonts', False]], 'Enter\'s target is marked')
        # The Pixel's search tile: its icon and name 11.5 dp in from its sides and top, under a 20 dp corner; under the
        # name's baseline more, so a lowercase name with no descender doesn't read tighter than the top
        for (left, top, right, bottom), corner in (cell[2:] for cell in cells):
            self.assertEqual([left, top, right, corner], [12, 12, 12, 20], 'the name inside the tile\'s padding, as the icon')
            self.assertGreater(bottom, 12, 'the room under the name\'s letters reads as the top\'s 12')
        self.assertEqual(json.loads(values['launched']), ['Files'], 'Enter opens the first app')


# What the field says before typing, and how each app's name shows: its lines, whole
NAMES_HARNESS = APPS_HARNESS.replace('''            LauncherSearch.query = "f";''', '''            const field = harnessRoot.fields(searchWidget, [])[0];
            hint.text = field.placeholderText;
            hint.font = field.font;
            console.log("TEST hint: " + JSON.stringify([field.placeholderText, hint.width, field.width - field.leftPadding - field.rightPadding]));
            LauncherSearch.query = "f";''').replace('''    property var first
''', '''    property var first
    TextMetrics { id: hint }
    function fields(item, out) {
        for (const child of item.children ?? []) {
            if (child.placeholderText !== undefined)
                out.push(child);
            harnessRoot.fields(child, out);
        }
        return out;
    }
''').replace('''            console.log("TEST cells: "''', '''            console.log("TEST names: " + JSON.stringify(["LibreOffice Writer", "LibreOffice Calc"].map(name => {
                const shown = harnessRoot.labelled(searchWidget, name);
                return [shown.truncated, shown.contentWidth <= shown.width + 1];
            })));
            console.log("TEST cells: "''')


class LauncherWordsTest(LauncherHarness):
    harness = NAMES_HARNESS
    LANGUAGE = 'en_US'
    HINT = 'Search or run'

    def setUp(self):
        super().setUp()
        (self.config / 'services' / 'AppSearch.qml').write_text(
            APP_SEARCH_STUB.replace('"Files"', '"LibreOffice Writer"').replace('"Fonts"', '"LibreOffice Calc"'))

    def test_the_hint_fits_and_names_that_start_the_same_are_whole(self):
        values = self.run_harness()
        hint, wide, room = json.loads(values['hint'])
        self.assertEqual(hint, self.HINT)
        self.assertLessEqual(wide, room)
        self.assertEqual(json.loads(values['names']), [[False, True], [False, True]])


class LauncherWordsInSpanishTest(LauncherWordsTest):
    LANGUAGE = 'es_ES'
    HINT = 'Busca o lanza'


class LauncherRowsTest(LauncherHarness):

    def test_rows_take_the_pixels_density_and_corners(self):
        values = {key: json.loads(value) for key, value in self.run_harness().items() if key != 'load ok'}
        self.assertEqual(values['rows'], [['Files', 48, ''], ['Night Train', 64, 'Film · 1977'],
                                          ['>todo', 48, ''], ['night', 64, 'Web search'],
                                          ['crescent moon', 48, '']], 'a kind its heading says is not said again')
        self.assertEqual(values['between'], [4, 4, 4, 4])
        self.assertEqual(values['group top'], [20, 20, 4, 4])
        self.assertEqual(values['group bottom'], [4, 4, 20, 20])
        self.assertEqual(values['current'], [4, 4, 4, 4], 'the one Enter opens keeps its place\'s corners')


if __name__ == '__main__':
    unittest.main()
