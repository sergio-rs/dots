#!/usr/bin/env python3
"""The launcher's results from the keyboard (modules/ii/overview/SearchWidget.qml): with a query typed, the keys move
the one Enter opens through the apps' grid and the rows under it, and Enter opens that one. In isolated, offscreen
Quickshell, with the apps stubbed so nothing really starts.

Run with: python3 tests/run.py launcher_keys
"""
import json
import unittest

from test_launcher_rows_qml import APP_SEARCH_STUB, LauncherHarness

HARNESS = '''//@ pragma UseQApplication
//@ pragma Env QT_QUICK_CONTROLS_STYLE=Basic

import qs
import qs.modules.ii.overview
import qs.services
import QtQuick
import QtTest
import Quickshell

ShellRoot {
    id: harnessRoot

    TestCase { id: keys; when: false }

    FloatingWindow {
        visible: true
        implicitWidth: 600
        implicitHeight: 800
        SearchWidget {
            id: searchWidget
        }
    }
    // The name of the one Enter opens: an app's cell or a row marked current
    function current(item) {
        for (const child of item.children ?? []) {
            if (child.hasOwnProperty("entry") && child.visible && child.current)
                return child.entry.name;
            const found = harnessRoot.current(child);
            if (found)
                return found;
        }
        return null;
    }
    property var steps: []
    function press(name, key, modifiers) {
        keys.keyClick(key, modifiers ?? Qt.NoModifier);
        harnessRoot.steps.push([name, harnessRoot.current(searchWidget), searchWidget.Window.activeFocusItem.cursorPosition]);
    }
    Timer {
        interval: 1500
        running: true
        onTriggered: {
            GlobalStates.overviewOpen = true;
            searchWidget.focusSearchInput();
            keys.keyClick(Qt.Key_F); // Typed, as a person does, into the field that has the keys
            typed.start();
        }
    }
    Timer {
        id: typed
        interval: 500 // Past the typing's debounce
        onTriggered: {
            harnessRoot.steps.push(["typed", harnessRoot.current(searchWidget), searchWidget.Window.activeFocusItem.cursorPosition]);
            harnessRoot.press("left from the first app", Qt.Key_Left);
            harnessRoot.press("right inside the query", Qt.Key_Right);
            harnessRoot.press("right at the query's end", Qt.Key_Right);
            harnessRoot.press("left", Qt.Key_Left);
            harnessRoot.press("down", Qt.Key_Down);
            harnessRoot.press("down", Qt.Key_Down);
            harnessRoot.press("up", Qt.Key_Up);
            harnessRoot.press("up", Qt.Key_Up);
            harnessRoot.press("up at the top", Qt.Key_Up);
            harnessRoot.press("right", Qt.Key_Right);
            harnessRoot.press("left", Qt.Key_Left);
            harnessRoot.press("tab", Qt.Key_Tab);
            harnessRoot.press("tab", Qt.Key_Tab);
            harnessRoot.press("shift tab", Qt.Key_Backtab, Qt.ShiftModifier);
            harnessRoot.press("end", Qt.Key_End);
            harnessRoot.press("home", Qt.Key_Home);
            harnessRoot.press("right", Qt.Key_Right);
            console.log("TEST steps: " + JSON.stringify(harnessRoot.steps));
            console.log("TEST query: " + JSON.stringify(LauncherSearch.query));
            keys.keyClick(Qt.Key_Return);
            console.log("TEST launched: " + JSON.stringify(AppSearch.launched));
            console.log("TEST load ok: true");
            Qt.quit();
        }
    }
}
'''


class LauncherKeysTest(LauncherHarness):
    harness = HARNESS

    def setUp(self):
        super().setUp()
        (self.config / 'services' / 'AppSearch.qml').write_text(APP_SEARCH_STUB)

    def test_the_keys_move_the_selection_and_enter_opens_it(self):
        values = self.run_harness()
        steps = json.loads(values['steps'])
        names = [step[1] for step in steps]
        self.assertEqual(steps[0][1:], ['Files', 1], 'the first app is the one Enter opens once a query is typed')
        self.assertEqual(steps[1][1:], ['Files', 0], 'left from the first app is the caret\'s, to mend the query')
        self.assertEqual(steps[2][1:], ['Files', 1], 'inside the query, right moves the caret')
        self.assertEqual(steps[3][1:], ['Fonts', 1], 'at the query\'s end, the first right goes to the next app')
        self.assertEqual(steps[4][1:], ['Files', 1], 'and left back')
        names = names[3:]  # The rest as before the four steps above replaced one
        # The results for "f": the apps, the top one's shortcut, then the one row the rest of the launcher has for it
        self.assertEqual(names[2:7], ['New Window', 'f', 'New Window', 'Files', 'Files'],
                         'down and up move through the grid and the rows under it, stopping at the top')
        self.assertEqual(names[7:9], ['Fonts', 'Files'], 'once the keys are in the results, right and left move through the apps')
        self.assertEqual(names[9:12], ['Fonts', 'New Window', 'Fonts'], 'tab and shift tab step through everything')
        self.assertEqual(names[12:], ['f', 'Files', 'Fonts'], 'end goes to the last result and home back to the first')
        self.assertEqual(json.loads(values['query']), 'f', 'the keys leave the query as typed')
        self.assertEqual(json.loads(values['launched']), ['Fonts'], 'Enter opens the selected app, not the first')


if __name__ == '__main__':
    unittest.main()
