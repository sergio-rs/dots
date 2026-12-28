#!/usr/bin/env python3
"""The notification popup, in isolated, offscreen Quickshell.

Its toasts, over a stand-in for the notifications and in a plain window, as a layer-shell one can't exist offscreen:
the last one leaves as the others do, its text on it, in a window that stays up until it's gone and takes no click
meanwhile; a group that gets a new message travels to the top as the others make room, growing or not; locking hides
them at once. That Hyprland adds no fade of its own (custom/rules.lua) is for the running desktop.

Its force-monitor option exists: this reads it the way the window's screen binding does: Config.options.notifications.forceMonitor.enable, and Config.qml still
declared that option as `monitor` (end-4 renamed the readers but not the declaration), so every
start logged "TypeError: Cannot read property 'enable' of undefined".
Run with: python3 tests/run.py notification_popup
"""
import json
import re
import unittest

from shell_harness import ShellHarnessTest

HARNESS = '''//@ pragma UseQApplication
//@ pragma Env QT_QUICK_CONTROLS_STYLE=Basic

import qs.modules.common
import QtQuick
import Quickshell

ShellRoot {
    Timer {
        interval: 1500
        running: Config.ready
        onTriggered: {
            const forced = Config.options.notifications.forceMonitor.enable;
            console.log("TEST force monitor: " + forced);
            console.log("TEST load ok: true");
            Qt.quit();
        }
    }
}
'''


class NotificationPopupTest(ShellHarnessTest):
    CONFIG = {}
    SHELL = HARNESS

    def test_it_loads_with_its_force_monitor_option_declared(self):
        values = self.run_harness()
        self.assertEqual(values['force monitor'], 'false', values)


# The service's part the popup reads: its toasts, grouped by app, the latest first
NOTIFICATIONS = '''pragma Singleton
import QtQuick
import Quickshell
Singleton {
    id: root
    property var popupList: []
    property bool popupHovered: false
    property var popupGroupsByAppName: {
        const groups = {};
        for (const notif of root.popupList) {
            groups[notif.appName] = groups[notif.appName] ?? {appName: notif.appName, appIcon: "", notifications: [], time: 0};
            groups[notif.appName].notifications.push(notif);
            groups[notif.appName].time = notif.time;
        }
        return groups;
    }
    property list<string> popupAppNameList: Object.keys(root.popupGroupsByAppName)
        .sort((a, b) => root.popupGroupsByAppName[b].time - root.popupGroupsByAppName[a].time)
    property int sent: 0
    function send(app) {
        const id = ++root.sent;
        root.popupList = [...root.popupList, {notificationId: id, appName: app, appIcon: "", summary: "Title " + id, body: "Body",
            image: "", urgency: "1", actions: [], time: id}];
    }
    function discardNotification(id) {
        root.popupList = root.popupList.filter(notif => notif.notificationId !== id);
    }
    function expire(app) {
        root.popupList = root.popupList.filter(notif => notif.appName !== app);
    }
}
'''

TOASTS = '''//@ pragma UseQApplication
//@ pragma Env QT_QUICK_CONTROLS_STYLE=Basic
import qs
import qs.services
import qs.modules.common
import qs.modules.common.widgets
import qs.modules.ii.notificationPopup
import QtQuick
import Quickshell

ShellRoot {
    id: harness
    NotificationPopup {
        id: popup
    }
    function find(item, test) {
        for (const child of item.children) {
            if (test(child))
                return child;
            const found = harness.find(child, test);
            if (found)
                return found;
        }
        return null;
    }
    // Each toast as drawn: its app's name for a group or its title alone, its left and top, its height and opacity
    function toasts() {
        const list = harness.find(popup.window.contentItem, child => child instanceof ListView);
        return list.contentItem.children.filter(child => child instanceof NotificationGroup).map(group => {
            const card = harness.find(group, child => child.radius !== undefined && child.clip); // Which a swipe moves
            const at = card.mapToItem(list.contentItem, 0, 0);
            return {says: harness.find(group, child => child.objectName === "notificationHeaderName").text,
                x: Math.round(at.x), y: Math.round(at.y), height: Math.round(group.height), opacity: group.opacity};
        });
    }
    function group(name) {
        return harness.find(popup.window.contentItem, child => child instanceof NotificationGroup && child.notificationGroup?.appName === name);
    }
    // What each frame shows from an action until the next one
    property string watching
    property var frames: []
    function watch(name, act) {
        harness.watching = name;
        harness.frames = [];
        act();
    }
    FrameAnimation {
        running: harness.watching.length > 0
        onTriggered: harness.frames.push({up: popup.window.visible, takesClicks: popup.window.mask.item !== null, toasts: harness.toasts()})
    }
    property int at: 0
    property var steps: [
        () => Notifications.send("Mail"),
        () => Notifications.send("Chat"),
        () => harness.watch("moved", () => Notifications.send("Mail")),
        () => {
            harness.group("Mail").toggleExpanded();
            Notifications.send("Chat");
        },
        () => harness.watch("moved growing", () => Notifications.send("Mail")),
        () => harness.watch("one of two", () => Notifications.expire("Mail")),
        () => harness.watch("the last", () => Notifications.expire("Chat")),
        () => Notifications.send("Swiped"),
        () => harness.watch("swiped left", () => harness.group("Swiped").destroyWithAnimation(true)),
        () => Notifications.send("Lone"),
        () => harness.watch("locked", () => GlobalStates.screenLocked = true),
        () => Notifications.expire("Lone"),
        () => harness.watch("unlocked", () => GlobalStates.screenLocked = false),
        () => {
            ForkConfig.options.appearance.reducedMotion = true;
            Notifications.send("Mail");
            Notifications.send("Chat");
        },
        () => harness.watch("moved with Reduce motion", () => Notifications.send("Mail")),
        () => {
            console.log("TEST load ok: true");
            Qt.quit();
        }
    ]
    StepTimer {
        interval: 850 // Past a move and the growth after it
        running: Config.ready && ForkConfig.ready
        onFired: {
            if (harness.watching.length > 0)
                console.log("TEST " + harness.watching + ": " + JSON.stringify(harness.frames));
            harness.watching = "";
            harness.steps[harness.at++]();
        }
    }
}
'''


class ToastsTest(ShellHarnessTest):
    SHELL = TOASTS

    def run_once(self):
        (self.config / 'services/Notifications.qml').write_text(NOTIFICATIONS)
        path = self.config / 'modules/ii/notificationPopup/NotificationPopup.qml'
        text = path.read_text().replace('PanelWindow {', 'FloatingWindow {')
        text = text.replace('Scope {\n', 'Scope {\n    readonly property var window: root\n', 1)
        text = re.sub(r'\n {8}(?:WlrLayershell\.\w+|exclusiveZone|screen): [^\n]*', '', text)
        text = re.sub(r'\n {8}anchors \{\n.*?\n {8}\}', '\n        implicitHeight: 900', text, count=1, flags=re.S)
        path.write_text(text)
        self.frames = {key: json.loads(value) for key, value in self.run_harness().items() if key != 'load ok'}

    def toast(self, watched, says):
        """Each frame's toast of that name, in the frames that have it."""
        return [toast for frame in self.frames[watched] for toast in frame['toasts'] if toast['says'] == says]

    # Where it leaves the window up, it is seen on its way: partly out, partly faded, still saying what it said
    def assert_slides_out(self, watched, says):
        seen = [toast for frame in self.frames[watched] if frame['up'] for toast in frame['toasts']
                if toast['says'] == says and toast['x'] > 0 and 0 < toast['opacity'] < 1]
        self.assertTrue(seen, self.frames[watched])

    def test_a_toast_slides_out_with_its_text(self):
        self.assert_slides_out('one of two', 'Mail')

    def test_the_last_toast_slides_out_as_the_others_do_and_then_the_window_goes(self):
        self.assert_slides_out('the last', 'Chat')
        self.assertFalse(self.frames['the last'][-1]['up'])

    def test_the_last_toast_swiped_left_does_not_come_back_across(self):
        places = [toast['x'] for frame in self.frames['swiped left'] if frame['up'] for toast in frame['toasts'] if toast['opacity'] > 0]
        self.assertLess(min(places), -200, places)
        self.assertEqual(places, sorted(places, reverse=True))

    def test_the_window_takes_no_click_as_the_last_toast_leaves(self):
        self.assertEqual({frame['takesClicks'] for frame in self.frames['the last']}, {False})
        self.assertTrue(self.frames['one of two'][-1]['takesClicks'], 'the toast that stays takes its own')

    # Mail (72 down) and Chat (at the top) swap places: both are seen between the two, neither past either
    def test_a_group_with_a_new_message_travels_to_the_top_as_the_other_makes_room(self):
        for says in ('Mail', 'Title 2'):
            places = [toast['y'] for toast in self.toast('moved', says)]
            self.assertTrue(any(5 < y < 67 for y in places), (says, places))

    # Its own notifications grow it as it travels: once it's there the one under it is right under it, with no gap or
    # overlap left to jump over
    def test_a_group_that_grows_as_it_travels_leaves_the_other_under_it_throughout(self):
        settled = [(mail, chat) for mail, chat in zip(self.toast('moved growing', 'Mail'), self.toast('moved growing', 'Chat')) if mail['y'] == 0]
        self.assertTrue(any(mail['height'] < settled[-1][0]['height'] for mail, _ in settled), 'it was there before it had grown')
        gap = settled[-1][1]['y'] - settled[-1][0]['height']
        self.assertLess(max(abs(chat['y'] - mail['height'] - gap) for mail, chat in settled), 50, settled)

    def test_locking_hides_the_toasts_at_once(self):
        self.assertEqual({frame['up'] for frame in self.frames['locked']}, {False})

    def test_a_toast_that_expired_while_locked_is_not_seen_leaving_after(self):
        self.assertEqual({frame['up'] for frame in self.frames['unlocked']}, {False})

    def test_with_reduce_motion_a_group_is_at_the_top_at_once(self):
        places = {toast['y'] for toast in self.toast('moved with Reduce motion', 'Mail')[2:]}
        self.assertEqual(places, {0})


if __name__ == '__main__':
    unittest.main()
