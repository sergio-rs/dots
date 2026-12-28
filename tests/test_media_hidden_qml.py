#!/usr/bin/env python3
"""The media pill's and DJ card's hidden paths: MprisController.isHidden in isolated, offscreen
Quickshell (tests/shell_harness.py), on players described by their MPRIS url alone.
Run with: python3 tests/run.py media_hidden
"""
import unittest

from shell_harness import ShellHarnessTest

URLS = ['file:///data/media/private/lol3/a%20b.mp4', 'file:///data/media/private', 'file:///data/media/public/../private/x.mkv',
        'file:///data//media/./private/x.mkv', 'file://localhost/data/media/private/x.mkv', 'file:///data/media/privateer/x.mp4',
        'file:///data/media/Dj%20Music/Schranz/a.mp3', 'https://example.com/private/x.mp4', '']

HARNESS = '''//@ pragma UseQApplication
//@ pragma Env QT_QUICK_CONTROLS_STYLE=Basic

import qs.modules.common
import qs.services
import QtQuick
import Quickshell

ShellRoot {
    Timer {
        interval: 100
        running: Config.ready && ForkConfig.ready // It reads the fork's settings, which load on first use
        onTriggered: {
            const urls = %s;
            console.log("TEST hidden: " + urls.map(url => MprisController.isHidden({metadata: {"xesam:url": url}})).join(" "));
            console.log("TEST no player: " + MprisController.isHidden(null));
            console.log("TEST load ok: true");
            Qt.quit();
        }
    }
}
''' % URLS


class MediaHiddenTest(ShellHarnessTest):
    SHELL = HARNESS
    KEPT_SERVICES = ShellHarnessTest.KEPT_SERVICES + ('MprisController.qml',)
    CONFIG = {'media': {'hiddenPaths': ['/data/media/private']}}

    def test_a_player_on_a_private_file_is_hidden(self):
        values = self.run_harness()
        # Under /data/media/private (spaces encoded, and the path as typed: .., //, ., localhost), and
        # only there: not a folder that merely starts the same, the DJ folder, a web url, or no url.
        self.assertEqual(values['hidden'], 'true true true true true false false false false')
        self.assertEqual(values['no player'], 'false')


if __name__ == '__main__':
    unittest.main()
