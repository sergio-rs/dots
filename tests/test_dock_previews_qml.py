#!/usr/bin/env python3
"""The dock's window previews (DockApps), in isolated, offscreen Quickshell, the pointer moved over its apps with QtTest:
the card comes at the size its thumbnails will have, grows from its button, fades out, and takes the next app's size at
once. The windows are stand-ins, and their thumbnails too: each has no size until its first frame, 300 ms after it is
asked for, as Quickshell's ScreencopyView. How it looks is by eye.
Run with: python3 tests/run.py dock_previews
"""
import json
import unittest

from shell_harness import ShellHarnessTest
from test_gallery_qml import APP_SEARCH_STUB

SCREENCOPY = '''import QtQuick
Item {
    id: view
    property var captureSource
    property bool live
    property bool paintCursor
    property size constraintSize
    property bool hasContent: false
    readonly property real fit: Math.min(constraintSize.width / (captureSource?.wide ?? 1), constraintSize.height / (captureSource?.high ?? 1))
    implicitWidth: hasContent ? (captureSource?.wide ?? 1) * fit : 0
    implicitHeight: hasContent ? (captureSource?.high ?? 1) * fit : 0
    Timer { running: true; interval: 300; onTriggered: view.hasContent = true }
}
'''
TASKBAR = '''pragma Singleton
import QtQuick
import Quickshell
Singleton {
    id: root
    component Win: QtObject { property string title; property int wide; property int high; property bool activated: false; function close() {} function activate() {} }
    component App: QtObject { property string appId; property list<var> toplevels }
    property list<var> apps: [wide, tall]
    App { id: wide; appId: "wide"; toplevels: [one, two] }
    App { id: tall; appId: "tall"; toplevels: [three] }
    Win { id: one; title: "One"; wide: 1920; high: 1080 }
    Win { id: two; title: "Two"; wide: 1200; high: 1200 }
    Win { id: three; title: "Three"; wide: 600; high: 1200 }
    property QtObject gone
    function togglePin(appId) {}
    function closeLast() { tall.toplevels = []; }
    function openAgain() { tall.toplevels = [three]; }
    // As TaskbarApps' and Quickshell's: every entry is new, an unpinned app's goes with its last window, which is then deleted
    function open() { root.gone = winComp.createObject(root); root.apps = [wide, tall, appComp.createObject(root, { toplevels: [root.gone] })]; }
    function closeUnpinned() { root.apps = [wide, tall]; root.gone.destroy(); }
    Component { id: winComp; Win { title: "Unpinned"; wide: 600; high: 1200 } }
    Component { id: appComp; App { appId: "unpinned" } }
}
'''
HYPRLAND_DATA = '''pragma Singleton
import Quickshell
Singleton { function clientForToplevel(toplevel) { return toplevel ? { size: [toplevel.wide, toplevel.high] } : null; } }
'''

HARNESS = '''//@ pragma UseQApplication
//@ pragma Env QT_QUICK_CONTROLS_STYLE=Basic
import qs.services
import qs.modules.common
import qs.modules.ii.dock
import QtQuick
import QtTest
import Quickshell

ShellRoot {
    id: harness
    property var seen: ({})
    TestCase { id: input; when: false }
    FloatingWindow {
        implicitWidth: 1200
        implicitHeight: 120
        Item {
            id: away
            anchors.fill: parent
            DockApps { id: dock; x: 500; height: 80 }
        }
    }
    function find(item, test) {
        for (const child of item?.children ?? []) {
            const found = test(child) ? child : harness.find(child, test);
            if (found)
                return found;
        }
        return null;
    }
    function hover(app) {
        const button = harness.find(dock, c => c.appToplevel?.appId === app);
        input.mouseMove(button, button.width / 2, button.height / 2);
    }
    readonly property var popup: dock.resources.concat(dock.data).find(c => c.cachedCenterX !== undefined)
    function look() {
        const card = harness.find(harness.popup.contentItem, c => c.objectName === "previewCard");
        const motion = card.parent;
        const at = motion.mapToItem(null, motion.origin.x, 0);
        return { up: harness.popup.visible, opacity: motion.opacity, scale: motion.transform[0].xScale, width: card.width, height: card.height,
            origin: [at.x, motion.height - motion.origin.y], button: harness.popup.cachedCenterX };
    }
    property var steps: [
        () => { harness.hover("wide"); recorder.start(); return 1500; },
        () => { harness.seen.opening = recorder.looks; harness.seen.open = harness.look(); recorder.looks = []; harness.hover("tall"); return 700; },
        () => { recorder.stop(); harness.seen.next = recorder.looks; harness.seen.nextOpen = harness.look(); input.mouseMove(away, 5, 5); return 20; },
        () => { harness.seen.leaving = harness.look(); return harness.seen.leaving.opacity === 1 ? 5 : 10; },
        // Back on its button as it leaves
        () => { harness.hover("tall"); harness.seen.back = harness.popup.show; return 900; },
        () => { harness.seen.backOpen = harness.look(); input.mouseMove(away, 5, 5); return 700; },
        () => { harness.seen.gone = harness.look(); harness.hover("tall"); return 700; },
        () => { recorder.looks = []; recorder.start(); harness.seen.beforeClose = harness.look(); TaskbarApps.closeLast(); return 700; },
        () => { recorder.stop(); harness.seen.closing = recorder.looks; input.mouseMove(away, 5, 5); TaskbarApps.open(); return 700; },
        () => { TaskbarApps.openAgain(); return 700; },
        () => { harness.seen.openedAgain = harness.look(); harness.hover("unpinned"); return 1000; },
        () => { recorder.looks = []; recorder.start(); harness.seen.beforeUnpinned = harness.look(); TaskbarApps.closeUnpinned(); return 700; },
        () => { recorder.stop(); harness.seen.closingUnpinned = recorder.looks; }
    ]
    StepTimer {
        id: recorder
        property var looks: []
        interval: 8
        onFired: looks = looks.concat([harness.look()])
    }
    property int step: 0
    StepTimer {
        interval: 300
        running: Config.ready && ForkConfig.ready
        onFired: {
            if (harness.step >= harness.steps.length) {
                console.log("TEST seen: " + JSON.stringify(harness.seen));
                console.log("TEST load ok: true");
                return Qt.quit();
            }
            const wait = harness.steps[harness.step]();
            if (wait !== 5) // Else it waits for what it looks for
                harness.step++;
            interval = wait ?? 50;
        }
    }
}
'''


class DockPreviewsTest(ShellHarnessTest):
    SHELL = HARNESS

    def install_services(self):
        super().install_services()
        # Fades slow enough to read one midway on a loaded machine
        motion = self.config / 'modules/ii/bar/MenuMotion.qml'
        text = motion.read_text()
        self.assertEqual(text.count('duration: Tokens.motion.exit.duration'), 1)
        motion.write_text(text.replace('duration: Tokens.motion.exit.duration', 'duration: 400'))
        # The app's icon reads AppSearch, which the harness takes out
        for name, text in (('AppSearch', APP_SEARCH_STUB), ('TaskbarApps', TASKBAR), ('HyprlandData', HYPRLAND_DATA)):
            (self.config / f'services/{name}.qml').write_text(text)
        fakes = self.config / 'fakes/screencopy'
        fakes.mkdir(parents=True)
        (fakes / 'ScreencopyView.qml').write_text(SCREENCOPY)
        path, real = self.config / 'modules/ii/dock/DockApps.qml', 'import Quickshell.Wayland\n'
        text = path.read_text()
        self.assertEqual(text.count(real), 1)
        path.write_text(text.replace(real, 'import qs.fakes.screencopy\n'))

    def run_once(self):
        self.seen = json.loads(self.run_harness()['seen'])

    def sizes(self, looks):
        return {(round(look['width']), round(look['height'])) for look in looks if look['opacity'] > 0.2}

    def size(self, look):
        return (round(look['width']), round(look['height']))

    def test_it_comes_at_the_size_its_thumbnails_will_have(self):
        self.assertGreater(self.seen['open']['width'], 300 + 200, 'a 16:9 window and a square one, 200 high at most')
        self.assertEqual(self.sizes(self.seen['opening']), {self.size(self.seen['open'])})

    def test_it_grows_from_its_button(self):
        seen = [look for look in self.seen['opening'] if look['up']]
        self.assertLess(seen[0]['scale'], 1)
        self.assertEqual([look['scale'] for look in seen], sorted(look['scale'] for look in seen))
        self.assertEqual([self.seen['open']['opacity'], self.seen['open']['scale']], [1, 1])
        self.assertEqual(self.seen['open']['origin'], [self.seen['open']['button'], 0], "the middle of its button, on the card's edge by it")

    def test_the_next_apps_is_there_at_once(self):
        self.assertLess(self.seen['nextOpen']['width'], self.seen['open']['width'])
        self.assertEqual({look['opacity'] for look in self.seen['next']}, {1})
        self.assertLessEqual(self.sizes(self.seen['next']), {self.size(self.seen['open']), self.size(self.seen['nextOpen'])})

    def test_it_only_fades_out(self):
        leaving = self.seen['leaving']
        self.assertTrue(leaving['up'] and 0 < leaving['opacity'] < 1, leaving)
        self.assertEqual(leaving['scale'], 1)
        self.assertEqual([self.seen['gone']['up'], self.seen['gone']['opacity']], [False, 0])

    def test_the_pointer_back_on_its_button_brings_it_back_at_once(self):
        self.assertTrue(self.seen['back'])
        self.assertEqual([self.seen['backOpen']['up'], self.seen['backOpen']['opacity']], [True, 1])

    def test_its_last_window_closed_it_fades_out_at_its_size(self):
        for before, after in (('beforeClose', 'closing'), ('beforeUnpinned', 'closingUnpinned')):
            with self.subTest(after):
                looks = self.seen[after]
                self.assertTrue(self.seen[before]['up'])
                self.assertEqual({self.size(look) for look in looks}, {self.size(self.seen[before])})
                self.assertLess(looks[len(looks) // 4]['opacity'], 1, 'it leaves at once')
                self.assertFalse(looks[-1]['up'])

    def test_an_app_opened_again_with_the_pointer_elsewhere_shows_none(self):
        self.assertFalse(self.seen['openedAgain']['up'])


if __name__ == '__main__':
    unittest.main()
