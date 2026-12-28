#!/usr/bin/env python3
"""The rule every bar popup (modules/ii/bar/PopupFrame.qml) follows between hovering, clicking and panels, with the
real PopupFrame in isolated, offscreen Quickshell (tests/shell_harness.py), its window cut off (a PanelWindow can't
exist offscreen). Offscreen has no pointer, so the widgets are stand-ins that say whether they're hovered.

- One popup at a time: hovering the next widget switches to its popup, and the last one goes.
- A panel opening (a sidebar, the overview, the region selector) closes every popup, pinned ones too, and none opens
  on hover while it's up; as it goes, the popup under the pointer stays closed until the pointer leaves, even when
  the panel took the pointer from the bar and gave it back meanwhile.
- Each panel that opens closes a popup pinned by a click while another panel was up.
- A second click on a pinned popup's widget closes it, and it stays closed until the pointer leaves.
- A pill shows open while the panel it opens shows its tab (the music pill and the left sidebar on Music).
Run with: python3 tests/run.py popup_states
"""
import json
import unittest

from shell_harness import ShellHarnessTest

HARNESS = '''//@ pragma UseQApplication
//@ pragma Env QT_QUICK_CONTROLS_STYLE=Basic
import qs
import qs.services
import qs.modules.common
import qs.modules.ii.bar
import QtQuick
import Quickshell

ShellRoot {
    id: harness
    Item { id: a; property bool containsMouse: false }
    Item { id: b; property bool containsMouse: false }
    PopupFrame { id: popupA; hoverTarget: a; Item {} }
    PopupFrame { id: popupB; hoverTarget: b; Item {} }

    function shown() {
        return [popupA.active, popupB.active];
    }
    property var looks: ({})
    // Each step, then what shows 400 ms on, past the open delay (150 ms), the close grace (200 ms) and a handoff (60 ms).
    readonly property var steps: [
        ["hover a", () => a.containsMouse = true],
        ["move to b", () => { a.containsMouse = false; b.containsMouse = true; }],
        ["sidebar opens", () => GlobalStates.sidebarLeftOpen = true],
        // The sidebar mapping takes the pointer from the bar; the next move gives it back.
        ["pointer taken", () => b.containsMouse = false],
        ["pointer back", () => b.containsMouse = true],
        ["hover a under the sidebar", () => { b.containsMouse = false; a.containsMouse = true; }],
        ["back on b", () => { a.containsMouse = false; b.containsMouse = true; }],
        ["sidebar closes", () => GlobalStates.sidebarLeftOpen = false],
        ["leave b", () => b.containsMouse = false],
        ["hover b again", () => b.containsMouse = true],
        ["click pins b", () => popupB.togglePin()],
        ["leave pinned b", () => b.containsMouse = false],
        ["overview opens", () => GlobalStates.overviewOpen = true],
        ["overview closes", () => GlobalStates.overviewOpen = false],
        ["hover b, click twice", () => { b.containsMouse = true; popupB.togglePin(); }],
        ["second click", () => popupB.togglePin()],
        ["leave and come back", () => { b.containsMouse = false; Qt.callLater(() => b.containsMouse = true); }],
        ["region selector opens", () => GlobalStates.regionSelectorOpen = true],
        ["region selector closes away", () => { b.containsMouse = false; GlobalStates.regionSelectorOpen = false; }],
        ["hover a after", () => a.containsMouse = true],
        ["sidebar opens again", () => GlobalStates.sidebarLeftOpen = true],
        ["click pins a under the sidebar", () => popupA.togglePin()],
        ["the overview opens too", () => GlobalStates.overviewOpen = true]
    ]
    property int step: 0
    StepTimer {
        interval: 400
        running: Config.ready
        onFired: {
            const step = harness.step++;
            if (step > 0)
                harness.looks[harness.steps[step - 1][0]] = {
                    shown: harness.shown(), pinned: popupB.pinned,
                    active: GlobalStates.activeBarPopup === popupA ? "a" : GlobalStates.activeBarPopup === popupB ? "b" : null
                };
            if (step === harness.steps.length) {
                console.log("TEST looks: " + JSON.stringify(harness.looks));
                console.log("TEST load ok: true");
                Qt.quit();
                return;
            }
            harness.steps[step][1]();
        }
    }
}
'''

MUSIC_PILL_HARNESS = '''//@ pragma UseQApplication
//@ pragma Env QT_QUICK_CONTROLS_STYLE=Basic
import qs
import qs.services
import qs.modules.common
import qs.modules.ii.bar.music
import QtQuick
import Quickshell

ShellRoot {
    id: harness
    FloatingWindow {
        implicitWidth: 100
        implicitHeight: 40
        MusicBar { id: pill }
    }
    function open() {
        return pill.background.children.find(child => child.panelOpen !== undefined).open;
    }
    Timer {
        interval: 500
        running: Config.ready
        onTriggered: {
            const looks = [harness.open()];
            LeftSidebar.open("music");
            looks.push(harness.open());
            LeftSidebar.open("read");
            looks.push(harness.open());
            LeftSidebar.open("music");
            GlobalStates.sidebarLeftOpen = false;
            looks.push(harness.open());
            console.log("TEST open: " + JSON.stringify(looks));
            console.log("TEST load ok: true");
            Qt.quit();
        }
    }
}
'''


class PopupStatesTest(ShellHarnessTest):
    SHELL = HARNESS

    def setUp(self):
        super().setUp()
        path = self.config / 'modules/ii/bar/PopupFrame.qml'
        path.write_text(path.read_text().split('    component: PanelWindow {')[0] + '    component: Item { readonly property bool hovered: false }\n}\n')

    def test_one_popup_at_a_time_and_panels_close_them(self):
        looks = json.loads(self.run_harness()['looks'])

        def shown(step):
            return looks[step]['shown']
        self.maxDiff = None
        self.longMessage = True
        dump = json.dumps(looks, indent=1)

        self.assertEqual(shown('hover a'), [True, False], dump)
        self.assertEqual(shown('move to b'), [False, True], dump)
        self.assertEqual(looks['move to b']['active'], 'b')
        self.assertEqual(shown('sidebar opens'), [False, False], dump)
        self.assertIsNone(looks['sidebar opens']['active'])
        self.assertEqual(shown('pointer taken'), [False, False], dump)
        self.assertEqual(shown('pointer back'), [False, False], 'the pointer given back reopens nothing' + dump)
        self.assertEqual(shown('hover a under the sidebar'), [False, False], 'no hover popup while a panel is up' + dump)
        self.assertEqual(shown('sidebar closes'), [False, False], 'the popup under the pointer stays closed' + dump)
        self.assertEqual(shown('leave b'), [False, False], dump)
        self.assertEqual(shown('hover b again'), [False, True], 'a leave lifts it' + dump)
        self.assertTrue(looks['click pins b']['pinned'])
        self.assertEqual(shown('leave pinned b'), [False, True], dump)
        self.assertEqual(shown('overview opens'), [False, False], 'a panel closes a pinned popup' + dump)
        self.assertFalse(looks['overview opens']['pinned'])
        self.assertEqual(shown('overview closes'), [False, False], dump)
        self.assertTrue(looks['hover b, click twice']['pinned'])
        self.assertEqual(shown('second click'), [False, False], 'a second click closes it under the pointer' + dump)
        self.assertFalse(looks['second click']['pinned'])
        self.assertEqual(shown('leave and come back'), [False, True], dump)
        self.assertEqual(shown('region selector opens'), [False, False], dump)
        self.assertEqual(shown('region selector closes away'), [False, False], dump)
        self.assertEqual(shown('hover a after'), [True, False], dump)
        self.assertEqual(shown('sidebar opens again'), [False, False], dump)
        self.assertEqual(shown('click pins a under the sidebar'), [True, False], 'a click still opens one' + dump)
        self.assertEqual(shown('the overview opens too'), [False, False], 'each panel that opens closes it' + dump)


class MusicPillPanelTest(ShellHarnessTest):
    SHELL = MUSIC_PILL_HARNESS
    KEPT_SERVICES = ShellHarnessTest.KEPT_SERVICES + ('MprisController.qml', 'Music.qml', 'LeftSidebar.qml', 'Library.qml',
                                                      'Jellyfin.qml', 'Downloads.qml', 'DjMusic.qml')

    def setUp(self):
        super().setUp()
        self.stub_bar_popups(up=False)

    # The sidebar's own tab strip marks the open tab; the pill stays a plain trigger, so one state has one indicator
    def test_the_music_pill_stays_plain_while_the_sidebar_shows_music(self):
        self.assertEqual(json.loads(self.run_harness()['open']), [False, False, False, False])


if __name__ == '__main__':
    unittest.main()
