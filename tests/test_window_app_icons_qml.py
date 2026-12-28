#!/usr/bin/env python3
"""Which app a window is (AppSearch.forWindow), as the dock, the workspaces, the overview and the region selector show
it, in isolated, offscreen Quickshell: its name and icon are one desktop entry's, and a window with no app shows a
symbol, never the theme's missing-image glyph. The windows are classed as real ones are, each with a stand-in desktop
entry shaped as its real one, in the shell's own HOME: a class its entry names in StartupWMClass, a class that is the
binary an entry starts, a packaged binary's class (zen-bin for zen.desktop), an app whose icon no theme has, a class
no entry knows, and a window with no class at all (an XWayland window with only a title).

The expected names and icons are the entries' own Name= and Icon= lines.
Run with: python3 tests/run.py window_app_icons
"""
import json
import unittest

from shell_harness import ShellHarnessTest

HARNESS = '''//@ pragma UseQApplication
//@ pragma Env QT_QUICK_CONTROLS_STYLE=Basic
import qs
import qs.services
import qs.modules.common
import qs.modules.ii.dock
import qs.modules.ii.regionSelector
import QtQuick
import Quickshell

ShellRoot {
    id: harnessRoot
    readonly property var classes: CLASSES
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
    // What a place draws: its icon's source, or its symbol
    function shown(place) {
        const icon = harnessRoot.find(place, "appIcon");
        const symbol = harnessRoot.find(place, "appSymbol");
        return { icon: icon.visible ? String(icon.source) : "", symbol: symbol.visible ? symbol.text : "" };
    }
    QtObject { id: dockList; property Item lastHoveredButton: null; property bool buttonHovered: false }
    FloatingWindow {
        implicitWidth: 900
        implicitHeight: 600
        Row {
            id: dock
            Repeater {
                model: harnessRoot.classes
                DockAppButton {
                    required property string modelData
                    appToplevel: ({ appId: modelData, toplevels: [{ activated: false }] })
                    appListRoot: dockList
                    altAction: null
                }
            }
        }
        Repeater {
            id: regions
            model: harnessRoot.classes
            TargetRegion {
                required property string modelData
                clientDimensions: ({ at: [0, 100], size: [300, 200] })
                showLabel: true
                showIcon: true
                windowClass: modelData
            }
        }
    }
    property int tick: 0
    StepTimer {
        interval: 100
        running: Config.ready
        onFired: {
            harnessRoot.tick += 1;
            // The entries are read a moment after the shell starts
            if (harnessRoot.tick < 80 && (DesktopEntries.applications.values.length < ENTRIES || harnessRoot.tick < 15))
                return;
            const windows = {};
            harnessRoot.classes.concat([undefined]).forEach((windowClass, at) => {
                const app = AppSearch.forWindow(windowClass);
                windows[String(windowClass)] = { name: app.name, icon: app.icon, symbol: app.symbol, starts: app.entry?.name ?? "" };
                if (windowClass === undefined)
                    return;
                windows[windowClass].dock = harnessRoot.shown(dock.children[at]);
                windows[windowClass].dockStarts = dock.children[at].app.entry?.name ?? "";
                windows[windowClass].region = harnessRoot.shown(regions.itemAt(at));
            });
            console.log("TEST windows: " + JSON.stringify(windows));
            console.log("TEST load ok: true");
            Qt.quit();
        }
    }
}
'''

ICON = '<svg xmlns="http://www.w3.org/2000/svg" width="16" height="16"><rect width="16" height="16"/></svg>\n'

# The window's class, its entry file's name and that entry's lines
APPS = {
    'vault': ('org.zzvault.launcher.Zzvault$MainApp', 'org.zzvault.Zzvault.desktop',
              'Name=Zzvault\nExec=zzvault %F\nStartupWMClass=org.zzvault.launcher.Zzvault$MainApp\n'),
    'editor': ('zzeditor', 'com.example.ZzEditor.desktop', 'Name=Zz Editor\nExec=env GDK_BACKEND=wayland /usr/bin/zzeditor --new %F\n'),
    'browser': ('zzbrowse-bin', 'zzbrowse.desktop', 'Name=Zzbrowse Browser\nExec=/opt/zzbrowse/launch %u\n'),
}
NO_ICON = ('zzplain', 'zzplain.desktop', '[Desktop Entry]\nType=Application\nName=Zz Plain\nExec=zzplain\nIcon=zz-no-theme-has-this\n')
NO_APP = ['zzunknown', '', 'undefined']  # No entry's class, no class, and no window data at all


class WindowAppIconsTest(ShellHarnessTest):
    def run_once(self):
        applications = self.home / '.local/share/applications'
        applications.mkdir(parents=True)
        self.icons = {}
        for name, (_, file, lines) in APPS.items():
            self.icons[name] = str(self.config / f'{name}.svg')  # A file: CI's Qt has no icon theme
            (self.config / f'{name}.svg').write_text(ICON)
            (applications / file).write_text(f'[Desktop Entry]\nType=Application\n{lines}Icon={self.icons[name]}\n')
        (applications / NO_ICON[1]).write_text(NO_ICON[2])
        classes = [app[0] for app in APPS.values()] + [NO_ICON[0], *NO_APP[:2]]
        (self.config / 'shell.qml').write_text(HARNESS.replace('CLASSES', json.dumps(classes)).replace('ENTRIES', str(len(APPS) + 1)))
        self.windows = json.loads(self.run_harness()['windows'])

    def assert_app(self, name):
        entry = dict(line.split('=', 1) for line in APPS[name][2].splitlines())
        window = self.windows[APPS[name][0]]
        icon = 'image://icon/' + self.icons[name]
        self.assertEqual([window['name'], window['icon']], [entry['Name'], icon], self.windows)
        self.assertEqual([window['starts'], window['dockStarts']], [entry['Name']] * 2, 'a click in the dock starts the app whose icon it shows')
        for place in ('dock', 'region'):
            self.assertEqual(window[place], {'icon': icon, 'symbol': ''}, place)

    def test_a_class_its_entry_names_is_that_entrys(self):
        self.assert_app('vault')

    def test_a_class_that_is_the_binary_an_entry_starts_is_that_entrys(self):
        self.assert_app('editor')

    def test_a_packaged_binarys_class_is_the_app_it_packages(self):
        self.assert_app('browser')

    def test_an_app_whose_icon_no_theme_has_keeps_its_name_and_shows_a_symbol(self):
        window = self.windows[NO_ICON[0]]
        self.assertEqual([window['name'], window['icon'], window['starts']], ['Zz Plain', '', 'Zz Plain'], self.windows)
        self.assert_symbol(window)

    def test_a_window_with_no_app_shows_a_symbol_and_no_image(self):
        for windowClass in NO_APP:
            window = self.windows[windowClass]
            self.assertEqual([window['name'], window['icon'], window['starts']], ['', '', ''], self.windows)
            self.assertTrue(window['symbol'], self.windows)
            if windowClass != 'undefined':
                self.assert_symbol(window)

    def assert_symbol(self, window):
        for place in ('dock', 'region'):
            self.assertEqual(window[place], {'icon': '', 'symbol': window['symbol']}, place)


if __name__ == '__main__':
    unittest.main()
