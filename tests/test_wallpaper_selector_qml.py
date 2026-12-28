#!/usr/bin/env python3
"""The wallpaper selector's content, in isolated, offscreen Quickshell (tests/shell_harness.py), over a folder of three
and stand-ins for the services it reads: the quick folders are the real ones (no stand-in row between the groups),
a new selector searches for nothing, whatever the last one searched for;
the folder shown is the one picked and a click on another goes there; the wallpaper in use and the cell Enter picks
each look apart from the rest; and after a click on a folder, the Right key moves that cell, its fill at once
(DESIGN.md, "Motion"). How it looks is by eye.
Run with: python3 tests/run.py wallpaper_selector
"""
import json
import unittest

from shell_harness import ShellHarnessTest

WALLPAPERS_STUB = '''pragma Singleton
import QtQuick
import Qt.labs.folderlistmodel
import Quickshell
import qs.modules.common
import qs.modules.common.functions

Singleton {
    id: root
    property alias directory: folderModel.folder
    readonly property string effectiveDirectory: FileUtils.trimFileProtocol(folderModel.folder.toString())
    property alias folderModel: folderModel
    property string searchQuery: "TM" // What a selector closed before this one was searching for
    readonly property bool thumbnailGenerationRunning: false
    property real thumbnailGenerationProgress: 0
    property var wentTo: []
    signal changed()
    signal thumbnailGenerated(directory: string)
    signal thumbnailGeneratedFile(filePath: string)
    function setDirectory(path) { root.wentTo.push(path); }
    function generateThumbnail(size) {}
    function select(path, dark) {}
    function navigateBack() {}
    function navigateForward() {}
    function navigateUp() {}
    function randomFromCurrentFolder() {}
    function openFallbackPicker(dark) {}
    FolderListModel {
        id: folderModel
        folder: Qt.resolvedUrl(`${Directories.pictures}/Wallpapers`)
        showDirsFirst: true
        sortField: FolderListModel.Name
    }
}
'''

IMAGES_STUB = '''pragma Singleton
import QtQuick
import Quickshell

Singleton {
    readonly property var validImageTypes: ["png"]
    readonly property var thumbnailSizes: ({ "normal": 128 })
    function isValidImageByName(name) { return false; }
    function thumbnailSizeNameForDimensions(width, height) { return "normal"; }
}
'''

CLIPHIST_STUB = '''pragma Singleton
import QtQuick
import Quickshell

Singleton {
    property var entries: []
}
'''

HARNESS = '''//@ pragma UseQApplication
//@ pragma Env QT_QUICK_CONTROLS_STYLE=Basic
import qs
import qs.services
import qs.modules.common
import qs.modules.common.functions
import qs.modules.ii.wallpaperSelector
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
    function folders() {
        return harness.all(content, c => c.popupSegment === true && c.label !== undefined)
            .map(row => ({ label: row.label, picked: row.selected }));
    }
    function cells() {
        return harness.all(content, c => c.fileModelData !== undefined && c.inUse !== undefined)
            .sort((a, b) => a.y - b.y || a.x - b.x);
    }
    function look(cell) {
        const fill = cell.children.find(c => c.goal !== undefined);
        return { name: cell.fileModelData.fileName, current: cell.current, inUse: cell.inUse, fill: String(fill.color),
                 atGoal: Qt.colorEqual(fill.color, fill.goal) };
    }

    TestCase { id: keys; when: false }

    FloatingWindow {
        implicitWidth: Appearance.sizes.wallpaperSelectorWidth
        implicitHeight: Appearance.sizes.wallpaperSelectorHeight
        WallpaperSelectorContent {
            id: content
            anchors.fill: parent
        }
    }

    StepTimer {
        interval: 100
        running: Config.ready
        onFired: {
            if (harness.cells().length < 3)
                return;
            running = false;
            Config.options.background.wallpaperPath = `${Wallpapers.effectiveDirectory}/b`;
            settle.start();
        }
    }
    Timer {
        id: settle
        interval: 400
        onTriggered: {
            console.log("TEST search: " + JSON.stringify(Wallpapers.searchQuery));
            console.log("TEST folders: " + JSON.stringify(harness.folders()));
            keys.mouseClick(harness.all(content, c => c.popupSegment === true && c.label === "Home")[0].plate);
            console.log("TEST went: " + JSON.stringify(Wallpapers.wentTo.map(p => p === Directories.home ? "home" : p)));
            console.log("TEST before: " + JSON.stringify(harness.cells().map(harness.look)));
            keys.keyClick(Qt.Key_Right); // After the click on a folder, as the arrows must still move the grid
            console.log("TEST after key: " + JSON.stringify(harness.cells().map(harness.look)));
            harness.say();
            Wallpapers.searchQuery = "";
            Wallpapers.directory = Qt.resolvedUrl(`${Directories.pictures}/Empty`);
            empty.start();
        }
    }
    property var words: []
    function say() {
        const nothing = harness.all(content, c => c.objectName === "nothingHere")[0];
        harness.words.push(nothing?.visible ? nothing.text : "");
    }
    Timer {
        id: empty
        interval: 400
        onTriggered: {
            harness.say();
            Wallpapers.searchQuery = "sea";
            harness.say();
            console.log("TEST words: " + JSON.stringify(harness.words));
            console.log("TEST load ok: true");
            Qt.quit();
        }
    }
}
'''


class WallpaperSelectorTest(ShellHarnessTest):
    SHELL = HARNESS

    def run_once(self):
        walls = self.home / 'Pictures/Wallpapers'
        (self.home / 'Pictures/Empty').mkdir(parents=True)
        for name in ('a', 'b', 'c'):
            (walls / name).mkdir(parents=True)
        services = self.config / 'services'
        (services / 'Wallpapers.qml').write_text(WALLPAPERS_STUB)
        (services / 'Images.qml').write_text(IMAGES_STUB)
        (services / 'Cliphist.qml').write_text(CLIPHIST_STUB)
        self.values = {key: json.loads(value) for key, value in self.run_harness().items() if key != 'load ok'}

    def test_the_quick_folders_are_the_real_ones_and_the_one_shown_is_picked(self):
        self.assertEqual(self.values['folders'], [
            {'label': name, 'picked': name == 'Wallpapers'}
            for name in ('Home', 'Documents', 'Downloads', 'Pictures', 'Videos', 'Wallpapers')])

    def test_a_new_selector_drops_the_last_ones_search(self):
        self.assertEqual(self.values['search'], '')

    def test_a_click_on_a_quick_folder_goes_there(self):
        self.assertEqual(self.values['went'], ['home'])

    def test_the_wallpaper_in_use_and_the_current_cell_each_look_apart(self):
        before = {cell['name']: cell for cell in self.values['before']}
        self.assertEqual([(c['name'], c['current'], c['inUse']) for c in self.values['before']],
                         [('a', True, False), ('b', False, True), ('c', False, False)])
        self.assertEqual(len({before[name]['fill'] for name in 'abc'}), 3, before)

    def test_after_a_folder_click_the_right_key_moves_the_current_fill_at_once(self):
        before = {cell['name']: cell for cell in self.values['before']}
        after = {cell['name']: cell for cell in self.values['after key']}
        self.assertEqual([after[name]['current'] for name in 'abc'], [False, True, False])
        self.assertTrue(all(cell['atGoal'] for cell in after.values()), after)
        self.assertEqual(after['a']['fill'], before['c']['fill'], 'the cell left is back at rest')

    def test_an_empty_folder_and_a_search_with_no_match_say_so(self):
        self.assertEqual(self.values['words'], ['', 'No wallpapers here', 'Nothing here matches'])


if __name__ == '__main__':
    unittest.main()
