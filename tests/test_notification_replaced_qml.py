#!/usr/bin/env python3
"""A notification sent again under its own number (notify-send -r), as a recording's is once its buttons are no longer
waited for (scripts/videos/record.sh), on the shell's own notification server and a bus of the test's: it changes where it
is. It doesn't come up again and isn't unread again.
Run with: python3 tests/run.py notification_replaced
"""
import json
import unittest

from shell_harness import ShellHarnessTest

HARNESS = '''//@ pragma UseQApplication
//@ pragma Env QT_QUICK_CONTROLS_STYLE=Basic
import qs.modules.common
import qs.services
import QtQuick
import Quickshell

ShellRoot {
    id: harness
    function send(replaced, actions) {
        Quickshell.execDetached(["gdbus", "call", "--session", "--dest", "org.freedesktop.Notifications", "--object-path", "/org/freedesktop/Notifications",
            "--method", "org.freedesktop.Notifications.Notify", "Recorder", String(replaced), "", "Recording saved", "a.mp4 · 2:34", actions, "{}", "@i -1"]);
    }
    function say(key) {
        console.log("TEST " + key + ": " + JSON.stringify({unread: Notifications.unread, popups: Notifications.popupList.length,
            list: Notifications.list.map(notification => [notification.summary, notification.actions.map(action => action.text)])}));
    }
    property int step: 0
    readonly property var steps: [
        [() => Config.ready && Notifications.list !== undefined, () => harness.send(0, "['open', 'Open', 'folder', 'Show in folder']")],
        [() => Notifications.list.length === 1, () => {
            harness.say("sent");
            Notifications.timeoutAll(); // Its popup went, and the sidebar was opened
            Notifications.markAllRead();
            harness.send(Notifications.list[0].notification.id, "@as []");
        }],
        [() => Notifications.list.length > 1 || Notifications.list[0].actions.length === 0, () => {
            harness.say("sent again");
            console.log("TEST load ok: true");
            Qt.quit();
        }],
    ]
    StepTimer {
        interval: 300
        running: harness.step < harness.steps.length
        onFired: {
            const [until, then] = harness.steps[harness.step];
            if (until()) {
                harness.step++;
                then();
            }
        }
    }
}
'''


class NotificationReplacedTest(ShellHarnessTest):
    SHELL = HARNESS
    KEPT_SERVICES = ShellHarnessTest.KEPT_SERVICES + ('Notifications.qml', 'SystemInfo.qml')
    TIMEOUT = 20
    COMMAND_PREFIX = ('dbus-run-session', '--')

    def test_it_changes_in_place_and_is_not_news_again(self):
        seen = {key: json.loads(value) for key, value in self.run_harness().items() if key != 'load ok'}
        self.assertEqual(seen['sent'], {'unread': 1, 'popups': 1, 'list': [['Recording saved', ['Open', 'Show in folder']]]})
        self.assertEqual(seen['sent again'], {'unread': 0, 'popups': 0, 'list': [['Recording saved', []]]})


if __name__ == '__main__':
    unittest.main()
