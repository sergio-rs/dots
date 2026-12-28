#!/usr/bin/env python3
"""The screen translator's overlay, in isolated, offscreen Quickshell (tests/shell_harness.py), with Google Cloud
stubbed so nothing leaves the machine: its loading indicator is hidden once the translation or an error is in, so
the shared SpinnerClock stops instead of ticking 60 times a second under a faded-out scrim, and its error dialog
loads with a message long enough to wrap, shown as written, and a link in the theme's colour. The panel and the region selector are Wayland layers whose types don't
load offscreen: how they look and act is checked in the running shell.
Run with: python3 tests/run.py screen_translator
"""
import json
import unittest

from shell_harness import ShellHarnessTest

HARNESS = '''//@ pragma UseQApplication
//@ pragma Env QT_QUICK_CONTROLS_STYLE=Basic
import qs
import qs.modules.common
import qs.modules.common.widgets
import qs.modules.ii.screenTranslator
import qs.services
import QtQuick
import Quickshell

ShellRoot {
    id: harness
    property var seen: ({ users: [], rates: [] })

    // The dialog's text, the one that opens something
    function said(item) {
        for (const child of Array.from(item.children)) {
            const found = child.textFormat === Text.StyledText && child.text.includes("<a ") ? child : harness.said(child);
            if (found)
                return found;
        }
        return null;
    }
    // Where a click on the text opens something, and what
    function link(text) {
        for (let y = 2; y < text.height; y += 6)
            for (let x = 0; x < text.width; x += 6)
                if (text.linkAt(x, y).length > 0)
                    return text.linkAt(x, y);
        return "";
    }

    FloatingWindow {
        implicitWidth: 800
        implicitHeight: 600
        Loader { // Made once its window is, as the panel's Loader makes it: it reads its window's screen
            id: overlay
            anchors.fill: parent
            active: false
            sourceComponent: ScreenTextOverlay {
                screenshotPath: "/nonexistent/screenshot"
            }
        }
    }
    StepTimer {
        id: steps
        property int step: 0
        interval: 300
        running: ForkConfig.ready
        onFired: {
            if (step > 0) {
                harness.seen.users.push(SpinnerClock.users);
                harness.seen.rates.push(SpinnerClock.ticksPerSecond);
            }
            switch (step++) {
            case 0: overlay.active = true; break;
            case 1:
                overlay.item.errorMessage = "The key's <b>scope</b> was refused: " + "it has expired, ".repeat(12);
                overlay.item.error = true;
                break;
            case 2: // The token arrives late, after an error: the image is read then
                const text = harness.said(overlay.item);
                harness.seen.dialog = { link: harness.link(text), follows: Qt.colorEqual(text.linkColor, Tokens.color.primary),
                    asWritten: text.text.includes("&lt;b&gt;scope&lt;/b&gt;") };
                GoogleCloud.tokenReady = true;
                harness.seen.errorOnceReady = overlay.item.error;
                break;
            case 3: overlay.item.loading = false; break;
            default:
                console.log("TEST seen: " + JSON.stringify(harness.seen));
                console.log("TEST load ok: true");
                Qt.quit();
            }
        }
    }
}
'''

GOOGLE_CLOUD_STUB = '''pragma Singleton
import QtQuick
import Quickshell
Singleton {
    property bool keyError: false
    property bool tokenError: false
    property bool tokenReady: false
    function load() {}
    function setKeyJson(str) { return false }
}
'''

# Reads the image and translates nothing: the overlay stays loading until the harness says otherwise.
CLOUD_API_STUB = '''import QtQuick
import ".."
GCloudApi {
    function annotateImage(imageUri: string) { state = GCloudApi.State.Processing }
    function translateStrings(strings) {}
}
'''


class ScreenTranslatorTest(ShellHarnessTest):
    SHELL = HARNESS

    def install_services(self):
        super().install_services()
        (self.config / 'services/GoogleCloud.qml').write_text(GOOGLE_CLOUD_STUB)
        for name in ('GCloudVision.qml', 'GCloudTranslate.qml'):
            (self.config / 'modules/common/models/gCloud' / name).write_text(CLOUD_API_STUB)

    def run_once(self):
        self.seen = json.loads(self.run_harness()['seen'])

    def test_the_clock_stops_once_the_translation_is_in(self):
        # Loading; an error while loading, its dialog in the indicator's place; loading again; translated.
        self.assertEqual(self.seen['users'], [1, 0, 1, 0], self.seen)
        self.assertEqual(self.seen['rates'], [60, 20, 60, 20], self.seen)

    def test_a_token_that_arrives_late_takes_the_error_away(self):
        self.assertFalse(self.seen['errorOnceReady'], self.seen)

    # Only StyledText follows linkColor; its contrast is tests/test_contrast_qml.py's
    def test_the_errors_link_takes_the_themes_colour_and_the_message_is_shown_as_written(self):
        self.assertEqual(self.seen['dialog'], {'link': 'https://ii.clsty.link/en/ii-qs/02usage/#setting-it-up', 'follows': True, 'asWritten': True})


if __name__ == '__main__':
    unittest.main()
