#!/usr/bin/env python3
"""The overlay (widgets over your windows) and its widgets, in isolated, offscreen Quickshell (tests/shell_harness.py). What a shortcut
opens is there at once: the scrim and the taskbar show the moment the overlay opens and go the moment it closes. The recorder,
resources and notes widgets load in their frames, whose pin is a shared icon button that pins the widget, and a saved
widget that is gone is passed over. How they look is by eye.
Run with: python3 tests/run.py overlay_widgets
"""
import json
import shutil
import unittest

from shell_harness import SOURCE, ShellHarnessTest

HARNESS = '''//@ pragma UseQApplication
//@ pragma Env QT_QUICK_CONTROLS_STYLE=Basic
import qs
import qs.modules.common
import qs.modules.ii.overlay
import QtQuick
import Quickshell

ShellRoot {
    id: harness
    property var seen: ({})

    function all(item, test, out) {
        out = out ?? [];
        for (const child of item.children) {
            if (test(child))
                out.push(child);
            harness.all(child, test, out);
        }
        return out;
    }
    function scrim() {
        return harness.all(content, c => c.color !== undefined && c.width === content.width && c.height === content.height)[0];
    }
    function taskbar() {
        return harness.all(content, c => c.enableShadow !== undefined && c.toolbarData !== undefined)[0];
    }
    function shown(item) {
        return item ? { visible: item.visible, opacity: item.opacity } : null;
    }
    function pins() {
        return harness.all(content, c => c.tip === "Pin" && c.symbol === "keep");
    }

    FloatingWindow {
        implicitWidth: 1600
        implicitHeight: 900
        OverlayContent {
            id: content
            anchors.fill: parent
        }
    }

    StepTimer {
        property int step: 0
        interval: 500
        running: Config.ready && Persistent.ready
        onFired: {
            switch (step++) {
            case 0:
                GlobalStates.overlayOpen = true;
                harness.seen.opened = { scrim: harness.shown(harness.scrim()), taskbar: harness.shown(harness.taskbar()) };
                break;
            case 1:
                harness.seen.pinsBefore = harness.pins().map(p => p.toggled);
                harness.pins()[0].clicked();
                harness.seen.pinsAfter = harness.pins().map(p => p.toggled);
                harness.seen.pinned = ["recorder", "resources", "notes"].filter(id => Persistent.states.overlay[id].pinned);
                break;
            case 2: // The first of three goes, from the taskbar
                harness.all(harness.taskbar(), c => c.identifier === "recorder")[0].clicked();
                harness.seen.left = harness.all(content, c => c.persistentStateEntry !== undefined).map(widget => [widget.identifier, widget.title]);
                break;
            case 3:
                GlobalStates.overlayOpen = false;
                harness.seen.closed = { scrim: harness.scrim()?.visible ?? null, taskbar: harness.taskbar()?.visible ?? null };
                console.log("TEST seen: " + JSON.stringify(harness.seen));
                console.log("TEST load ok: true");
                Qt.quit();
            }
        }
    }
}
'''


class OverlayWidgetsTest(ShellHarnessTest):
    SHELL = HARNESS

    def install_services(self):
        super().install_services()
        shutil.copytree(SOURCE / 'services', self.config / 'services', dirs_exist_ok=True,
                        ignore=shutil.ignore_patterns('IdleInhibit.qml', 'KeyringStorage.qml', 'Translation.qml',
                                                      'Battery.qml'))

    # What an older version saved: two of the widgets open then are gone
    def run_once(self):
        states = self.home / 'state/quickshell/states.json'
        states.parent.mkdir(parents=True)
        states.write_text(json.dumps({'overlay': {'open': ['floatingImage', 'recorder', 'fpsLimiter', 'resources', 'notes'],
                                                  'floatingImage': {'x': 10, 'pinned': True}, 'fpsLimiter': {'pinned': True}}}))
        self.seen = json.loads(self.run_harness()['seen'])

    def test_the_overlay_is_there_at_once(self):
        opened = self.seen['opened']
        self.assertEqual(opened['scrim'], {'visible': True, 'opacity': 1}, self.seen)
        self.assertEqual(opened['taskbar'], {'visible': True, 'opacity': 1}, self.seen)

    def test_the_overlay_is_gone_at_once(self):
        self.assertEqual(self.seen['closed'], {'scrim': False, 'taskbar': False}, self.seen)

    def test_each_widget_frame_pins_its_widget_from_its_pin_button(self):
        self.assertEqual(self.seen['pinsBefore'], [False] * 3, self.seen)
        self.assertEqual(sorted(self.seen['pinsAfter']), [False, False, True], self.seen)
        self.assertEqual(len(self.seen['pinned']), 1, self.seen)

    def test_a_widget_turned_off_leaves_the_others_as_they_are(self):
        self.assertEqual(self.seen['left'], [['resources', 'Resources'], ['notes', 'Notes']], 'each still its own widget')


if __name__ == '__main__':
    unittest.main()
