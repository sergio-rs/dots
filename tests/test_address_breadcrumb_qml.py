#!/usr/bin/env python3
"""The file picker's path trail (AddressBreadcrumb), in isolated, offscreen Quickshell (tests/shell_harness.py): one
segment per folder after the root's "/", none for a path's empty parts (the root itself, a trailing slash), the
current folder picked, going up keeping the deeper folders (only those inside it), and a click going to that folder,
the root's to "/".
Run with: python3 tests/run.py address_breadcrumb
"""
import json
import unittest

from shell_harness import ShellHarnessTest

HARNESS = '''//@ pragma UseQApplication
//@ pragma Env QT_QUICK_CONTROLS_STYLE=Basic
import qs
import qs.modules.common
import qs.modules.common.widgets
import QtQuick
import QtTest
import Quickshell

ShellRoot {
    FloatingWindow {
        implicitWidth: 600
        implicitHeight: 200
        Column {
            AddressBreadcrumb { id: root; width: 500; height: 36; directory: "/" }
            AddressBreadcrumb { id: trailing; width: 500; height: 36; directory: "/home/user/" }
            AddressBreadcrumb {
                id: deep
                width: 500
                height: 36
                directory: "/home/user/Music"
                property var went: []
                onNavigateToDirectory: path => went.push(path)
            }
            AddressBreadcrumb { id: up; width: 500; height: 36; directory: "/home/user/Pictures/Wallpapers" }
            AddressBreadcrumb { id: sibling; width: 500; height: 36; directory: "/home/user/Pictures2/Old" }
        }
    }
    TestCase { id: test; when: false }
    function segments(trail) {
        const found = [];
        for (let i = 0; i < trail.count; i++) {
            const button = trail.itemAtIndex(i);
            found.push({ text: button.buttonText, picked: button.toggled });
        }
        return found;
    }
    Timer {
        interval: 300
        running: Config.ready
        onTriggered: {
            console.log("TEST root: " + JSON.stringify(segments(root)));
            console.log("TEST trailing: " + JSON.stringify(segments(trailing)));
            up.directory = "/home/user"; // Up: the deeper folders stay on the trail
            console.log("TEST up: " + JSON.stringify(segments(up)));
            sibling.directory = "/home/user/Pictures"; // Not a folder of the trail's, though its name starts it
            console.log("TEST sibling: " + JSON.stringify(segments(sibling)));
            deep.itemAtIndex(0).clicked();
            deep.itemAtIndex(2).clicked();
            console.log("TEST went: " + JSON.stringify(deep.went));
            console.log("TEST load ok: true");
            Qt.quit();
        }
    }
}
'''


class AddressBreadcrumbTest(ShellHarnessTest):
    SHELL = HARNESS

    def run_once(self):
        self.values = {key: json.loads(value) for key, value in self.run_harness().items() if key != 'load ok'}

    def test_the_root_is_one_segment(self):
        self.assertEqual(self.values['root'], [{'text': '/', 'picked': True}])

    def test_a_trailing_slash_adds_no_empty_segment(self):
        self.assertEqual(self.values['trailing'], [
            {'text': '/', 'picked': False}, {'text': 'home', 'picked': False}, {'text': 'user', 'picked': True}])

    def test_going_up_keeps_the_deeper_folders_and_picks_the_current_one(self):
        self.assertEqual(self.values['up'], [{'text': name, 'picked': name == 'user'}
                                             for name in ('/', 'home', 'user', 'Pictures', 'Wallpapers')])

    def test_a_folder_whose_name_only_starts_the_trail_starts_a_new_one(self):
        self.assertEqual(self.values['sibling'], [{'text': name, 'picked': name == 'Pictures'}
                                                  for name in ('/', 'home', 'user', 'Pictures')])

    def test_a_click_goes_to_that_folder(self):
        self.assertEqual(self.values['went'], ['/', '/home/user'])


if __name__ == '__main__':
    unittest.main()
