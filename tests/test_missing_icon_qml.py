#!/usr/bin/env python3
"""No image-missing placeholder where an icon can't be found, in isolated, offscreen Quickshell: a desktop action with
no Icon= of its own (Firefox's New Window) shows its app's icon in the launcher, as the Pixel's shortcuts do, and a
notification whose app icon can't be found shows the shell's symbol, as one with no icon at all does. A tray icon that
would draw Quickshell's magenta and black placeholder (an app that publishes neither an icon name nor a pixmap) shows its
fallback, and an app whose desktop entry gives its icon as a file path gets that file. An app the launcher finds whose
icon can't be found (no Icon=, a name no theme has, a file that is gone) shows the app symbol, in its cell and on its
shortcut's row, and so does any icon drawn with IconOrSymbol, as a file whose type has no icon shows the file symbol
and a picture that won't load the picture symbol.

The real launcher search (LauncherSearch, AppSearch) reads a stand-in desktop entry and icon from the shell's own HOME.
Run with: python3 tests/run.py missing_icon
"""
import json
import unittest
from pathlib import Path

from shell_harness import ShellHarnessTest, SOURCE
from test_shell_picker_qml import SERVICE_STUBS

DESKTOP_ENTRY = '''[Desktop Entry]
Type=Application
Name=Zzstandin Viewer
Exec=true
Icon=ICON_FILE
Actions=new-window;

[Desktop Action new-window]
Name=New Window
Exec=true --new-window
'''

PATH_APP = 'zzstandin-pathapp'

# Apps whose icon can't be drawn, by what their entry says of it; each with a shortcut that has no icon of its own
WORST = {'Zzworst None': '', 'Zzworst Lacks': 'Icon=no-such-icon-anywhere\n', 'Zzworst Gone': 'Icon=/nonexistent/zzworst/icon.png\n'}
WORST_ENTRY = '''[Desktop Entry]
Type=Application
Name={name}
Exec=true
{icon}Actions=again;

[Desktop Action again]
Name=Again
Exec=true --again
'''

ICON = '<svg xmlns="http://www.w3.org/2000/svg" width="16" height="16"><rect width="16" height="16"/></svg>\n'

HARNESS = '''//@ pragma UseQApplication
//@ pragma Env QT_QUICK_CONTROLS_STYLE=Basic

import qs.modules.common
import qs.modules.common.widgets
import qs.modules.ii.overview
import qs.services
import QtQuick
import Quickshell

ShellRoot {
    id: harnessRoot

    FloatingWindow {
        visible: true
        implicitWidth: 600
        implicitHeight: 800
        SearchWidget {
            id: searchWidget
        }
        Row {
            y: 700
            NotificationAppIcon { objectName: "found"; appIcon: "ICON_FILE" } // A path: CI's Qt has no icon theme
            NotificationAppIcon { objectName: "unknown"; appIcon: "no-such-icon-anywhere" }
            NotificationAppIcon { objectName: "none"; appIcon: "" }
            NotificationAppIcon { objectName: "imageFound"; image: "IMAGE"; appIcon: "ICON_FILE" } // Its app's badge on the image
            NotificationAppIcon { objectName: "imageUnknown"; image: "IMAGE"; appIcon: "no-such-icon-anywhere" }
            // No fallback: Quickshell draws its placeholder, the one a tray item with no icon gets
            FallbackIconImage { id: placeholderIcon; preferred: Quickshell.iconPath("no-such-icon-anywhere"); fallback: Quickshell.iconPath("ICON_FILE") }
            FallbackIconImage { id: foundIcon; preferred: Quickshell.iconPath("ICON_FILE"); fallback: Quickshell.iconPath("no-such-icon-anywhere") }
            // From a folder of its app's own, as a tray item may name one: there, and gone from it
            FallbackIconImage { id: ownFolder; preferred: "image://icon/org.stand.In.tray?path=CONFIG_DIR"; fallback: Quickshell.iconPath("ICON_FILE") }
            FallbackIconImage { id: ownFolderGone; preferred: "image://icon/no-such-icon-anywhere?path=CONFIG_DIR"; fallback: Quickshell.iconPath("ICON_FILE") }
            IconOrSymbol { objectName: "drawn"; icon: "ICON_FILE"; symbol: "apps" }
            IconOrSymbol { objectName: "lacked"; icon: "no-such-icon-anywhere"; symbol: "computer" }
            IconOrSymbol { objectName: "gone"; icon: "/nonexistent/zzworst/icon.png"; symbol: "apps" }
            IconOrSymbol { objectName: "unnamed"; icon: ""; symbol: "dashboard" }
            IconOrSymbol { objectName: "noPicture"; icon: "NOT_A_PICTURE"; symbol: "apps" } // A file, but no image
            // `file` names no type for a file that isn't there, so no theme has an icon for it
            DirectoryIcon { objectName: "untyped"; width: 48; height: 48; fileModelData: ({ fileIsDir: false, fileName: "gone.zzworst", filePath: "/nonexistent/zzworst/gone.zzworst", fileUrl: "file:///nonexistent/zzworst/gone.zzworst" }) }
            // A picture by its header, cut short: it won't load
            DirectoryIcon { objectName: "cutShort"; width: 48; height: 48; fileModelData: ({ fileIsDir: false, fileName: "cut-short.png", filePath: "CUT_SHORT", fileUrl: "file://CUT_SHORT" }) }
        }
    }

    // The icon sources it draws, and whether it draws a symbol instead
    function shown(item, out) {
        for (const child of item.children ?? []) {
            if (!child.visible)
                continue;
            const source = String(child.source ?? "");
            if (source.startsWith("image://icon/") && !out.sources.includes(source)) // IconImage's Image has its source too
                out.sources.push(source);
            if (child.hasOwnProperty("iconSize") && child.text)
                out.symbol = true;
            harnessRoot.shown(child, out);
        }
        return out;
    }
    // The symbol it draws, "" with none
    function glyph(item) {
        for (const child of item.children ?? []) {
            if (!child.visible)
                continue;
            const found = child.hasOwnProperty("iconSize") && child.text ? child.text : harnessRoot.glyph(child);
            if (found)
                return found;
        }
        return "";
    }
    function actionRows(item, section, out) {
        for (const child of item.children ?? []) {
            if (child.hasOwnProperty("startsGroup") && child.modelData.section === section)
                out.push(Object.assign({ name: child.modelData.name, glyph: harnessRoot.glyph(child) }, harnessRoot.shown(child, { sources: [], symbol: false })));
            harnessRoot.actionRows(child, section, out);
        }
        return out;
    }
    // The apps the search shows as cells, by name: what each draws
    function appCells(item, out) {
        for (const child of item.children ?? []) {
            if (child.hasOwnProperty("entry") && !child.hasOwnProperty("iconType") && child.visible) // A row has both
                out[child.entry.name] = Object.assign({ glyph: harnessRoot.glyph(child) }, harnessRoot.shown(child, { sources: [], symbol: false }));
            harnessRoot.appCells(child, out);
        }
        return out;
    }

    Timer {
        interval: 1500
        running: true
        onTriggered: {
            LauncherSearch.query = "Zzstandin";
            searched.start();
        }
    }
    Timer {
        id: searched
        interval: 800
        onTriggered: {
            console.log("TEST actions: " + JSON.stringify(harnessRoot.actionRows(searchWidget, "Zzstandin Viewer", [])));
            const icons = {};
            for (const name of ["found", "unknown", "none", "imageFound", "imageUnknown"]) {
                const icon = harnessRoot.find(name);
                icons[name] = harnessRoot.shown(icon, { sources: [], symbol: false });
            }
            console.log("TEST notifications: " + JSON.stringify(icons));
            const drawn = {};
            for (const name of ["drawn", "lacked", "gone", "unnamed", "noPicture", "untyped", "cutShort"]) {
                const icon = harnessRoot.find(name);
                drawn[name] = Object.assign({ glyph: harnessRoot.glyph(icon) }, harnessRoot.shown(icon, { sources: [], symbol: false }));
            }
            console.log("TEST drawn: " + JSON.stringify(drawn));
            console.log("TEST fallbacks: " + JSON.stringify({ placeholder: placeholderIcon.source.toString(), found: foundIcon.source.toString(),
                ownFolder: ownFolder.source.toString(), ownFolderGone: ownFolderGone.source.toString(),
                pathApp: AppSearch.guessIcon("PATH_APP") }));
            LauncherSearch.query = "Zzworst";
            worst.start();
        }
    }
    Timer {
        id: worst
        interval: 800
        onTriggered: {
            const cells = harnessRoot.appCells(searchWidget, {});
            console.log("TEST cells: " + JSON.stringify(cells));
            // The first app's shortcuts are the rows under it
            const rows = [];
            for (const name in cells)
                harnessRoot.actionRows(searchWidget, name, rows);
            console.log("TEST worstActions: " + JSON.stringify(rows));
            console.log("TEST load ok: true");
            Qt.quit();
        }
    }
    function find(name, item) {
        for (const child of (item ?? searchWidget.parent).children ?? []) {
            if (child.objectName === name)
                return child;
            const found = harnessRoot.find(name, child);
            if (found)
                return found;
        }
        return null;
    }
}
'''.replace('PATH_APP', PATH_APP)


def icons(shown):
    """The icon names it draws"""
    return [source.removeprefix('image://icon/').split('?')[0] for source in shown['sources']]


class MissingIconTest(ShellHarnessTest):
    SHELL = HARNESS

    def run_once(self):
        services = self.config / 'services'
        for name in ('ShellPicker.qml', 'LauncherSearch.qml', 'AppSearch.qml'):
            (services / name).write_text((SOURCE / 'services' / name).read_text())
        for name, stub in SERVICE_STUBS.items():
            (services / name).write_text(stub)
        share = self.home / '.local/share'
        (share / 'applications').mkdir(parents=True)
        self.icon_file = str(self.config / 'stand-in-icon.svg')
        Path(self.icon_file).write_text(ICON)
        (share / 'applications/zzstandin-viewer.desktop').write_text(DESKTOP_ENTRY.replace('ICON_FILE', self.icon_file))
        for name, icon in WORST.items():
            (share / f'applications/{name.lower().replace(" ", "-")}.desktop').write_text(WORST_ENTRY.format(name=name, icon=icon))
        not_a_picture = self.config / 'not-a-picture.png'
        not_a_picture.write_text('no image\n')
        cut_short = self.config / 'cut-short.png'  # A PNG's signature and the start of its header
        cut_short.write_bytes(b'\x89PNG\r\n\x1a\n\x00\x00\x00\rIHDR\x00\x00\x00\x10\x00\x00\x00\x10\x08\x06\x00\x00\x00')
        (share / f'applications/{PATH_APP}.desktop').write_text(
            f'[Desktop Entry]\nType=Application\nName=Zzstandin Path App\nExec=true\nIcon={self.icon_file}\n')
        self.config.joinpath('stand-in-image.svg').write_text(ICON)
        self.config.joinpath('org.stand.In.tray.svg').write_text(ICON)
        (self.config / 'shell.qml').write_text(HARNESS.replace('CONFIG_DIR', str(self.config)).replace('IMAGE', str(self.config / 'stand-in-image.svg'))
                                              .replace('ICON_FILE', self.icon_file).replace('NOT_A_PICTURE', str(not_a_picture)).replace('CUT_SHORT', str(cut_short)))
        values = self.run_harness()
        self.actions = json.loads(values['actions'])
        self.notifications = json.loads(values['notifications'])
        self.fallbacks = json.loads(values['fallbacks'])
        self.drawn = json.loads(values['drawn'])
        self.cells = json.loads(values['cells'])
        self.worst_actions = json.loads(values['worstActions'])

    def test_an_action_without_an_icon_shows_its_apps(self):
        self.assertEqual([row['name'] for row in self.actions], ['New Window'], self.actions)
        self.assertEqual(icons(self.actions[0]), [self.icon_file], self.actions)

    def test_a_notification_icon_it_finds_shows(self):
        self.assertEqual(icons(self.notifications['found']), [self.icon_file], self.notifications)
        self.assertFalse(self.notifications['found']['symbol'], self.notifications)

    def test_a_notification_icon_it_cant_find_shows_the_symbol_as_none_does(self):
        self.assertEqual(self.notifications['unknown'], {'sources': [], 'symbol': True}, self.notifications)
        self.assertEqual(self.notifications['none'], {'sources': [], 'symbol': True}, self.notifications)

    def test_on_an_image_the_badge_shows_only_an_icon_it_finds(self):
        self.assertEqual(icons(self.notifications['imageFound']), [self.icon_file], self.notifications)
        self.assertEqual(icons(self.notifications['imageUnknown']), [], self.notifications)

    def test_an_icon_that_would_draw_the_placeholder_shows_its_fallback(self):
        self.assertEqual(icons({'sources': [self.fallbacks['placeholder']]}), [self.icon_file], self.fallbacks)

    def test_an_icon_from_its_apps_own_folder_shows_unless_it_is_gone(self):
        self.assertRegex(self.fallbacks['ownFolder'], r'^image://icon//.*/org\.stand\.In\.tray$')
        self.assertEqual(icons({'sources': [self.fallbacks['ownFolderGone']]}), [self.icon_file], self.fallbacks)

    def test_an_icon_that_draws_shows_itself(self):
        self.assertEqual(icons({'sources': [self.fallbacks['found']]}), [self.icon_file], self.fallbacks)

    def test_an_icon_given_as_a_file_path_is_that_file(self):
        self.assertEqual(self.fallbacks['pathApp'], self.icon_file, self.fallbacks)

    def test_an_app_whose_icon_cant_be_found_shows_the_app_symbol_in_its_cell(self):
        self.assertEqual(self.cells, {name: {'glyph': 'apps', 'sources': [], 'symbol': True} for name in WORST}, self.cells)

    def test_its_shortcut_shows_the_app_symbol_on_its_row(self):
        self.assertEqual([(row['name'], row['glyph'], row['sources']) for row in self.worst_actions], [('Again', 'apps', [])],
                         self.worst_actions)

    def test_an_icon_that_draws_shows_no_symbol(self):
        self.assertEqual((icons(self.drawn['drawn']), self.drawn['drawn']['glyph']), ([self.icon_file], ''), self.drawn)

    def test_an_icon_with_nothing_to_draw_shows_the_symbol_it_was_given(self):
        shown = {name: (self.drawn[name]['glyph'], self.drawn[name]['sources']) for name in ('lacked', 'gone', 'unnamed', 'noPicture')}
        self.assertEqual(shown, {'lacked': ('computer', []), 'gone': ('apps', []), 'unnamed': ('dashboard', []),
                                 'noPicture': ('apps', [])}, self.drawn)

    def test_a_file_whose_type_has_no_icon_shows_the_file_symbol(self):
        self.assertEqual((self.drawn['untyped']['glyph'], self.drawn['untyped']['sources']), ('draft', []), self.drawn)

    def test_a_picture_that_wont_load_shows_the_picture_symbol(self):
        self.assertEqual((self.drawn['cutShort']['glyph'], self.drawn['cutShort']['sources']), ('image', []), self.drawn)


if __name__ == '__main__':
    unittest.main()
