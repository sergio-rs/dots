#!/usr/bin/env python3
"""A settings page's subpages (modules/common/widgets/ContentPage.qml, ContentSubpage.qml) in isolated, offscreen
Quickshell, as a Pixel settings page's rows that open a page of their own: the row shows only its title, and opening
it puts its rows on the second page under a top bar with its title; going back shows the list again, with the
subpage's row where it was. From the keys it lands at once; with the pointer it slides (SharedAxisPages), so the list
stays in view a while. Another subpage takes the page, the first one's rows going back under its row.
Run with: python3 tests/run.py settings_subpages
"""
import json
import unittest

from shell_harness import ShellHarnessTest

HARNESS = '''//@ pragma UseQApplication
//@ pragma Env QT_QUICK_CONTROLS_STYLE=Basic
import qs.modules.common
import qs.modules.common.widgets
import QtQuick
import Quickshell

ShellRoot {
    id: harness

    function named(item, name) {
        if (item.objectName === name)
            return item;
        for (const child of item.children) {
            const found = harness.named(child, name);
            if (found)
                return found;
        }
        return null;
    }
    // Shown on screen: it and every item up to the page are visible
    function shown(item) {
        for (let at = item; at && at !== page; at = at.parent)
            if (!at.visible || at.opacity === 0)
                return false;
        return true;
    }
    function state() {
        return {
            current: page.current,
            title: harness.named(page, "subpageTitle").text,
            listShown: harness.shown(dock),
            dockRowsShown: harness.shown(dockSwitch),
            fontsRowsShown: harness.shown(fontField),
            dockHeight: Math.round(dock.height)
        };
    }

    FloatingWindow {
        implicitWidth: 700
        implicitHeight: 600
        ContentPage {
            id: page
            anchors.fill: parent
            forceWidth: true
            ContentSection {
                ContentSubpage {
                    id: dock
                    title: "Dock"
                    ConfigSwitch { id: dockSwitch; text: "Enable" }
                }
                ContentSubpage {
                    id: fonts
                    title: "Fonts"
                    StyledText { id: fontField; text: "Google Sans Flex" }
                }
            }
        }
    }

    property var log: ({})
    property int step: 0
    StepTimer {
        interval: 80
        running: Config.ready && ForkConfig.ready
        onFired: {
            const at = harness.step++;
            if (at === 3) harness.log.before = harness.state();
            if (at === 4) { dock.pointerClick = true; dock.clicked(); dock.pointerClick = false; harness.log.sliding = harness.state(); } // The pointer's: it slides
            if (at === 12) harness.log.opened = harness.state();
            if (at === 13) page.back(true); // Escape's: at once
            if (at === 14) harness.log.back = harness.state();
            if (at === 15) { dock.clicked(); page.back(true); fonts.clicked(); harness.log.fontsAtOnce = harness.state(); } // Enter's: at once
            if (at === 22) harness.log.fonts = harness.state();
            if (at === 23) { // Back with the pointer: while the page fades, a click goes to the list, not to it
                page.back(false);
                harness.log.leaving = { backEnabled: harness.named(page, "back").enabled, rowEnabled: dock.enabled };
            }
            if (at === 24) {
                console.log("TEST log: " + JSON.stringify(harness.log));
                console.log("TEST load ok: true");
                Qt.quit();
            }
        }
    }
}
'''


class SettingsSubpagesTest(ShellHarnessTest):
    SHELL = HARNESS

    def run_once(self):
        self.log = json.loads(self.run_harness()['log'])

    def test_a_subpage_is_a_one_line_row_on_the_list(self):
        before = self.log['before']
        self.assertEqual((before['current'], before['listShown'], before['dockRowsShown']), (0, True, False))
        self.assertEqual(before['dockHeight'], 48)

    def test_opening_it_shows_its_rows_under_its_title(self):
        opened = self.log['opened']
        self.assertEqual((opened['current'], opened['title']), (1, 'Dock'))
        self.assertEqual((opened['listShown'], opened['dockRowsShown']), (False, True))

    def test_with_the_pointer_it_slides_rather_than_cutting(self):
        sliding = self.log['sliding']
        self.assertEqual((sliding['current'], sliding['listShown']), (1, True), sliding)

    def test_from_the_keys_it_opens_at_once(self):
        at_once = self.log['fontsAtOnce']
        self.assertEqual((at_once['current'], at_once['listShown'], at_once['fontsRowsShown']), (1, False, True), at_once)

    def test_back_from_the_keys_shows_the_list_at_once(self):
        back = self.log['back']
        self.assertEqual((back['current'], back['listShown'], back['dockRowsShown']), (0, True, False))

    def test_another_subpage_takes_the_page(self):
        fonts = self.log['fonts']
        self.assertEqual((fonts['current'], fonts['title']), (1, 'Fonts'))
        self.assertEqual((fonts['fontsRowsShown'], fonts['dockRowsShown']), (True, False))

    def test_a_page_going_away_takes_no_clicks(self):
        self.assertEqual(self.log['leaving'], {'backEnabled': False, 'rowEnabled': True})


if __name__ == '__main__':
    unittest.main()
