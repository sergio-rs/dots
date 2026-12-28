#!/usr/bin/env python3
"""Load the bar's popups in isolated, offscreen Quickshell
(tests/shell_harness.py), with PopupFrame stubbed so their content lays out in a plain item, and
check they load without QML errors, size to the shared minimum width, and draw in the style they
pick or the one fork.json's bar.popupStyle gives them. The battery popup is left
out: offscreen there is no UPower display device, so Battery's values are undefined.
Run with: python3 tests/run.py bar_popups
"""
import json
import os
import unittest
from unittest import mock

from shell_harness import ShellHarnessTest

# Each popup and the style it picks (PopupFrame.Style: 0 Card, 1 Compact, 2 Glance).
POPUPS = {'ResourcesPopup': 2, 'ClockWidgetPopup': 0, 'WeatherPopup': 2, 'UpdatesPopup': 2, 'GithubPopup': 1,
          'HomePopup': 0, 'MusicPopup': 0, 'CapturePopup': 0,
          'ReadingPopup': 0, 'WatchingPopup': 0, 'PhotosPopup': 0}

HARNESS = '''//@ pragma UseQApplication
//@ pragma Env QT_QUICK_CONTROLS_STYLE=Basic

import qs.modules.common
import qs.modules.ii.bar
import qs.modules.ii.bar.weather
import qs.modules.ii.bar.updates
import qs.modules.ii.bar.github
import qs.modules.ii.bar.homeserver
import qs.modules.ii.bar.music
import QtQuick
import Quickshell

ShellRoot {
    id: harnessRoot
    function head(item) { // The popup's first Popup* piece, which draws in its style
        for (const child of item.children) {
            if (child.popupStyle !== undefined)
                return child;
            const inner = harnessRoot.head(child);
            if (inner)
                return inner;
        }
        return null;
    }
%s
    Timer {
        interval: 1000
        running: Config.ready
        onTriggered: {
%s
            console.log("TEST load ok: true");
            Qt.quit();
        }
    }
}
''' % ('\n'.join(f'    {name} {{ id: p{i} }}' for i, name in enumerate(POPUPS)),
       '\n'.join(f'            console.log("TEST {name}: " + p{i}.contentItem.implicitWidth + " " + p{i}.resolvedStyle + " "'
                 f' + harnessRoot.head(p{i}.contentItem).popupStyle);' for i, name in enumerate(POPUPS)))


class BarPopupsTest(ShellHarnessTest):
    SHELL = HARNESS
    KEPT_SERVICES = ShellHarnessTest.KEPT_SERVICES + ('ResourceUsage.qml', 'Weather.qml', 'SystemUpdates.qml', 'GoogleCalendar.qml',
                                                      'GoogleCloud.qml', 'Homeserver.qml', 'Jellyfin.qml', 'HomeAssistant.qml',
                                                      'DjMusic.qml', 'Vikunja.qml', 'Agenda.qml', 'MprisController.qml',
                                                      'Library.qml', 'Downloads.qml', 'Capture.qml', 'Music.qml', 'LeftSidebar.qml',
                                                      'Immich.qml')
    CONFIG = {}

    def setUp(self):
        super().setUp()
        self.stub_bar_popups()

    def popups(self):
        with mock.patch.dict(os.environ, {'QS_FIXTURE': 'demo'}):  # The services it keeps reach nothing real
            values = self.run_harness()
        return {name: values[name].split() for name in POPUPS}

    def test_the_popups_load_at_the_shared_width_in_their_style(self):
        for name, (width, style, head) in self.popups().items():
            # Compact popups are narrower.
            self.assertGreaterEqual(float(width), 300 if POPUPS[name] == 1 else 340, name)
            self.assertEqual(int(style), POPUPS[name], name)
            if name != 'ClockWidgetPopup':
                # Its head, a Popup* piece, draws in the popup's style.
                self.assertEqual(int(head), POPUPS[name], name)


class BarPopupStyleOverrideTest(BarPopupsTest):
    CONFIG = {'bar': {'googleCalendar': {'enable': True},
                      'popupStyle': {'resources': 'compact', 'updates': 'card', 'clock': 'compact', 'music': 'fancy'}}}

    def test_the_popups_load_at_the_shared_width_in_their_style(self):
        popups = self.popups()
        # fork.json's bar.popupStyle.<name> wins over the popup's own; a value that's no style is ignored.
        self.assertEqual(popups['ResourcesPopup'][1:], ['1', '1'])
        self.assertEqual(popups['UpdatesPopup'][1:], ['0', '0'])
        self.assertGreaterEqual(float(popups['ClockWidgetPopup'][0]), 300)
        self.assertEqual(popups['ClockWidgetPopup'][1], '1')
        self.assertEqual(popups['MusicPopup'][1:], ['0', '0'])
        self.assertEqual(popups['WeatherPopup'][1:], ['2', '2'])


MUSIC_HARNESS = '''//@ pragma UseQApplication
//@ pragma Env QT_QUICK_CONTROLS_STYLE=Basic
import qs.modules.common
import qs.modules.ii.bar.music
import QtQuick
import Quickshell

ShellRoot {
    id: root
    MusicPopup { id: popup }

    function visibleText(item) {
        if (!item.visible)
            return [];
        const texts = typeof item.text === "string" ? [item.text] : [];
        for (const child of item.children)
            texts.push(...root.visibleText(child));
        return texts;
    }

    Timer {
        interval: 1000
        running: Config.ready
        onTriggered: {
            console.log("TEST text: " + JSON.stringify(root.visibleText(popup.contentItem)));
            console.log("TEST load ok: true");
            Qt.quit();
        }
    }
}
'''


class MusicPopupTest(ShellHarnessTest):
    SHELL = MUSIC_HARNESS
    KEPT_SERVICES = BarPopupsTest.KEPT_SERVICES
    CONFIG = {'bar': {'dj': {'enable': True}}, 'library': {'navidromeUrl': 'https://music.example'}}

    def setUp(self):
        super().setUp()
        self.stub_bar_popups()

    def test_the_music_card_opens_the_music_tab_and_its_playlists(self):
        text = json.loads(self.run_harness()['text'])
        self.assertNotIn('Open in sidebar', text)  # A click on the pill opens the tab
        self.assertIn('Playlists', text)


if __name__ == '__main__':
    unittest.main()
