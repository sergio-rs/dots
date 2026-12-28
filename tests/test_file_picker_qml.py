#!/usr/bin/env python3
"""The shell's file picker (modules/ii/filePicker), as a script's "files" or "folder" request
(services/ShellPicker.qml) opens it, in isolated, offscreen Quickshell (tests/shell_harness.py): what
it lists (folders, and the files of the asked extensions), that files are picked in the order
clicked, and what the reply file gets; the places, the one shown picked, and the tiles' looks, the keys moving the
current tile's fill at once. Thumbnails, the window itself and how it looks need a real display.
Run with: python3 -m unittest discover -s tests -p 'test_file_picker_qml.py' -v
"""
import json
import os
import time
import unittest

from shell_harness import ShellHarnessTest, SOURCE

HARNESS = '''//@ pragma UseQApplication
//@ pragma Env QT_QUICK_CONTROLS_STYLE=Basic

import qs.services
import qs.modules.common
import qs.modules.ii.filePicker
import QtQuick
import Quickshell

ShellRoot {
    id: harnessRoot

    Loader {
        id: loader
        active: ShellPicker.inFiles
        sourceComponent: FilePickerContent {
            width: 1000
            height: 600
        }
    }

    function names() {
        const model = loader.item.folderModel;
        const out = [];
        for (let i = 0; i < model.count; i++)
            out.push(model.get(i, "fileName"));
        return JSON.stringify(out);
    }
    function indexOf(name) {
        const model = loader.item.folderModel;
        for (let i = 0; i < model.count; i++)
            if (model.get(i, "fileName") === name)
                return i;
        return -1;
    }

    Component.onCompleted: {
        Persistent.states.filePicker.sortField = "name";
        console.log("TEST open: " + ShellPicker.open(JSON.stringify({
            id: "f1", reply: "REPLY_DIR/files.json", mode: "files", start: "MEDIA_DIR",
            extensions: ["mp4", "mkv"], multiple: true, places: [{name: "Drive", path: "MEDIA_DIR"}]
        })));
    }

    Timer {
        interval: 1500
        running: true
        onTriggered: {
            console.log("TEST load ok: " + (loader.item !== null));
            console.log("TEST listed: " + harnessRoot.names());
            loader.item.activate(harnessRoot.indexOf("b.mp4"), false);
            loader.item.activate(harnessRoot.indexOf("a.MKV"), false);
            loader.item.activate(harnessRoot.indexOf("c.mp4"), false);
            loader.item.activate(harnessRoot.indexOf("c.mp4"), false); // unpicked again
            console.log("TEST picked: " + JSON.stringify(loader.item.picked.map(p => p.split("/").pop())));
            // click c.mp4, then Shift+click the first folder: the files between, from c.mp4 on
            const before = loader.item.picked;
            loader.item.picked = [];
            loader.item.activate(harnessRoot.indexOf("c.mp4"), false);
            loader.item.pickRange(0);
            console.log("TEST range: " + JSON.stringify(loader.item.picked.map(p => p.split("/").pop())));
            loader.item.picked = before;
            loader.item.handleKey({key: Qt.Key_F, modifiers: Qt.ControlModifier, text: "", accepted: false});
            loader.item.handleKey({key: Qt.Key_D, modifiers: 0, text: "d", accepted: false});
            deepStage.start();
        }
    }
    Timer {
        id: deepStage
        interval: 1200  // the search waits for typing to stop, then runs find
        onTriggered: {
            console.log("TEST found: " + JSON.stringify(loader.item.found.map(e => [e.fileName, e.folder, e.fileIsDir])));
            loader.item.activate(0, false);  // the one found in a folder below: picked from here
            console.log("TEST picked deep: " + JSON.stringify(loader.item.picked.map(p => p.split("/").pop())));
            loader.item.togglePicked(loader.item.picked[2]);
            loader.item.handleKey({key: Qt.Key_Escape, modifiers: 0, text: "", accepted: false});
            console.log("TEST after esc: " + loader.item.deepSearch + " " + ShellPicker.inFiles + " " + harnessRoot.names());
            loader.item.activate(harnessRoot.indexOf("sub 100% (a)"), false);
            stage2.start();
        }
    }
    Timer {
        id: stage2
        interval: 500  // the model says its folder changed once it has read it
        onTriggered: {
            console.log("TEST entered: " + loader.item.currentDirectory.split("/").pop());
            // Enter sends what was picked, not the (unpicked) tile under the pointer
            loader.item.handleKey({key: Qt.Key_Return, modifiers: 0, text: "", accepted: false});
            console.log("TEST answered: " + ShellPicker.inFiles);

            ShellPicker.open(JSON.stringify({id: "f2", reply: "REPLY_DIR/folder.json", mode: "folder", start: "MEDIA_DIR/sub 100% (a)"}));
            Qt.callLater(() => {
                loader.item.confirm();
                ShellPicker.open(JSON.stringify({id: "f3", reply: "REPLY_DIR/esc.json", mode: "files", start: "MEDIA_DIR"}));
                Qt.callLater(() => {
                    loader.item.handleKey({key: Qt.Key_Escape, modifiers: 0, text: "", accepted: false});
                    // a folder Qt can't list ("#"): handed back for the script's own dialog
                    ShellPicker.open(JSON.stringify({id: "f4", reply: "REPLY_DIR/hash.json", mode: "files", start: "MEDIA_DIR"}));
                    Qt.callLater(() => {
                        loader.item.setDirectory("MEDIA_DIR/tag #1");
                        quitTimer.start();
                    });
                });
            });
        }
    }
    Timer {
        id: quitTimer
        interval: 500
        onTriggered: Qt.quit()
    }
}
'''

SORT_HARNESS = '''//@ pragma UseQApplication
//@ pragma Env QT_QUICK_CONTROLS_STYLE=Basic

import qs.services
import qs.modules.common
import qs.modules.ii.filePicker
import QtQuick
import Quickshell

ShellRoot {
    id: harnessRoot

    Loader {
        id: loader
        active: ShellPicker.inFiles
        sourceComponent: FilePickerContent {
            width: 1000
            height: 600
        }
    }

    function names() {
        const model = loader.item.folderModel;
        const out = [];
        for (let i = 0; i < model.count; i++)
            out.push(model.get(i, "fileName"));
        return JSON.stringify(out);
    }

    Component.onCompleted: ShellPicker.open(JSON.stringify({
        id: "s1", reply: "REPLY_DIR/sort.json", mode: "files", start: "MEDIA_DIR", extensions: ["mp4"]
    }))

    Timer {
        interval: 1500
        running: true
        onTriggered: {
            console.log("TEST load ok: " + (loader.item !== null));
            console.log("TEST by default: " + harnessRoot.names());
            Persistent.states.filePicker.sortField = "size";
            sized.start();
        }
    }
    Timer {
        id: sized
        interval: 500
        onTriggered: {
            console.log("TEST by size: " + harnessRoot.names());
            Persistent.states.filePicker.sortReversed = true;
            reversed.start();
        }
    }
    Timer {
        id: reversed
        interval: 500
        onTriggered: {
            console.log("TEST by size reversed: " + harnessRoot.names());
            Qt.quit();
        }
    }
}
'''


class FilePickerSortTest(ShellHarnessTest):
    def setUp(self):
        super().setUp()
        self.replies = self.scratch / 'replies'
        self.replies.mkdir()
        self.media = self.scratch / 'media'
        (self.media / 'sub').mkdir(parents=True)
        for name, size, mtime in (('a.mp4', 10, 200), ('b.mp4', 3000, 100), ('c.mp4', 200, 300)):
            (self.media / name).write_bytes(b'x' * size)
            os.utime(self.media / name, (mtime, mtime))
        services = self.config / 'services'
        (services / 'ShellPicker.qml').write_text((SOURCE / 'services/ShellPicker.qml').read_text())
        (self.config / 'shell.qml').write_text(
            SORT_HARNESS.replace('REPLY_DIR', str(self.replies)).replace('MEDIA_DIR', str(self.media)))

    def test_newest_first_by_default_then_by_size_either_way_with_folders_first(self):
        values = self.run_harness()
        self.assertEqual(values['by default'], '["sub","c.mp4","a.mp4","b.mp4"]')
        self.assertEqual(values['by size'], '["sub","b.mp4","c.mp4","a.mp4"]')
        self.assertEqual(values['by size reversed'], '["sub","a.mp4","c.mp4","b.mp4"]')


class FilePickerTest(ShellHarnessTest):
    def setUp(self):
        super().setUp()
        self.replies = self.scratch / 'replies'
        self.replies.mkdir()
        self.media = self.scratch / 'media'
        (self.media / 'sub 100% (a)').mkdir(parents=True)  # URL syntax in a folder's name
        (self.media / 'tag #1').mkdir()
        for name in ('b.mp4', 'a.MKV', 'c.mp4', 'notes.txt', 'sub 100% (a)/d.mp4'):
            (self.media / name).write_bytes(b'')
        services = self.config / 'services'
        (services / 'ShellPicker.qml').write_text((SOURCE / 'services/ShellPicker.qml').read_text())
        (self.config / 'shell.qml').write_text(
            HARNESS.replace('REPLY_DIR', str(self.replies)).replace('MEDIA_DIR', str(self.media)))

    def reply(self, name):
        path = self.replies / name
        for _ in range(50):
            if path.exists():
                return json.loads(path.read_text())
            time.sleep(0.05)
        return None

    def test_files_are_picked_in_order_and_folders_open(self):
        values = self.run_harness()
        self.assertEqual(values['open'], 'ok')
        self.assertEqual(values['load ok'], 'true')
        self.assertEqual(values['listed'], '["sub 100% (a)","tag #1","a.MKV","b.mp4","c.mp4"]')
        self.assertEqual(values['picked'], '["b.mp4","a.MKV"]')
        self.assertEqual(values['range'], '["c.mp4","b.mp4","a.MKV"]')
        # only d.mp4, one folder down, has a "d" in its name
        self.assertEqual(values['found'], '[["d.mp4","sub 100% (a)",false]]')
        self.assertEqual(values['picked deep'], '["b.mp4","a.MKV","d.mp4"]')
        self.assertEqual(values['after esc'], 'false true ["sub 100% (a)","tag #1","a.MKV","b.mp4","c.mp4"]')
        self.assertEqual(values['entered'], 'sub 100% (a)')
        self.assertEqual(values['answered'], 'false')
        self.assertEqual(self.reply('files.json'),
                         {'id': 'f1', 'choice': [str(self.media / 'b.mp4'), str(self.media / 'a.MKV')]})
        self.assertEqual(self.reply('folder.json'), {'id': 'f2', 'choice': [str(self.media / 'sub 100% (a)')]})
        self.assertEqual(self.reply('esc.json'), {'id': 'f3', 'choice': None})
        self.assertEqual(self.reply('hash.json'), {'id': 'f4', 'choice': {'fallback': str(self.media / 'tag #1')}})


LOOK_HARNESS = '''//@ pragma UseQApplication
//@ pragma Env QT_QUICK_CONTROLS_STYLE=Basic

import qs.services
import qs.modules.common
import qs.modules.common.functions
import qs.modules.ii.filePicker
import QtQuick
import QtTest
import Quickshell

ShellRoot {
    id: harness

    function all(item, test, out) {
        out = out ?? [];
        for (const child of item.children) {
            if (test(child))
                out.push(child);
            harness.all(child, test, out);
        }
        return out;
    }
    function places() {
        return harness.all(harness.content, c => c.popupSegment === true && c.label !== undefined)
            .map(row => ({ label: row.label, picked: row.selected }));
    }
    function tiles() {
        return harness.all(harness.content, c => c.fileModelData !== undefined && c.pickedOrder !== undefined)
            .sort((a, b) => a.y - b.y || a.x - b.x);
    }
    function look(tile) {
        const fill = tile.children.find(c => c.goal !== undefined);
        return { name: tile.fileModelData.fileName, current: tile.current, picked: tile.pickedOrder, fill: String(fill.color),
                 atGoal: Qt.colorEqual(fill.color, fill.goal) };
    }

    TestCase { id: keys; when: false }

    readonly property var content: loader.item
    FloatingWindow {
        implicitWidth: 1000
        implicitHeight: 600
        Loader { // As the shell has it: made once the request is open
            id: loader
            anchors.fill: parent
            active: ShellPicker.inFiles
            sourceComponent: FilePickerContent {}
        }
    }

    Component.onCompleted: {
        Persistent.states.filePicker.sortField = "name";
        Persistent.states.filePicker.sortReversed = false;
        ShellPicker.open(JSON.stringify({
            id: "l1", reply: "REPLY_DIR/look.json", mode: "files", start: "MEDIA_DIR", multiple: true,
            places: [{name: "Drive", path: "MEDIA_DIR"}]
        }));
    }

    StepTimer {
        interval: 100
        running: true
        onFired: {
            if (!harness.content || harness.tiles().length < 3)
                return;
            running = false;
            harness.content.togglePicked(harness.tiles()[1].fileModelData.filePath);
            settle.start();
        }
    }
    Timer {
        id: settle
        interval: 400
        onTriggered: {
            console.log("TEST places: " + JSON.stringify(harness.places()));
            console.log("TEST before: " + JSON.stringify(harness.tiles().map(harness.look)));
            keys.mouseClick(harness.all(harness.content, c => c.popupSegment === true && c.label === "Drive")[0].plate);
            keys.keyClick(Qt.Key_Right); // After the click on a place, as the arrows must still move the grid
            console.log("TEST after key: " + JSON.stringify(harness.tiles().map(harness.look)));
            harness.tiles()[0].entered(); // The pointer rests on a tile, its fade let end, then the keys pick everything
            pickAll.start();
        }
    }
    Timer {
        id: pickAll
        interval: 400
        onTriggered: {
            keys.keyClick(Qt.Key_A, Qt.ControlModifier);
            console.log("TEST after pick all: " + JSON.stringify(harness.tiles().map(harness.look)));
            keys.mouseClick(harness.all(harness.content, c => c.popupSegment === true && c.label === "Home")[0].plate);
            wentHome.start();
        }
    }
    Timer {
        id: wentHome
        interval: 500 // The model says its folder changed once it has read it
        onTriggered: {
            console.log("TEST went home: " + (harness.content.currentDirectory === FileUtils.trimFileProtocol(Directories.home)));
            console.log("TEST load ok: true");
            Qt.quit();
        }
    }
}
'''


class FilePickerLookTest(ShellHarnessTest):
    def run_once(self):
        replies = self.scratch / 'replies'
        replies.mkdir()
        media = self.scratch / 'media'
        media.mkdir()
        for name in ('a.txt', 'b.txt', 'c.txt'):
            (media / name).write_bytes(b'x')
        services = self.config / 'services'
        (services / 'ShellPicker.qml').write_text((SOURCE / 'services/ShellPicker.qml').read_text())
        (self.config / 'shell.qml').write_text(
            LOOK_HARNESS.replace('REPLY_DIR', str(replies)).replace('MEDIA_DIR', str(media)))
        self.values = {key: json.loads(value) for key, value in self.run_harness().items()}

    def test_the_places_are_the_usual_ones_then_the_scripts_and_the_folder_shown_is_picked(self):
        self.assertEqual(self.values['places'], [
            {'label': name, 'picked': name == 'Drive'} for name in ('Home', 'Videos', 'Pictures', 'Downloads', 'Drive')])

    def test_the_current_tile_and_a_picked_one_each_look_apart(self):
        before = self.values['before']
        self.assertEqual([(t['name'], t['current'], t['picked']) for t in before],
                         [('a.txt', True, 0), ('b.txt', False, 1), ('c.txt', False, 0)])
        self.assertEqual(len({t['fill'] for t in before}), 3, before)

    def test_after_a_place_click_the_right_key_moves_the_current_fill_at_once(self):
        before = {t['name']: t for t in self.values['before']}
        after = {t['name']: t for t in self.values['after key']}
        self.assertEqual([after[name]['current'] for name in ('a.txt', 'b.txt', 'c.txt')], [False, True, False])
        self.assertTrue(all(t['atGoal'] for t in after.values()), after)
        self.assertEqual(after['a.txt']['fill'], before['c.txt']['fill'], 'the tile left is back at rest')
        self.assertNotEqual(after['b.txt']['fill'], before['b.txt']['fill'], 'a picked tile that is current shows it')

    def test_ctrl_a_picks_every_tile_its_plate_at_once(self):
        tiles = self.values['after pick all']
        self.assertEqual([t['picked'] for t in tiles], [2, 1, 3])
        self.assertTrue(all(t['atGoal'] for t in tiles), tiles)

    def test_a_click_on_a_place_goes_there(self):
        self.assertTrue(self.values['went home'])


if __name__ == '__main__':
    unittest.main()
