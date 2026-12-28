#!/usr/bin/env python3
"""The Resources card's apps (ResourcesPopup.qml) in isolated, offscreen Quickshell, on a stand-in for
scripts/resources/apps.py: the apps it lists, End only on those it may end, End asking the script to end that app
(the stand-in only writes down what it was asked; scripts/resources/apps.py's own tests cover the ending), no
read while the card is closed, one list for every copy of the card, and the card as tall before its first read answers
as after it, and when the read fails.

Run with: python3 tests/run.py resources_popup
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
    id: harnessRoot
    function find(item, name) {
        if (item.objectName === name)
            return item;
        for (const child of item.children) {
            const found = harnessRoot.find(child, name);
            if (found)
                return found;
        }
        return null;
    }
    function all(item, name) {
        let found = item.objectName === name ? [item] : [];
        for (const child of item.children)
            found = found.concat(harnessRoot.all(child, name));
        return found;
    }
    function log(name, value) {
        console.log("TEST " + name + ": " + JSON.stringify(value));
    }
    FloatingWindow {
        implicitWidth: 500
        implicitHeight: 800
        ResourcesPopup { id: popup; hoverTarget: Item {} }
        ResourcesPopup { id: copy; hoverTarget: Item {} }
    }
    property int tick: 0
    StepTimer {
        interval: 100
        running: Config.ready
        onFired: {
            harnessRoot.tick += 1;
            const rows = harnessRoot.all(popup, "app").filter(row => row.visible);
            if (harnessRoot.tick === 1)
                harnessRoot.log("waiting", harnessRoot.shows());
            if (harnessRoot.tick === 20 && %(fails)s) {
                harnessRoot.log("failed", harnessRoot.shows());
                console.log("TEST load ok: true");
                Qt.quit();
            }
            if (harnessRoot.tick === 30 || (harnessRoot.tick < 30 && rows.length < 3))
                return;
            if (harnessRoot.tick < 30) {
                harnessRoot.log("read", harnessRoot.shows());
                harnessRoot.log("copy", harnessRoot.all(copy, "app").map(row => row.label));
                harnessRoot.log("apps", rows.map(row => [row.label, harnessRoot.find(row, "end").visible]));
                harnessRoot.find(rows[2], "end").clicked(); // The script refuses it
                harnessRoot.log("refusing", rows[2].ending);
                harnessRoot.log("monitor", harnessRoot.find(popup, "systemMonitor").visible);
                harnessRoot.tick = 30;
                return;
            }
            if (harnessRoot.tick === 40) {
                harnessRoot.log("refused", rows[2].ending);
                harnessRoot.find(rows[0], "end").clicked();
                harnessRoot.find(rows[1], "end").clicked(); // Not endable: nothing is asked
                harnessRoot.log("ending", [rows[0].ending, rows[1].ending]);
            }
            if (harnessRoot.tick === 55) {
                popup.active = false; // Closed, both: no read from here on
                copy.active = false;
                harnessRoot.closedAt = Date.now();
            }
            if (harnessRoot.tick === 100) {
                harnessRoot.log("closed", harnessRoot.closedAt / 1000);
                console.log("TEST load ok: true");
                Qt.quit();
            }
        }
    }
    property real closedAt: 0
    // What the card shows in its apps' place, and how tall it is
    function shows() {
        const busy = harnessRoot.all(popup, "placeholder").filter(row => row.busy).length;
        const row = harnessRoot.find(popup, "placeholder") ?? harnessRoot.find(popup, "app");
        return { height: popup.contentItem.implicitHeight, row: row?.height ?? 0, apps: harnessRoot.all(popup, "app").length,
            placeholders: harnessRoot.all(popup, "placeholder").length, busy: busy, failed: harnessRoot.find(popup, "failed").visible };
    }
}
'''

FAKE = '''#!/usr/bin/env python3
import json, sys, time
if %(fails)s:
    time.sleep(0.5)
    sys.exit('no answer')
with open(%(log)r, 'a') as log:
    log.write(json.dumps([time.time()] + sys.argv[1:]) + "\\n")
if sys.argv[1:] == ['list']:
    time.sleep(0.5)  # As the script waits between its two scans
    print(json.dumps({'apps': [
        {'key': 'scope:zzrender', 'name': 'zzrender', 'appId': 'zzrender', 'memory': 8283750, 'cpu': 12.4, 'endable': True},
        {'key': 'shell', 'name': 'qs', 'appId': 'qs', 'memory': 838860, 'cpu': 2.0, 'endable': False},
        {'key': 'exe:/usr/bin/zzfox', 'name': 'zzfox', 'appId': 'zzfox', 'memory': 4404019, 'cpu': 6.0, 'endable': True}]}))
else:
    print(json.dumps({'ended': 0 if sys.argv[2:] == ['exe:/usr/bin/zzfox'] else 1}))
'''


class ResourcesPopupTest(ShellHarnessTest):
    SHELL = HARNESS % {'fails': 'false'}
    FAILS = False
    KEPT_SERVICES = ShellHarnessTest.KEPT_SERVICES + ('ResourceUsage.qml',)

    def run_once(self):
        self.stub_bar_popups()
        self.calls = self.home / 'apps-calls'
        script = self.config / 'scripts/resources/apps.py'
        script.write_text(FAKE % {'log': str(self.calls), 'fails': self.FAILS})
        self.values = {key: json.loads(value) for key, value in self.run_harness().items() if key != 'load ok'}
        self.asked = [json.loads(line) for line in self.calls.read_text().splitlines()] if self.calls.exists() else []

    def test_it_lists_the_apps_with_end_only_where_it_may_end_one(self):
        self.assertEqual(self.values['apps'], [['zzrender', True], ['Desktop shell', False], ['zzfox', True]])
        self.assertTrue(self.values['monitor'])

    def test_end_asks_the_script_to_end_that_app_alone(self):
        self.assertEqual([call[1:] for call in self.asked if call[1] == 'end'], [['end', 'exe:/usr/bin/zzfox'], ['end', 'scope:zzrender']])
        self.assertEqual(self.values['ending'], [True, False], "the app being ended shows it's on its way")

    def test_an_end_the_script_refuses_stops_showing_its_on_its_way(self):
        self.assertEqual([self.values['refusing'], self.values['refused']], [True, False])

    def test_it_reads_only_while_open(self):
        lists = [call[0] for call in self.asked if call[1] == 'list']
        self.assertGreaterEqual(len(lists), 2, "read on opening, and again once an app was ended")
        self.assertEqual([when for when in lists if when > self.values['closed']], [], "no read once closed (4.5 s on)")

    def test_the_card_is_as_tall_waiting_for_its_first_read_as_with_it(self):
        waiting, read = self.values['waiting'], self.values['read']
        self.assertEqual([waiting['apps'], waiting['placeholders'], waiting['busy'], waiting['failed']], [0, 5, 1, False],
                         "a place for each of the five rows to come, the first one busy")
        self.assertEqual([read['apps'], read['placeholders'], read['failed']], [3, 0, False])
        self.assertEqual(read['row'], waiting['row'], "a row to come is as tall as an app's")
        self.assertEqual(read['height'], waiting['height'], "the three apps read take the five rows' room: nothing moves")

    def test_every_copy_of_the_card_shows_the_one_list(self):
        self.assertEqual(self.values['copy'], [name for name, _ in self.values['apps']])
        first_end = next(at for at, call in enumerate(self.asked) if call[1] == 'end')
        self.assertEqual(len(self.asked[:first_end]), 1, "one read for the two cards open")


class ResourcesReadFailsTest(ShellHarnessTest):
    """The script ends with no answer (the wait never ended)."""
    SHELL = HARNESS % {'fails': 'true'}
    KEPT_SERVICES = ResourcesPopupTest.KEPT_SERVICES
    FAILS = True
    run_once = ResourcesPopupTest.run_once

    def test_a_read_that_fails_says_so_in_the_same_room(self):
        waiting, failed = self.values['waiting'], self.values['failed']
        self.assertEqual([waiting['placeholders'], waiting['failed']], [5, False])
        self.assertEqual([failed['apps'], failed['placeholders'], failed['busy'], failed['failed']], [0, 0, 0, True])
        self.assertEqual(failed['height'], waiting['height'])


if __name__ == '__main__':
    unittest.main()
