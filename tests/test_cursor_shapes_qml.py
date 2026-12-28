#!/usr/bin/env python3
"""The pointer's shape on the shared pieces (DESIGN.md, "Interaction"), in isolated, offscreen Quickshell
(tests/shell_harness.py): the hand on what a click acts on (buttons, bar pills, chips, segments, a tappable row's
plate, an item menu's entries), the arrow on one turned off. Offscreen draws no pointer, so this reads the shape
each piece asks for; that one MouseArea laid over another hides its hand is Qt's, checked in the running shell.
Run with: python3 tests/run.py cursor_shapes
"""
import json
import unittest

from shell_harness import ShellHarnessTest

HARNESS = '''//@ pragma UseQApplication
//@ pragma Env QT_QUICK_CONTROLS_STYLE=Basic
import qs
import qs.services
import qs.modules.common
import qs.modules.common.widgets
import qs.modules.ii.bar
import QtQuick
import Quickshell

ShellRoot {
    id: harness
    FloatingWindow {
        implicitWidth: 400
        implicitHeight: 400
        Column {
            id: column
            width: 360
            spacing: 8
            PopupButton { id: button; label: "Play" }
            PopupButton { id: offButton; label: "Play"; enabled: false }
            PopupButton { id: iconButton; variant: "icon"; symbol: "more_vert" }
            BarPill { id: pill; implicitWidth: 40; implicitHeight: 32 }
            PopupChip { id: chip; label: "All" }
            ConnectedButton { id: segment; label: "Playlists" }
            PopupRow { id: row; width: 360; tappable: true; label: "A row" }
            Item {
                id: menuHost
                width: 360
                height: 200
                ItemMenu { id: menu }
            }
        }
    }
    // The shape a piece's own pointer area asks for: the MouseArea that fills it
    function shapeOf(item) {
        for (const child of item.children)
            if (child.pressAndHoldInterval !== undefined && child.width === item.width && child.height === item.height)
                return child.cursorShape;
        return null;
    }
    readonly property var names: ({ [Qt.ArrowCursor]: "arrow", [Qt.PointingHandCursor]: "hand" })
    function name(shape) {
        return shape === null ? "none" : (harness.names[shape] ?? String(shape));
    }
    function entries() {
        const items = [];
        const walk = item => {
            for (const child of item.children) {
                if (child.pointingHandCursor !== undefined && child.visible)
                    items.push(child);
                walk(child);
            }
        };
        walk(menu);
        return items;
    }
    property int step: 0
    StepTimer {
        interval: 100
        running: ForkConfig.ready
        onFired: {
            if (harness.step++ === 0) {
                menu.openAt(button, "A song", [{ icon: "queue_play_next", text: "Play next", action: () => {} },
                                               { icon: "playlist_add", text: "Add to a playlist", action: () => {} }]);
                return;
            }
            const seen = {};
            for (const [key, item] of Object.entries({ button, offButton, iconButton, pill, chip, segment, plate: row.plate }))
                seen[key] = harness.name(harness.shapeOf(item));
            seen.menuEntries = harness.entries().map(entry => harness.name(harness.shapeOf(entry)));
            console.log("TEST seen: " + JSON.stringify(seen));
            console.log("TEST load ok: true");
            Qt.quit();
        }
    }
}
'''


class CursorShapesTest(ShellHarnessTest):
    SHELL = HARNESS

    def run_once(self):
        self.stub_bar_popups()
        self.seen = json.loads(self.run_harness()['seen'])

    # What a click acts on asks for the hand, bar pills included (they kept end-4's arrow until 2026-12-12)
    def test_what_a_click_acts_on_shows_the_hand(self):
        for key in ('button', 'iconButton', 'pill', 'chip', 'segment', 'plate'):
            self.assertEqual(self.seen[key], 'hand', key)

    def test_a_button_turned_off_shows_the_arrow(self):
        self.assertEqual(self.seen['offButton'], 'arrow')

    def test_an_item_menus_entries_show_the_hand(self):
        self.assertTrue(self.seen['menuEntries'])
        self.assertEqual(set(self.seen['menuEntries']), {'hand'})


if __name__ == '__main__':
    unittest.main()
