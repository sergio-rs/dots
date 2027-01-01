#!/usr/bin/env python3
"""The launcher as its slower sources answer (services/LauncherSearch.qml, modules/ii/overview/SearchWidget.qml): the
library's rows stay until its next answer lands, below every other row, so its arrival moves none; the selected row
stays selected through an answer, and only typing sends it to the first; the Math row never shows another expression's
answer. In isolated, offscreen Quickshell, with a stand-in library.py and qalc that answer late, typed into as the user
types.

Run with: python3 tests/run.py launcher_late
"""
import json
import os
import unittest
from unittest import mock

from test_launcher_rows_qml import APP_SEARCH_STUB, LauncherHarness

# How long the stand-ins take to answer, in seconds: past the typing's debounce, so a row read after it is read before
# the answer
LATE = 0.8

# library.py search <kavita> <jellyfin> <words>: what it finds for the words, late
LIBRARY_STANDIN = f'''import json, sys, time
time.sleep({LATE})
words = sys.argv[-1]
train = {{"title": "Night Train", "subtitle": "1977", "kind": "film", "url": "https://jellyfin.example/train"}}
watch = {{"title": "Night Watch", "subtitle": "", "kind": "series", "url": "https://jellyfin.example/watch"}}
items = {{"nig": [train, watch], "nigh": [watch], "night": [train]}}.get(words, [])
print(json.dumps({{"words": words, "items": items}}))
'''

# qalc -t <expression>: its answer, late, and in LOG what it was asked and what it answered
QALC_STANDIN = f'''#!/bin/sh
for expression; do :; done
echo "asked $expression" >> "$(dirname "$0")/qalc.log"
sleep {LATE}
echo "answered $expression" >> "$(dirname "$0")/qalc.log"
echo "answer($expression)"
'''

# Twenty apps for any words, more than the rows shown while typing (SearchWidget's typingResultLimit)
MANY_APPS_STUB = '''pragma Singleton
import QtQuick
import Quickshell
Singleton {
    property var launched: []
    function fuzzyQuery(search) {
        const apps = [];
        for (let i = 0; search && i < 20; i++)
            apps.push({id: `app${i}`, name: `App ${i}`, icon: "folder", comment: "", genericName: "", keywords: [],
                       runInTerminal: false, command: [], execute: () => launched.push(`App ${i}`), actions: []});
        return apps;
    }
}
'''

# The clipboard's history, newest first: cliphist's lines, an id and the text, two of them the same text
CLIPHIST_STUB = '''pragma Singleton
import QtQuick
import Quickshell
Singleton {
    property list<string> entries: ["3\\tsame", "2\\tsame", "1\\tother"]
    function entryIsImage(entry) { return false; }
    function isPinned(entry) { return false; }
    function keyOf(entry) { return entry.split("\\t")[0]; }
    function fuzzyQuery(search, kind) { return entries.slice(); }
    function latest(kind) { return entries[0]; }
    function about(entry) { return {kind: "text", symbol: "notes", label: entry.split("\\t")[1]}; }
    function idOf(entry) { return entry.split("\\t")[0]; }
    readonly property bool pastes: true
    property var content: null
    function show(entry) {}
}
'''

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
        implicitHeight: 1400
        SearchWidget {
            id: searchWidget
        }
    }
    // The rows in order: the apps' grid, a row's name (the Math row as "math"), and the heading over it
    function rows(item, out) {
        for (const child of item.children ?? []) {
            if (child.hasOwnProperty("startsGroup") && child.index >= 0 && child.visible) {
                const entry = child.modelData;
                out.push([child.index, entry.apps ? "apps" : entry.type === "Math result" ? "math" : entry.name, child.heading]);
            }
            harnessRoot.rows(child, out);
        }
        return out;
    }
    function mathName(item) {
        for (const child of item.children ?? []) {
            if (child.hasOwnProperty("startsGroup") && child.index >= 0 && child.visible && child.modelData.type === "Math result")
                return child.modelData.name;
            const found = harnessRoot.mathName(child);
            if (found !== null)
                return found;
        }
        return null;
    }
    function rowsOf(item) {
        return harnessRoot.rows(item, []).sort((a, b) => a[0] - b[0]).map(row => row.slice(1));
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
    // What the one Enter opens was made from (a clipboard row's cliphist line)
    function currentRaw(item) {
        for (const child of item.children ?? []) {
            if (child.hasOwnProperty("entry") && child.visible && child.current)
                return child.entry.rawValue;
            const found = harnessRoot.currentRaw(child);
            if (found)
                return found;
        }
        return null;
    }
    function log(name) {
        console.log("TEST " + name + ": " + JSON.stringify({rows: harnessRoot.rowsOf(searchWidget),
            current: harnessRoot.current(searchWidget), math: harnessRoot.mathName(searchWidget),
            raw: harnessRoot.currentRaw(searchWidget)}));
    }
    // Each change of the rows shown while the poll runs, their names
    property var trace: []
    StepTimer {
        id: poll
        interval: 10
        onFired: {
            const rows = harnessRoot.rowsOf(searchWidget).map(row => row[0]);
            if (JSON.stringify(rows) !== JSON.stringify(harnessRoot.trace[harnessRoot.trace.length - 1]))
                harnessRoot.trace.push(rows);
        }
    }
    function type(text) {
        for (const letter of text)
            keys.keyClick(letter);
    }

    // Each step: how long after the one before it, and what it does
    property var script: SCRIPT
    property int at: 0
    Timer {
        id: step
        running: true
        interval: harnessRoot.script[0][0]
        onTriggered: {
            harnessRoot.script[harnessRoot.at][1]();
            harnessRoot.at += 1;
            if (harnessRoot.at < harnessRoot.script.length) {
                step.interval = harnessRoot.script[harnessRoot.at][0];
                step.start();
            } else {
                console.log("TEST load ok: true");
                Qt.quit();
            }
        }
    }
}
'''


def harness(script):
    # AFTER: once the stand-ins have answered; BEFORE: past the typing's debounce, before they answer
    return HARNESS.replace('SCRIPT', script).replace('AFTER', str(int(LATE * 1000) + 1500)).replace('BEFORE', '400')


LIBRARY_HARNESS = harness('''[
        [1500, () => { GlobalStates.overviewOpen = true; searchWidget.focusSearchInput(); harnessRoot.type("nig"); }],
        [AFTER, () => harnessRoot.log("nig answered")],
        [0, () => harnessRoot.type("h")],
        [BEFORE, () => {
            harnessRoot.log("nigh asked");
            keys.keyClick(Qt.Key_Down);
            keys.keyClick(Qt.Key_End); // The library's last row
            harnessRoot.log("nigh selected");
        }],
        [AFTER, () => harnessRoot.log("nigh answered")],
        [0, () => harnessRoot.type("t")],
        [BEFORE, () => {
            keys.keyClick(Qt.Key_Down);
            keys.keyClick(Qt.Key_End);
            harnessRoot.log("night selected");
        }],
        [AFTER, () => harnessRoot.log("night answered")],
        [0, () => { for (let i = 0; i < 3; i++) keys.keyClick(Qt.Key_Backspace); }],
        [BEFORE, () => harnessRoot.log("ni")],
        [0, () => harnessRoot.type("ghtx")],
        [BEFORE, () => {
            keys.keyClick(Qt.Key_Down); // The top app's shortcut
            harnessRoot.log("nightx selected");
        }],
        [AFTER, () => {
            harnessRoot.log("nightx answered");
            keys.keyClick(Qt.Key_Return);
            console.log("TEST launched: " + JSON.stringify(AppSearch.launched));
        }],
    ]''')

MATH_HARNESS = harness('''[
        [1500, () => { GlobalStates.overviewOpen = true; searchWidget.focusSearchInput(); harnessRoot.type("1"); }],
        [AFTER, () => harnessRoot.log("1 answered")],
        [0, () => harnessRoot.type("2")],
        [BEFORE, () => harnessRoot.log("12 asked")],
        [AFTER, () => harnessRoot.log("12 answered")],
    ]''')


MANY_APPS_HARNESS = harness('''[
        [1500, () => { GlobalStates.overviewOpen = true; searchWidget.focusSearchInput(); harnessRoot.type("nig"); poll.start(); }],
        [AFTER, () => { poll.stop(); console.log("TEST trace: " + JSON.stringify(harnessRoot.trace)); }],
    ]''')

MOVED_HARNESS = harness('''[
        [1500, () => { GlobalStates.overviewOpen = true; searchWidget.focusSearchInput(); harnessRoot.type("x1"); }],
        [AFTER, () => { harnessRoot.log("x1 answered"); searchWidget.setSearchingText("1"); }],
        [50, () => harnessRoot.log("1 typed")],
        [AFTER, () => harnessRoot.log("1 answered")],
    ]''')

CLIPBOARD_HARNESS = harness('''[
        [1500, () => { GlobalStates.overviewOpen = true; searchWidget.focusSearchInput(); harnessRoot.type(";"); }],
        [BEFORE, () => { keys.keyClick(Qt.Key_Down); harnessRoot.log("second selected"); }],
        [0, () => Cliphist.entries = ["4\\tnew", ...Cliphist.entries]], // Copied while the search is open
        [50, () => harnessRoot.log("copied")],
        [BEFORE, () => harnessRoot.log("copied, settled")],
    ]''')

IDLE_MATH_HARNESS = harness('''[
        [1500, () => { GlobalStates.overviewOpen = true; searchWidget.focusSearchInput(); harnessRoot.type("1"); }],
        [BEFORE, () => searchWidget.cancelSearch()], // As the overview does when it opens again
        [AFTER, () => harnessRoot.type(";x")],
        [AFTER, () => searchWidget.setSearchingText(":x")],
        [AFTER, () => searchWidget.setSearchingText("")],
        [AFTER, () => harnessRoot.log("done")],
    ]''')


class LateAnswersHarness(LauncherHarness):
    def setUp(self):
        super().setUp()
        (self.config / 'services' / 'AppSearch.qml').write_text(APP_SEARCH_STUB)
        (self.config / 'scripts' / 'homeserver' / 'library.py').write_text(LIBRARY_STANDIN)
        bin_dir = self.scratch / 'bin'
        bin_dir.mkdir()
        qalc = bin_dir / 'qalc'
        qalc.write_text(QALC_STANDIN)
        qalc.chmod(0o755)
        self.qalc_log = bin_dir / 'qalc.log'
        patcher = mock.patch.dict(os.environ, {'PATH': f'{bin_dir}{os.pathsep}{os.environ["PATH"]}'})
        patcher.start()
        self.addCleanup(patcher.stop)

    def steps(self):
        return {key: json.loads(value) for key, value in self.run_harness().items() if key != 'load ok'}


class LauncherLateLibraryTest(LateAnswersHarness):
    harness = LIBRARY_HARNESS

    def test_rows_stay_until_the_next_answer_and_the_selection_with_them(self):
        steps = self.steps()
        above = lambda words: [['apps', ''], ['New Window', 'Files'], [words, ''], ['math', ''], [words, '']]
        train, watch = ['Night Train', 'Library'], ['Night Watch', '']

        self.assertEqual(steps['nig answered']['rows'], above('nig') + [train, watch],
                         'the library\'s rows come last, under its heading')
        self.assertEqual(steps['nig answered']['current'], 'Files')
        self.assertEqual(steps['nigh asked']['rows'], above('nigh') + [train, watch],
                         'the last answer\'s rows stay while the next is asked')
        self.assertEqual(steps['nigh selected']['current'], 'Night Watch')
        self.assertEqual(steps['nigh answered']['rows'], above('nigh') + [['Night Watch', 'Library']],
                         'the answer replaces them, and moves no row above it')
        self.assertEqual(steps['nigh answered']['current'], 'Night Watch',
                         'the selected row stays selected as the answer lands, though it moved')
        self.assertEqual(steps['night selected']['current'], 'Night Watch')
        self.assertEqual(steps['night answered']['rows'], above('night') + [train])
        self.assertEqual(steps['night answered']['current'], 'Files',
                         'a selected row the answer no longer has gives way to the first')
        self.assertEqual(steps['ni']['rows'], [['apps', ''], ['New Window', 'Files'], ['ni', ''], ['math', ''], ['ni', '']],
                         'words too short for the library take its rows away at once')
        self.assertEqual(steps['nightx selected']['current'], 'New Window')
        self.assertEqual(steps['nightx answered']['rows'], above('nightx'), 'an answer that finds nothing has no rows')
        self.assertEqual(steps['nightx answered']['current'], 'New Window', 'an answer leaves the selection where it was')
        self.assertEqual(steps['launched'], ['Files: New Window'], 'so Enter opens the row selected, not the first')


class LauncherLateMathTest(LateAnswersHarness):
    harness = MATH_HARNESS

    def test_the_math_row_shows_only_its_own_expressions_answer(self):
        steps = self.steps()
        self.assertEqual(steps['1 answered']['math'], 'answer(1)')
        self.assertNotEqual(steps['12 asked']['math'], 'answer(1)', 'the answer to 1 is not the answer to 12')
        self.assertEqual(steps['12 answered']['math'], 'answer(12)')


class LauncherManyAppsTest(LateAnswersHarness):
    harness = MANY_APPS_HARNESS

    def setUp(self):
        super().setUp()
        (self.config / 'services' / 'AppSearch.qml').write_text(MANY_APPS_STUB)

    def test_rows_past_the_typing_limit_stay_as_an_answer_lands(self):
        trace = json.loads(self.run_harness()['trace'])
        shown = [rows for rows in trace if 'math' in rows]
        self.assertTrue(shown, trace)
        later = trace[trace.index(shown[0]):]
        self.assertEqual([rows for rows in later if rows[:4] != ['apps', 'nig', 'math', 'nig']], [],
                         'once shown, the Command, Math and Web rows stay as the library and qalc answer')
        self.assertEqual(trace[-1], ['apps', 'nig', 'math', 'nig', 'Night Train', 'Night Watch'])


class LauncherMovedRowTest(LateAnswersHarness):
    harness = MOVED_HARNESS

    def test_a_row_that_moves_shows_its_new_result(self):
        steps = self.steps()
        self.assertEqual(steps['x1 answered']['math'], 'answer(x1)')
        self.assertEqual(steps['1 typed']['rows'], [['math', ''], ['apps', ''], ['New Window', 'Files'], ['1', ''], ['1', '']],
                         'the Math row moves to the top, and the Command and Web rows say the new words')
        self.assertEqual(steps['1 typed']['math'], '1', 'the Math row shows its expression, not the answer to x1')
        self.assertEqual(steps['1 typed']['current'], '1', 'so Enter copies this expression, not the answer to x1')
        self.assertEqual(steps['1 answered']['math'], 'answer(1)')


class LauncherClipboardTest(LateAnswersHarness):
    harness = CLIPBOARD_HARNESS

    def setUp(self):
        super().setUp()
        (self.config / 'services' / 'Cliphist.qml').write_text(CLIPHIST_STUB)

    def test_two_entries_with_the_same_text_are_two_rows_and_the_selection_keeps_its_own(self):
        steps = self.steps()
        self.assertEqual(steps['second selected']['rows'], [['same', 'Clipboard'], ['same', ''], ['other', '']])
        self.assertEqual(steps['second selected']['raw'], '2\tsame')
        for step in ('copied', 'copied, settled'):
            self.assertEqual(steps[step]['rows'], [['new', 'Clipboard'], ['same', ''], ['same', ''], ['other', '']], step)
            self.assertEqual(steps[step]['raw'], '2\tsame', f'{step}: the entry selected stays selected, not the other "same"')


class LauncherIdleMathTest(LateAnswersHarness):
    harness = IDLE_MATH_HARNESS

    def setUp(self):
        super().setUp()
        (self.config / 'services' / 'Cliphist.qml').write_text(CLIPHIST_STUB)

    def test_qalc_is_asked_only_for_an_expression_the_math_row_shows(self):
        self.steps()
        self.assertEqual(self.qalc_log.read_text().splitlines(), ['asked 1'],
                         'never for an empty query, the clipboard\'s or the emoji\'s, and stopped once the query empties')


if __name__ == '__main__':
    unittest.main()
