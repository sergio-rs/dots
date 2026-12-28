#!/usr/bin/env python3
"""The reload popup (ReloadPopup.qml) in isolated, offscreen Quickshell, on Quickshell's own reload signals emitted by
the harness: what it says after a reload and after a failed one, how long it stays, and what the pointer does to it.
How it looks is by eye.
Run with: python3 tests/run.py reload_popup
"""
import json
import unittest

from shell_harness import ShellHarnessTest

# Offscreen has no layer shell: a plain window that takes the same properties
WINDOW = '''import QtQuick
import Quickshell
FloatingWindow {
    id: window
    component Edges: QtObject { property var top; property var bottom; property var left; property var right }
    readonly property Edges anchors: Edges {}
    readonly property Edges margins: Edges {}
    property int exclusiveZone
    property int exclusionMode
    Component.onCompleted: Popups.shown = Popups.shown.concat([window])
    Component.onDestruction: Popups.shown = Popups.shown.filter(shown => shown !== window)
}
'''
POPUPS = '''pragma Singleton
import Quickshell
Singleton { property var shown: [] }
'''

HARNESS = '''//@ pragma UseQApplication
//@ pragma Env QT_QUICK_CONTROLS_STYLE=Basic
import qs
import qs.modules.common
import qs.fakes
import QtQuick
import QtTest
import Quickshell

ShellRoot {
    id: harness
    property var seen: ({})

    TestCase { id: pointer; when: false }
    ReloadPopup {}

    function all(item, test, out) {
        out = out ?? [];
        for (const child of item.children) {
            if (test(child))
                out.push(child);
            harness.all(child, test, out);
        }
        return out;
    }
    function content() {
        return Popups.shown[0].contentItem;
    }
    function left() { // How much of the countdown bar is left, from 1 to 0
        return harness.all(harness.content(), c => c.highlightColor !== undefined && c.trackColor !== undefined)[0].value;
    }
    function note(name) {
        const up = Popups.shown.length;
        harness.seen[name] = { up, texts: up ? harness.all(harness.content(), c => c.visible && typeof c.text === "string" && c.text !== "").map(t => t.text) : [],
                               left: up ? harness.left() : 0 };
    }
    function fail(problem) { // Quickshell tells of one failed reload twice, at once (RootWrapper::reloadGraph)
        Quickshell.reloadFailed(problem);
        Quickshell.reloadFailed(problem);
    }
    property var steps: [
        () => { harness.note("atRest"); Quickshell.reloadCompleted(); return 500; },
        () => { harness.note("reloaded"); return 1500; },
        () => { harness.note("reloadedLater"); harness.fail("Bar.qml:3 broke"); return 2500; },
        () => { harness.note("failed"); harness.fail("Dock.qml:9 broke"); return 500; },
        () => { harness.note("failedAgain"); pointer.mouseMove(harness.content(), 40, 40); return 500; },
        () => { harness.note("hovered"); return 1000; },
        () => { harness.note("hoveredLater"); pointer.mouseMove(harness.content(), 0, 0); return 1000; },
        () => { harness.note("left"); pointer.mousePress(harness.content(), 40, 40); return 100; },
        () => { harness.note("pressed"); harness.fail("Third broke"); return 9000; },
        () => { harness.note("nearlyOver"); return 2500; },
        () => harness.note("over")
    ]
    StepTimer {
        property int step: 0
        interval: 500
        running: Config.ready && ForkConfig.ready
        onFired: {
            if (step < harness.steps.length) {
                interval = harness.steps[step++]() ?? 500;
                return;
            }
            console.log("TEST seen: " + JSON.stringify(harness.seen));
            console.log("TEST load ok: true");
            Qt.quit();
        }
    }
}
'''


class ReloadPopupTest(ShellHarnessTest):
    SHELL = HARNESS

    def make_home(self):
        super().make_home()
        fakes = self.config / 'fakes'
        fakes.mkdir()
        (fakes / 'PopupWindow.qml').write_text(WINDOW)
        (fakes / 'Popups.qml').write_text(POPUPS)
        path = self.config / 'ReloadPopup.qml'
        lines = path.read_text().replace('PanelWindow {', 'PopupWindow {').splitlines()
        path.write_text('\n'.join(['import qs.fakes', *(line for line in lines if 'WlrLayershell.' not in line)]) + '\n')

    def run_once(self):
        self.seen = json.loads(self.run_harness()['seen'])

    def test_a_reload_is_told_for_a_second(self):
        self.assertEqual(self.seen['atRest']['up'], 0, self.seen)
        self.assertEqual((self.seen['reloaded']['up'], self.seen['reloaded']['texts']), (1, ['Quickshell reloaded']), self.seen)
        self.assertEqual(self.seen['reloadedLater']['up'], 0, self.seen)

    def test_a_failed_one_says_what_failed_for_ten_seconds(self):
        self.assertEqual((self.seen['failed']['up'], self.seen['failed']['texts']),
                         (1, ['Quickshell: Reload failed', 'Bar.qml:3 broke']), self.seen)
        self.assertEqual(self.seen['nearlyOver']['up'], 1, self.seen)
        self.assertEqual(self.seen['over']['up'], 0, self.seen)

    def test_another_failure_takes_its_place_with_a_countdown_of_its_own(self):
        again = self.seen['failedAgain']
        self.assertEqual((again['up'], again['texts']), (1, ['Quickshell: Reload failed', 'Dock.qml:9 broke']), self.seen)
        self.assertGreater(again['left'], self.seen['failed']['left'], self.seen)

    def test_the_countdown_waits_while_the_pointer_is_on_it(self):
        self.assertLess(self.seen['hovered']['left'], 1, self.seen)
        self.assertEqual(self.seen['hoveredLater']['left'], self.seen['hovered']['left'], self.seen)
        self.assertLess(self.seen['left']['left'], self.seen['hovered']['left'], self.seen)

    def test_a_press_closes_it(self):
        self.assertEqual((self.seen['left']['up'], self.seen['pressed']['up']), (1, 0), self.seen)


if __name__ == '__main__':
    unittest.main()
