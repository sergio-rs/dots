#!/usr/bin/env python3
"""The component gallery (modules/ii/gallery), in isolated, offscreen Quickshell (tests/shell_harness.py): opened by
Gallery's jump(), which `qs ipc call gallery jump <name>` calls, it loads with nothing in its log from its own files
or the components it shows, and each specimen its files name builds its component in one of its states. Which
components need one, and its section in the docs, is tests/test_gallery_lint.py's. jump() takes each page and
specimen by its name, on the qs ipc command line too, and an unknown name lists them and moves nothing. How each state
looks, and where jump() lands, is by eye.
Run with: python3 tests/run.py gallery
"""
import json
import re
import unittest

from shell_harness import EXPECTED_ERRORS, ShellHarnessTest, before_teardown
from test_gallery_lint import specimens

HARNESS = '''//@ pragma UseQApplication
//@ pragma Env QT_QUICK_CONTROLS_STYLE=Basic
import qs
import qs.modules.common
import qs.modules.ii.gallery
import QtQuick
import Quickshell
import Quickshell.Io

ShellRoot {
    id: harness
    Gallery { id: gallery }

    // Each specimen's name, and the type of every object its states hold (not their labels, nor the specimen's own).
    function walk(node, specimen, held, out) {
        const type = String(node).replace(/(_QMLTYPE_\\d+|_QML_\\d+)*\\(0x[0-9a-f]+.*$/, "");
        if (type === "GallerySpecimen") {
            specimen = node.name;
            out[specimen] = out[specimen] ?? [];
            held = false;
        } else if (type === "GalleryState") {
            harness.walk(node.holder, specimen, true, out);
            return;
        } else if (held && specimen !== null && !out[specimen].includes(type)) {
            out[specimen].push(type);
        }
        for (const child of node.data ?? [])
            harness.walk(child, specimen, held, out);
    }

    Timer {
        interval: 300
        running: Config.ready && ForkConfig.ready
        onTriggered: {
            gallery.jump("No such section");
            console.log("TEST closed unknown opens: " + gallery.shown);
            console.log("TEST closed jump: " + gallery.jump("buttons")); // Opens it, its content there at once
            cli.running = true;
        }
    }
    // The way an agent calls it: a word qs ipc takes for itself (`show`) would never reach the gallery
    Process {
        id: cli
        command: ["qs", "ipc", "-p", Quickshell.shellDir, "call", "gallery", "jump", "groupbutton"]
        stdout: StdioCollector { id: cliOut }
        stderr: StdioCollector { id: cliErr }
        onExited: console.log("TEST cli: " + JSON.stringify({ out: cliOut.text.trim(), err: cliErr.text.trim() }))
    }
    Timer {
        interval: 3000
        running: gallery.window !== null
        onTriggered: {
            const specimens = {};
            harness.walk(gallery.window.contentItem, null, false, specimens);
            console.log("TEST specimens: " + JSON.stringify(specimens));
            const names = gallery.sections();
            const shown = names.map(name => gallery.jump(name.toUpperCase()));
            const before = gallery.content.contentY;
            const unknown = gallery.jump("No such section");
            console.log("TEST sections: " + JSON.stringify({ names: names, shown: shown, unknown: unknown,
                moved: gallery.content.contentY !== before }));
            console.log("TEST load ok: true");
            Qt.quit();
        }
    }
}
'''

# A warning or an error Quickshell logs about QML: its file (`@modules/…`, `….qml`) or console.warn's `qml:`. The
# harness's own checks pass a warning that names no error; this one doesn't.
WEATHER_STUB = '''pragma Singleton
import QtQuick
import Quickshell
Singleton { property var data: ({ temp: "14°C", degrees: 14, wCode: "113" }) }
'''

QML_WARNING = re.compile(r'^\s*(WARN|ERROR|CRIT)\b.*(\.qml|@|\bqml:)')


# The services the dock's app and the on-screen keyboard's key read, which the harness leaves out: the key's reads only
# its shift state (its actions, which would type, are off in the gallery), and the app its icon's name
YDOTOOL_STUB = '''pragma Singleton
import QtQuick
import Quickshell
Singleton {
    property int shiftMode: 0
    property list<int> shiftKeys: [42, 54]
}
'''
APP_SEARCH_STUB = '''pragma Singleton
import QtQuick
import Quickshell
Singleton {
    function guessIcon(appId) { return appId; }
    function forWindow(appId) { return { entry: null, name: "", icon: "", symbol: "web_asset" }; }
}
'''


class GalleryTest(ShellHarnessTest):
    SHELL = HARNESS

    def install_services(self):  # The desktop's weather reads the service the harness takes out
        super().install_services()
        (self.config / 'services/Weather.qml').write_text(WEATHER_STUB)

    def run_once(self):
        self.stub_bar_popups()  # A bar popup is a layer window, which offscreen can't show: it lays out in place
        (self.config / 'services/Ydotool.qml').write_text(YDOTOOL_STUB)
        (self.config / 'services/AppSearch.qml').write_text(APP_SEARCH_STUB)
        self.values = self.run_harness()
        self.log = self.last_output
        self.specimens = json.loads(self.values['specimens'])
        self.sections = json.loads(self.values['sections'])

    def test_the_log_holds_no_qml_warning(self):
        warnings = [line for line in before_teardown(self.log).splitlines()
                    if QML_WARNING.search(line) and not any(ok in line for ok in EXPECTED_ERRORS)]
        self.assertEqual(warnings, [])

    # So what tests/test_gallery_lint.py reads in the files is what the gallery shows
    def test_the_gallery_shows_every_specimen_its_files_name(self):
        self.assertEqual(sorted(self.specimens), sorted(specimens()))

    def test_each_specimen_builds_its_component(self):
        missing = sorted(name for name, types in self.specimens.items() if name not in types)
        self.assertEqual(missing, [], 'a specimen that never builds the component it names')

    # `qs ipc call gallery jump <name>` takes each page's title and each specimen's name, in any case, and each once
    def test_jump_takes_every_page_and_specimen_by_its_name(self):
        names = self.sections['names']
        self.assertTrue(set(self.specimens) <= set(names))
        self.assertEqual(len({name.lower() for name in names}), len(names), 'two sections with one name')
        self.assertEqual(self.sections['shown'], ['Showing ' + name for name in names])

    def test_jump_answers_on_the_qs_ipc_command_line(self):
        self.assertEqual(json.loads(self.values['cli']), {'out': 'Showing GroupButton', 'err': ''})

    def test_jump_opens_a_closed_gallery(self):
        self.assertEqual(self.values['closed jump'], 'Showing Buttons')

    def test_jump_of_an_unknown_name_lists_the_names_and_moves_nothing(self):
        self.assertIn('No section named "No such section"', self.sections['unknown'])
        self.assertIn('\n'.join(self.sections['names']), self.sections['unknown'])
        self.assertFalse(self.sections['moved'])
        self.assertEqual(self.values['closed unknown opens'], 'false', 'an unknown name left a shut gallery open')


if __name__ == '__main__':
    unittest.main()
