#!/usr/bin/env python3
"""A popup doesn't expire while the pointer is on the popups, and leaving gives it its whole timeout again rather than
hiding it at once, in isolated, offscreen Quickshell with the real Notifications service.

The shell runs on a D-Bus session of its own (dbus-run-session), never the desktop's, and busctl sends it a
notification that asks to expire after a second. The pointer is on the popups from before it comes, as when the
cursor rests where a popup appears; the test holds it there past the timeout, then leaves.
Run with: python3 tests/run.py notification_hover
"""
import json
import unittest

from shell_harness import ShellHarnessTest

TIMEOUT_MS = 1000

# Starts the shell ("$@"), waits for its notification server, then sends one notification.
SEND = f'''"$@" &
shell=$!
for _ in $(seq 100); do
    busctl --user status org.freedesktop.Notifications >/dev/null 2>&1 && break
    sleep 0.1
done
busctl --user call org.freedesktop.Notifications /org/freedesktop/Notifications org.freedesktop.Notifications \\
    Notify 'susssasa{{sv}}i' Test 0 '' 'Copy finished' '12 photos were copied.' 0 0 {TIMEOUT_MS} >/dev/null
wait $shell
'''

HARNESS = '''//@ pragma UseQApplication
//@ pragma Env QT_QUICK_CONTROLS_STYLE=Basic
import qs.modules.common
import qs.services
import QtQuick
import Quickshell

ShellRoot {
    id: harness
    property var notif: null
    property var seen: ({})
    function finish() {
        console.log("TEST seen: " + JSON.stringify(harness.seen));
        console.log("TEST load ok: true");
        Qt.quit();
    }

    Component.onCompleted: Notifications.popupHovered = true

    Connections {
        target: Notifications
        function onNotify(notif) {
            harness.notif = notif;
            held.start();
        }
    }
    Timer { // Twice its timeout with the pointer on it
        id: held
        interval: TIMEOUT * 2
        onTriggered: {
            harness.seen.heldShown = harness.notif.popup;
            Notifications.popupHovered = false;
            leftHalf.start();
        }
    }
    Timer { // Half its timeout after leaving
        id: leftHalf
        interval: TIMEOUT / 2
        onTriggered: {
            harness.seen.halfAfterLeavingShown = harness.notif.popup;
            leftPast.start();
        }
    }
    Timer { // Past its timeout after leaving
        id: leftPast
        interval: TIMEOUT
        onTriggered: {
            harness.seen.pastTimeoutShown = harness.notif.popup;
            harness.finish();
        }
    }
    Timer { // No notification came: the tests fail on what's missing
        interval: 20000
        running: true
        onTriggered: harness.finish()
    }
}
'''.replace('TIMEOUT', str(TIMEOUT_MS))


class NotificationHoverTest(ShellHarnessTest):
    CONFIG = {}
    SHELL = HARNESS
    KEPT_SERVICES = ShellHarnessTest.KEPT_SERVICES + ('Notifications.qml',)
    COMMAND_PREFIX = ('dbus-run-session', '--', 'bash', '-c', SEND, 'send')

    def run_once(self):
        self.seen = json.loads(self.run_harness()['seen'])

    def test_a_popup_stays_while_the_pointer_is_on_the_popups(self):
        self.assertIs(self.seen.get('heldShown'), True, self.seen)

    def test_leaving_gives_it_its_timeout_again_rather_than_hiding_it(self):
        self.assertIs(self.seen.get('halfAfterLeavingShown'), True, self.seen)

    def test_it_expires_once_that_timeout_passes(self):
        self.assertIs(self.seen.get('pastTimeoutShown'), False, self.seen)


if __name__ == '__main__':
    unittest.main()
