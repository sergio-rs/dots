#!/usr/bin/env python3
"""The icon a volume mixer entry and a tray item show, in isolated, offscreen Quickshell: its app's, found from what it
says of itself, and a symbol where there is none, never a placeholder or an empty box.

The streams are shaped as PipeWire gives them (a browser's has no icon name and an application name that is no entry's
id; a packaged binary is named unlike its entry's command; a sandboxed Electron app's names its engine), each with a stand-in desktop
entry in the shell's own HOME. The tray items are real ones (tests/fake_tray.py) on a session bus of the test's own:
one with no icon at all, one whose icon name no theme has, one with only a picture of its own, one whose icon is a
theme's symbolic one, and a menu whose entries have a known icon, an unknown one, a picture of their own and none.

The expected icons are the entries' own Icon= lines.
Run with: python3 tests/run.py mixer_tray_icons
"""
import json
import os
import shutil
import subprocess
import sys
import time
import unittest
from pathlib import Path
from unittest import mock

from bar_fakes import private_bus
from shell_harness import ShellHarnessTest

ICON = '<svg xmlns="http://www.w3.org/2000/svg" width="16" height="16"><rect width="16" height="16"/></svg>\n'
NO_THEME_HAS = 'zz-no-theme-has-this'

# The entry file's name and its lines; its icon is a file named for the key
APPS = {
    'browser': ('zzbrowse.desktop', 'Name=Zzbrowse Browser\nExec=/opt/zzbrowse-bin/zzbrowse-bin %u\n'),
    'vault': ('org.zzvault.Zzvault.desktop', 'Name=Zzvault\nExec=zzvault %F\n'),
    'player': ('zzplayer.desktop', 'Name=Zz Player\nExec=zzplayer-launcher %U\n'),
    'chat': ('org.zzchat.Chat.desktop', 'Name=Zz Chat\nExec=electron /usr/lib/zzchat/app.asar\n'),
    'editor': ('com.example.ZzEditor.desktop', 'Name=Zz Editor\nExec=env GDK_BACKEND=wayland /usr/bin/zzeditor --new %F\n'),
}

# What the harness reads of an item: the icons it draws and the symbols that show on it
READ = '''
    // The colours laid over an item's icon, each as "#rrggbb", or "#aarrggbb" when it lets the icon's own through
    function tints(item, out) {
        for (const child of item.children ?? []) {
            if (child.visible && child.hasOwnProperty("cached") && child.hasOwnProperty("color"))
                out.push(String(child.color));
            harnessRoot.tints(child, out);
        }
        return out;
    }
    function shown(item, out) {
        for (const child of item.children ?? []) {
            const source = String(child.source ?? "").split("?")[0];
            if (source.includes("://") && !out.sources.includes(source)) // IconImage's Image has its source too
                out.sources.push(source);
            if (child.hasOwnProperty("iconSize") && child.text && child.opacity > 0 && child.visible)
                out.symbols.push(child.text);
            harnessRoot.shown(child, out);
        }
        return out;
    }
    function walk(item, test) {
        if (test(item))
            return item;
        for (const child of item.children ?? []) {
            const found = harnessRoot.walk(child, test);
            if (found)
                return found;
        }
        return null;
    }
'''

MIXER = '''//@ pragma UseQApplication
//@ pragma Env QT_QUICK_CONTROLS_STYLE=Basic
import qs
import qs.services
import qs.modules.common
import qs.modules.ii.sidebarRight.volumeMixer
import QtQuick
import Quickshell

ShellRoot {
    id: harnessRoot
    readonly property var streams: STREAMS
''' + READ + '''
    component Stream: QtObject {
        property var properties
        property bool isSink: properties["media.class"] !== "Stream/Input/Audio"
        property string name: properties["node.name"] ?? ""
        property string description: ""
        property QtObject audio: QtObject {
            property bool muted: false
            property real volume: 0.5
        }
    }
    FloatingWindow {
        implicitWidth: 500
        implicitHeight: 1200
        Column {
            id: column
            width: 400
            Repeater {
                id: entries
                model: Object.keys(harnessRoot.streams)
                delegate: Item {
                    id: row
                    required property string modelData
                    readonly property Stream stream: Stream { properties: harnessRoot.streams[row.modelData] }
                    readonly property alias entry: mixerEntry
                    width: column.width
                    height: mixerEntry.implicitHeight
                    VolumeMixerEntry {
                        id: mixerEntry
                        anchors.fill: parent
                        node: row.stream
                    }
                }
            }
        }
    }
    function read() {
        const shown = {};
        for (let at = 0; at < entries.count; at++) {
            const row = entries.itemAt(at);
            shown[row.modelData] = Object.assign(harnessRoot.shown(row.entry, { sources: [], symbols: [] }),
                { muted: row.stream.audio.muted, volume: row.stream.audio.volume });
        }
        return JSON.stringify(shown);
    }
    property int tick: 0
    StepTimer {
        interval: 100
        running: Config.ready
        onFired: {
            harnessRoot.tick += 1;
            // The entries are read a moment after the shell starts
            if (harnessRoot.tick < 80 && (DesktopEntries.applications.values.length === 0 || harnessRoot.tick < 15))
                return;
            running = false;
            console.log("TEST playing: " + harnessRoot.read());
            for (let at = 0; at < entries.count; at++) {
                const entry = entries.itemAt(at).entry;
                harnessRoot.walk(entry, item => item.hasOwnProperty("tip") && item.hasOwnProperty("variant")).clicked();
                const slider = harnessRoot.walk(entry, item => item.hasOwnProperty("configuration"));
                slider.value = 0.25;
                slider.moved();
            }
            muted.start();
        }
    }
    Timer {
        id: muted
        interval: 600 // Past the fade between an icon and the mute symbol
        onTriggered: {
            console.log("TEST muted: " + harnessRoot.read());
            console.log("TEST load ok: true");
            Qt.quit();
        }
    }
}
'''

TRAY = '''//@ pragma UseQApplication
//@ pragma Env QT_QUICK_CONTROLS_STYLE=Basic
import qs
import qs.services
import qs.modules.common
import qs.modules.common.widgets
import qs.modules.ii.bar
import QtQuick
import Quickshell
import Quickshell.Services.SystemTray

ShellRoot {
    id: harnessRoot
''' + READ + '''
    FloatingWindow {
        id: window
        implicitWidth: 500
        implicitHeight: 400
        Row {
            Repeater {
                id: items
                model: SystemTray.items
                delegate: SysTrayItem {
                    required property SystemTrayItem modelData
                    item: modelData
                }
            }
        }
        // An icon whose fallback is known late, as an app's is when its item is up before the desktop entries are
        // read: one with no icon of its own, one that would draw the placeholder
        FallbackIconImage { id: lateNone; y: 100; preferred: ""; fallback: harnessRoot.late }
        FallbackIconImage { id: latePlaceholder; y: 150; preferred: Quickshell.iconPath("NO_THEME_HAS"); fallback: harnessRoot.late }
        Loader {
            id: menu
            readonly property var owner: SystemTray.items.values.find(item => item.hasMenu) ?? null
            active: owner !== null
            sourceComponent: SysTrayMenu {
                trayItemMenuHandle: menu.owner.menu
                trayItemId: menu.owner.id
                anchor.window: window
                Component.onCompleted: open() // Shown: an entry's icon is checked as it is drawn
            }
        }
    }
    function entries(item, out) {
        for (const child of item.children ?? []) {
            if (child.hasOwnProperty("opensSubmenu") && child.label)
                out[child.label] = harnessRoot.shown(child, { sources: [], symbols: [] }).sources;
            harnessRoot.entries(child, out);
        }
        return out;
    }
    function allTints() {
        const tints = {};
        for (let at = 0; at < items.count; at++)
            tints[items.itemAt(at).item.id] = harnessRoot.tints(items.itemAt(at), []);
        return JSON.stringify(tints);
    }
    property string late: ""
    property int tick: 0
    property int settled: 0
    StepTimer {
        interval: 100
        running: Config.ready
        onFired: {
            harnessRoot.tick += 1;
            // The items register once the shell's tray is up, and the entries are read a moment after it starts; then
            // each icon is checked for the placeholder, and the menu asked for its entries
            if (SystemTray.items.values.length >= ITEMS && DesktopEntries.applications.values.length > 0)
                harnessRoot.settled += 1;
            if (harnessRoot.settled === 10) // Both icons have been checked by now
                harnessRoot.late = Quickshell.iconPath("LATE");
            if (harnessRoot.settled < 25 && harnessRoot.tick < 200)
                return;
            running = false;
            const shown = {};
            for (let at = 0; at < items.count; at++) {
                const item = items.itemAt(at);
                shown[item.item.id] = Object.assign(harnessRoot.shown(item, { sources: [], symbols: [] }),
                    { tooltip: TrayService.getTooltipForItem(item.item) });
            }
            console.log("TEST items: " + JSON.stringify(shown));
            console.log("TEST menu: " + JSON.stringify(menu.item ? harnessRoot.entries(menu.item.contentItem, {}) : null));
            console.log("TEST late: " + JSON.stringify([String(lateNone.source), String(latePlaceholder.source)]));
            console.log("TEST text: " + String(Tokens.color.onSurfaceVariant));
            console.log("TEST monochrome: " + harnessRoot.allTints());
            Config.options.tray.monochromeIcons = false;
            harnessRoot.walk(menu.item.contentItem, item => item.hasOwnProperty("opensSubmenu") && item.label === "Plain").clicked();
            asked.start();
        }
    }
    Timer {
        id: asked
        interval: 500 // The click has reached the app
        onTriggered: {
            console.log("TEST colours: " + harnessRoot.allTints());
            console.log("TEST load ok: true");
            Qt.quit();
        }
    }
}
'''


def stand_in_apps(test):
    """The stand-in entries in the shell's HOME, each with an icon file of its own (CI's Qt has no icon theme):
    {key: its icon as the shell draws it}"""
    applications = test.home / '.local/share/applications'
    applications.mkdir(parents=True)
    icons = {}
    for name, (file, lines) in APPS.items():
        icon = test.config / f'{name}.svg'
        icon.write_text(ICON)
        (applications / file).write_text(f'[Desktop Entry]\nType=Application\n{lines}Icon={icon}\n')
        icons[name] = f'image://icon/{icon}'
    return icons


class MixerEntryIconTest(ShellHarnessTest):
    KEPT_SERVICES = ShellHarnessTest.KEPT_SERVICES + ('Audio.qml',)

    def run_once(self):
        self.icons = stand_in_apps(self)
        own = self.config / 'own.svg'
        own.write_text(ICON)
        self.own = f'image://icon/{own}'
        streams = {
            # A browser's, as PipeWire lists it: no icon name, and a name that is no entry's id
            'browser': {'application.name': 'Zzbrowse', 'application.process.binary': 'zzbrowse-bin', 'node.name': 'Zzbrowse',
                        'media.name': 'A video - Zzbrowse'},
            # A packaged binary, named for none of its entry's id, class or command
            'packaged': {'application.name': 'zzedit', 'application.process.binary': 'zzeditor-bin', 'node.name': 'zzedit'},
            'named': {'application.name': 'Zz Player', 'node.name': 'zz-out'},
            'unknownIconName': {'application.icon-name': NO_THEME_HAS, 'application.name': 'Vault',
                                'application.process.binary': 'zzvault', 'node.name': 'Vault'},
            'ownIcon': {'application.icon-name': str(own), 'application.name': 'Vault', 'application.process.binary': 'zzvault'},
            # An Electron app in a sandbox: its engine's names, and the app the portal vouches for
            'portal': {'pipewire.access.portal.app_id': 'org.zzchat.Chat', 'application.name': 'zzengine',
                       'application.process.binary': 'electron', 'node.name': 'zzengine'},
            'recording': {'application.name': 'zzdaemon', 'node.name': 'zzdaemon', 'media.class': 'Stream/Input/Audio'},
            'music': {'application.name': 'zzdaemon', 'node.name': 'zzdaemon', 'media.role': 'Music'},
            'nothing': {'application.name': 'zzdaemon', 'node.name': 'zzdaemon'},
        }
        path = self.config / 'modules/ii/sidebarRight/volumeMixer/VolumeMixerEntry.qml'
        text = path.read_text().replace('required property PwNode node', 'required property var node')
        head, _, tail = text.partition('    PwObjectTracker {')  # A stand-in stream is no PipeWire object to track
        path.write_text(head + tail.partition('}\n')[2])
        (self.config / 'shell.qml').write_text(MIXER.replace('STREAMS', json.dumps(streams)))
        values = self.run_harness()
        self.playing, self.muted = json.loads(values['playing']), json.loads(values['muted'])

    def assert_app(self, stream, app):
        self.assertEqual([self.playing[stream]['sources'], self.playing[stream]['symbols']], [[self.icons[app]], []], self.playing)

    def test_a_stream_with_no_icon_name_shows_the_app_its_binary_belongs_to(self):
        self.assert_app('browser', 'browser')

    def test_a_packaged_binary_is_the_app_it_is_packaged_from(self):
        self.assert_app('packaged', 'editor')

    def test_a_stream_that_only_names_its_app_shows_the_app_so_named(self):
        self.assert_app('named', 'player')

    def test_an_icon_name_no_theme_has_gives_way_to_the_streams_app(self):
        self.assert_app('unknownIconName', 'vault')

    def test_a_stream_keeps_the_icon_it_names_when_it_draws(self):
        self.assertEqual(self.playing['ownIcon']['sources'], [self.own], self.playing)

    def test_a_sandboxed_app_is_the_one_its_portal_names_not_its_engine(self):
        self.assert_app('portal', 'chat')

    def test_a_stream_with_no_app_shows_a_symbol_and_no_image(self):
        for stream in ('nothing', 'music', 'recording'):
            self.assertEqual(self.playing[stream]['sources'], [], self.playing)
            self.assertEqual(len(self.playing[stream]['symbols']), 1, self.playing)
        symbols = {self.playing[stream]['symbols'][0] for stream in ('nothing', 'music', 'recording')}
        self.assertEqual(len(symbols), 3, "music and a recording have symbols of their own")

    def test_a_click_mutes_and_the_slider_sets_the_volume(self):
        for stream, shown in self.muted.items():
            self.assertEqual([shown['muted'], shown['volume']], [True, 0.25], self.muted)
            # In a symbol's place too, not over it
            self.assertEqual(shown['symbols'], ['mic_off' if stream == 'recording' else 'volume_off'], self.muted)
        self.assertEqual(self.muted['browser']['sources'], [self.icons['browser']], self.muted)


TRAY_ITEMS = [
    # No icon at all, and an id that names no app (an Electron app's): its title does
    {'id': 'chrome_status_icon_1', 'title': 'Zz Chat', 'tooltip': 'Zz Chat is running', 'menu': 'MENU'},
    {'id': 'zzvault', 'title': '', 'icon': NO_THEME_HAS},
    {'id': 'zzdaemon', 'title': ''},
    {'id': 'zzpicture', 'title': 'Picture', 'pixmap': True},
    {'id': 'zzplayer', 'title': 'Zz Player', 'icon': 'OWN'},
    {'id': 'zzlock', 'title': 'Zz Lock', 'icon': 'zzlock-symbolic'},  # A theme's, by name
]


@unittest.skipUnless(shutil.which('dbus-daemon'), 'dbus-daemon is required')
class TrayItemIconTest(ShellHarnessTest):
    KEPT_SERVICES = ShellHarnessTest.KEPT_SERVICES + ('TrayService.qml',)

    def run_once(self):
        try:
            import dbus  # noqa: F401
            import gi  # noqa: F401
        except ImportError:
            self.skipTest('python-dbus and PyGObject are required for the fake tray items')
        self.icons = stand_in_apps(self)
        own = self.config / 'own.svg'
        own.write_text(ICON)
        self.own = f'image://icon/{own}'
        # A symbolic icon is drawn in one dark colour, for whoever shows it to colour as its own text
        symbolic = self.home / '.local/share/icons/hicolor/symbolic/apps/zzlock-symbolic.svg'
        symbolic.parent.mkdir(parents=True)
        symbolic.write_text(ICON)
        menu = [{'label': 'Open', 'icon': str(own)}, {'label': 'Unknown', 'icon': NO_THEME_HAS}, {'separator': True},
                {'label': 'Own picture', 'data': True}, {'label': 'Plain'}]
        items = json.loads(json.dumps(TRAY_ITEMS).replace('"MENU"', json.dumps(menu)).replace('OWN', str(own)))
        (self.scratch / 'items.json').write_text(json.dumps(items))
        bus, address = private_bus(self.scratch)
        self.addCleanup(bus.kill)
        self.enterContext(mock.patch.dict(os.environ, {'DBUS_SESSION_BUS_ADDRESS': address}))
        time.sleep(0.5)
        tray = subprocess.Popen([sys.executable, str(Path(__file__).parent / 'fake_tray.py'), str(self.scratch / 'items.json'),
                                 str(self.scratch / 'tray.log')])
        self.addCleanup(tray.kill)
        (self.config / 'shell.qml').write_text(TRAY.replace('ITEMS', str(len(items))).replace('NO_THEME_HAS', NO_THEME_HAS)
                                              .replace('LATE', str(own)))
        values = self.run_harness()
        self.items, self.menu, self.late, self.monochrome, self.colours = (
            json.loads(values[name]) for name in ('items', 'menu', 'late', 'monochrome', 'colours'))
        self.text = values['text']
        self.asked = (self.scratch / 'tray.log').read_text().splitlines()

    def test_an_item_with_no_icon_shows_the_app_its_title_names(self):
        self.assertEqual(self.items['chrome_status_icon_1']['sources'], [self.icons['chat']], self.items)

    def test_an_icon_name_no_theme_has_gives_way_to_the_items_app(self):
        self.assertEqual(self.items['zzvault']['sources'], [self.icons['vault']], self.items)

    def test_an_item_with_no_icon_and_no_app_shows_a_symbol(self):
        shown = self.items['zzdaemon']
        self.assertEqual([shown['sources'], len(shown['symbols'])], [[], 1], self.items)

    def test_an_item_with_an_icon_shows_no_symbol(self):
        for item in ('chrome_status_icon_1', 'zzvault', 'zzpicture', 'zzplayer'):
            self.assertEqual(self.items[item]['symbols'], [], self.items)

    def test_an_items_own_picture_and_own_icon_stay(self):
        self.assertEqual(len(self.items['zzpicture']['sources']), 1, self.items)
        self.assertNotIn('image://icon/', self.items['zzpicture']['sources'][0], self.items)
        self.assertEqual(self.items['zzplayer']['sources'], [self.own], self.items)

    def test_a_symbolic_icon_is_drawn_in_the_bars_text_colour(self):
        self.assertIn('zzlock-symbolic', self.items['zzlock']['sources'][0], self.items)  # Found, so no fallback
        self.assertEqual([self.colours['zzlock'], self.monochrome['zzlock']], [[self.text], [self.text]])

    def test_a_full_colour_icon_keeps_its_colours(self):
        self.assertEqual([self.colours['zzplayer'], self.colours['zzpicture']], [[], []], self.colours)

    def test_monochrome_icons_still_grey_a_full_colour_icon(self):
        for item in ('zzplayer', 'zzpicture'):
            (tint,) = self.monochrome[item]
            self.assertEqual(len(tint), len('#aarrggbb'), self.monochrome)  # Over the greyed icon, not in its place

    def test_the_tooltip_is_the_items_own(self):
        self.assertEqual(self.items['chrome_status_icon_1']['tooltip'], 'Zz Chat is running', self.items)

    def test_a_menu_entry_shows_its_icon_or_its_own_picture(self):
        self.assertEqual(self.menu['Open'], [self.own], self.menu)
        self.assertEqual(len(self.menu['Own picture']), 1, self.menu)
        self.assertNotIn('image://icon/', self.menu['Own picture'][0], self.menu)

    def test_an_icon_takes_a_fallback_that_is_known_late(self):
        self.assertEqual(self.late, [self.own, self.own])

    def test_a_click_on_a_menu_entry_reaches_the_app(self):
        self.assertIn('clicked chrome_status_icon_1 Plain', self.asked)

    def test_a_menu_entry_whose_icon_no_theme_has_shows_none(self):
        self.assertEqual([self.menu['Unknown'], self.menu['Plain']], [[], []], self.menu)


if __name__ == '__main__':
    unittest.main()
