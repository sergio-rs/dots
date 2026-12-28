#!/usr/bin/env python3
"""A script's choice in the overview's search (services/ShellPicker.qml, which hyprlayout.py's
menus use): what a request shows as results, what an answer writes to the reply file, and that the
search widget loads with it, in isolated, offscreen Quickshell (tests/shell_harness.py).
Run with: python3 -m unittest discover -s tests -p 'test_shell_picker_qml.py' -v
"""
import json
import time
import unittest

from shell_harness import ShellHarnessTest, SOURCE

HARNESS = '''//@ pragma UseQApplication
//@ pragma Env QT_QUICK_CONTROLS_STYLE=Basic

import qs.services
import qs.modules.ii.overview
import QtQuick
import Quickshell

ShellRoot {
    id: harnessRoot

    SearchWidget {
        id: searchWidget
    }

    function names() {
        return JSON.stringify(LauncherSearch.results.map(r => r.name));
    }

    Timer {
        interval: 1500
        running: true
        repeat: false
        onTriggered: {
            console.log("TEST load ok: true");
            console.log("TEST bad: " + ShellPicker.open("not json"));
            console.log("TEST idle results: " + harnessRoot.names() + " " + searchWidget.showResults);

            const list = {id: "r1", reply: "REPLY_DIR/list.json", prompt: "Layouts", icon: "view_quilt",
                          items: [{label: "evening", icon: "view_quilt", detail: "4 windows"},
                                  {label: "Choose folder…", icon: "folder_open"}]};
            console.log("TEST open: " + ShellPicker.open(JSON.stringify(list)));
            console.log("TEST list results: " + harnessRoot.names() + " " + searchWidget.showResults);
            console.log("TEST list detail: " + LauncherSearch.results[0].type);
            LauncherSearch.query = "fold";
            console.log("TEST filtered: " + harnessRoot.names());
            LauncherSearch.results[0].execute();
            console.log("TEST after answer: " + ShellPicker.active);
            ShellPicker.dismiss();  // as the overview closing after a choice does: no second reply

            LauncherSearch.query = "";
            const text = {id: "r2", reply: "REPLY_DIR/text.json", prompt: "Layout name", mode: "text",
                          verb: "Save", icon: "save"};
            ShellPicker.open(JSON.stringify(text));
            console.log("TEST text empty: " + harnessRoot.names() + " " + searchWidget.showResults);
            LauncherSearch.query = "evening wall";
            console.log("TEST text typed: " + harnessRoot.names() + " " + LauncherSearch.results[0].verb);
            LauncherSearch.results[0].execute();

            const dismissed = {id: "r3", reply: "REPLY_DIR/dismissed.json", items: [{label: "a"}]};
            ShellPicker.open(JSON.stringify(dismissed));
            ShellPicker.dismiss();
            LauncherSearch.query = "";
            console.log("TEST back to search: " + harnessRoot.names());

            const buttons = {id: "r4", reply: "REPLY_DIR/action.json",
                             items: [{label: "god", actions: [{name: "Rename", icon: "edit"}, {name: "Delete", icon: "delete"}]},
                                     {label: "Save this workspace as…"}]};
            ShellPicker.open(JSON.stringify(buttons));
            console.log("TEST row buttons: " + JSON.stringify(LauncherSearch.results.map(r => r.actions.map(a => a.iconName))));
            LauncherSearch.results[0].actions[1].execute();
            quitTimer.start();
        }
    }
    Timer {
        id: quitTimer
        interval: 500
        onTriggered: Qt.quit()
    }
}
'''

SERVICE_STUBS = {
    'Vikunja.qml': '''pragma Singleton
import QtQuick
import Quickshell
Singleton {
    property bool enabled: true
    function addTask(text) {}
}
''',
    'Cliphist.qml': '''pragma Singleton
import QtQuick
import Quickshell
Singleton {
    property list<string> entries: []
    function entryIsImage(entry) { return false; }
    function fuzzyQuery(search) { return []; }
}
''',
    'Emojis.qml': '''pragma Singleton
import QtQuick
import Quickshell
Singleton {
    function fuzzyQuery(search) { return []; }
}
''',
    'Network.qml': '''pragma Singleton
import QtQuick
import Quickshell
Singleton {
    property string networkName: ""
}
''',
    'SongRec.qml': '''pragma Singleton
import QtQuick
import Quickshell
Singleton {
    property bool running: false
    function toggleRunning() {}
}
''',
}


class ShellPickerTest(ShellHarnessTest):
    def setUp(self):
        super().setUp()
        self.replies = self.scratch / 'replies'
        self.replies.mkdir()
        services = self.config / 'services'
        for name in ('ShellPicker.qml', 'LauncherSearch.qml', 'AppSearch.qml'):
            (services / name).write_text((SOURCE / 'services' / name).read_text())
        for name, stub in SERVICE_STUBS.items():
            (services / name).write_text(stub)
        (self.config / 'shell.qml').write_text(HARNESS.replace('REPLY_DIR', str(self.replies)))

    def reply(self, name):
        path = self.replies / name
        for _ in range(50):
            if path.exists():
                return json.loads(path.read_text())
            time.sleep(0.05)
        return None

    def test_a_request_shows_as_results_and_answers_once(self):
        values = self.run_harness()
        self.assertEqual(values['bad'], 'bad request')
        self.assertEqual(values['idle results'], '[] false')
        self.assertEqual(values['open'], 'ok')
        self.assertEqual(values['list results'], '["evening","Choose folder…"] true')
        self.assertEqual(values['list detail'], '4 windows')
        self.assertEqual(values['filtered'], '["Choose folder…"]')
        self.assertEqual(values['after answer'], 'false')
        self.assertEqual(self.reply('list.json'), {'id': 'r1', 'choice': 1})
        self.assertEqual(values['text empty'], '[] false')
        self.assertEqual(values['text typed'], '["evening wall"] Save')
        self.assertEqual(self.reply('text.json'), {'id': 'r2', 'choice': 'evening wall'})
        self.assertEqual(self.reply('dismissed.json'), {'id': 'r3', 'choice': None})
        self.assertEqual(values['back to search'], '[]')
        self.assertEqual(values['row buttons'], '[["edit","delete"],[]]')
        self.assertEqual(self.reply('action.json'), {'id': 'r4', 'choice': {'index': 0, 'action': 'Delete'}})


if __name__ == '__main__':
    unittest.main()
