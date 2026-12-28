#!/usr/bin/env python3
"""The right sidebar's frame, tiles and sliders, in isolated, offscreen Quickshell (tests/shell_harness.py): the panel
loads with end-4's Android tiles and the sliders while Pipewire has no default sink yet, a full row of tiles reaches
the panel's content edge, and a quick setting's page opens in
place of the tiles, its back arrow returns to them, Escape at once, and the sidebar closed on a page keeps it until its
slide has ended, then goes back to the tiles; with the Keep awake module off, its tiles are gone, and
nothing holds the PC awake. A brightness or volume change from its slider leaves the OSD down, where
the same change from a key brings it up. The notifications and the tools are stand-ins (their
own tests load them). How it looks is by eye.
Run with: python3 tests/run.py right_sidebar
"""
import json
import re
import unittest

from shell_harness import SOURCE, ShellHarnessTest

HARNESS = '''//@ pragma UseQApplication
//@ pragma Env QT_QUICK_CONTROLS_STYLE=Basic
import qs
import qs.services
import qs.modules.common
import qs.modules.ii.sidebarRight
import QtQuick
import Quickshell

ShellRoot {
    id: harness
    property var seen: ({})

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
    function all(item, test, out) {
        out = out ?? [];
        for (const child of item.children) {
            if (test(child))
                out.push(child);
            harness.all(child, test, out);
        }
        return out;
    }
    property var pageTile: null
    // A tile's corner and its icon target's, as drawn
    function corners(tile) {
        const icon = harness.find(tile, c => c.radius !== undefined && c.width === Appearance.sizes.quickTileHeight - 2 * Appearance.sizes.quickTileInset);
        return [tile.leftRadius, icon.radius];
    }
    // Which of the sidebar's pages shows, and the setting's page's title
    function pages() {
        const detail = harness.find(content, c => c.objectName === "detail");
        return {
            tiles: harness.find(content, c => c.objectName === "tiles").visible,
            detail: detail.visible,
            title: detail.item?.title ?? ""
        };
    }

    FloatingWindow {
        implicitWidth: 460
        implicitHeight: 1000
        SidebarRightContent {
            id: content
            anchors.fill: parent
        }
    }

    StepTimer {
        property int step: 0
        interval: 600 // Past a page's slide (280 ms) with room on a slow runner
        running: Config.ready && ForkConfig.ready
        onFired: {
            switch (step++) {
            case 0:
                harness.seen.tiles = harness.find(content, c => c.buttonIndex !== undefined && c.visible) !== null;
                GlobalStates.sidebarRightOpen = true;
                content.openDetail("wifi"); // What the Internet tile's long press asks for
                break;
            case 1:
                harness.seen.opened = harness.pages();
                harness.seen.radioOff = Network.calls; // Opened with Wi-Fi off
                Network.wifiEnabled = true; // Then switched on
                harness.seen.switchedOn = Network.calls;
                harness.find(content, c => c.objectName === "back").clicked();
                break;
            case 2:
                harness.seen.back = harness.pages();
                content.openDetail("wifi");
                break;
            case 3:
                content.back(true); // What Escape does
                harness.seen.escaped = harness.pages();
                content.openDetail("wifi");
                break;
            case 4: {
                GlobalStates.sidebarRightOpen = false;
                harness.seen.closing = harness.pages();
                GlobalStates.sidebarRightOpen = true; // Opened again before it's gone
                harness.seen.turnedBack = harness.pages();
                const tile = harness.find(content, c => c.buttonData?.type === "mic");
                harness.pageTile = tile;
                tile.toggled = false;
                break;
            }
            case 5:
                harness.seen.keptOpen = harness.pages();
                GlobalStates.sidebarRightOpen = false;
                harness.seen.pageTileOff = harness.corners(harness.pageTile);
                harness.pageTile.toggled = true;
                break;
            case 6:
                harness.seen.gone = harness.pages();
                harness.seen.pageTileOn = harness.corners(harness.pageTile);
                // Read last, once the tiles have been laid out again and their widths have settled
                harness.seen.rowEnds = harness.all(content, c => c.buttonIndex !== undefined && c.visible)
                    .map(c => { const p = c.mapToItem(content, 0, 0); return [Math.round(p.x), Math.round(p.x + c.width)]; });
                console.log("TEST seen: " + JSON.stringify(harness.seen));
                console.log("TEST load ok: true");
                Qt.quit();
                break;
            }
        }
    }
}
'''

STUBS = {
    # Pipewire names no default sink or source until it is up: the sliders read them then.
    'services/Audio.qml': '''pragma Singleton
import QtQuick
import Quickshell
Singleton {
    property var sink: null
    property var source: null
    property real value: 0
    readonly property real hardMaxValue: 2
}
''',
    'services/Brightness.qml': '''pragma Singleton
import QtQuick
import Quickshell
Singleton {
    function getMonitorForScreen(screen) { return ({ brightness: 0.5, setBrightness: value => {} }); }
}
''',
    'services/Hyprsunset.qml': '''pragma Singleton
import QtQuick
import Quickshell
Singleton {
    property int gamma: 100
    property int gammaLowerLimit: 25
    function setGamma(value) {}
    property bool temperatureActive: false
    function fetchState() {}
}
''',
    'services/SystemInfo.qml': '''pragma Singleton
import QtQuick
import Quickshell
Singleton {
    property string distroIcon: "linux-symbolic"
}
''',
    'services/Network.qml': '''pragma Singleton
import QtQuick
import Quickshell
Singleton {
    property bool wifiScanning: false
    property bool wifiEnabled: false
    property var active: null
    property string networkName: ""
    property string materialSymbol: "wifi_off"
    property string wifiStatus: "disabled"
    property var wifiConnectTarget: null
    property list<var> friendlyWifiNetworks: []
    property var calls: []
    function enableWifi(enabled) { calls = calls.concat(["enable"]); }
    function rescanWifi() { calls = calls.concat(["rescan"]); }
    function connectToWifiNetwork(network) {}
    function openPublicWifiPortal() {}
}
''',
    # Opening the sidebar marks the notifications read
    'services/Notifications.qml': '''pragma Singleton
import QtQuick
import Quickshell
Singleton {
    property var list: []
    function timeoutAll() {}
    function markAllRead() {}
}
''',
    'modules/ii/sidebarRight/notifications/NotificationList.qml': 'import QtQuick\nItem { function leastHeight(waiting) { return 0; } }\n',
    'modules/ii/sidebarRight/BottomWidgetGroup.qml': '''import QtQuick
Item {
    property bool fits
    property real room
    readonly property bool collapsed: false
    readonly property real restHeight: 200
    readonly property real foldedHeight: 200
    readonly property real opened: 1
    implicitHeight: 200
}
''',
}


class RightSidebarTest(ShellHarnessTest):
    SHELL = HARNESS
    # A wide tile and two small ones fill a row of the Pixel's four columns, with all three sliders; a wide tile with a
    # page (the microphone's) on the next row. The style is an older config's, gone since: the tiles show all the same
    CONFIG = {'sidebar': {
        'quickSliders': {'enable': True, 'showBrightness': True, 'showVolume': True, 'showMic': True},
        'quickToggles': {'style': 'classic', 'android': {'columns': 4, 'toggles': [
            {'type': 'darkMode', 'size': 2}, {'type': 'idleInhibitor', 'size': 1}, {'type': 'colorPicker', 'size': 1},
            {'type': 'mic', 'size': 2}]}},
    }}

    def run_once(self):
        (self.config / 'services/network').mkdir()
        (self.config / 'services/network/WifiAccessPoint.qml').write_text((SOURCE / 'services/network/WifiAccessPoint.qml').read_text())
        for path, text in STUBS.items():
            (self.config / path).write_text(text)
        self.seen = json.loads(self.run_harness()['seen'])

    def test_the_panel_loads_its_tiles_and_sliders_before_pipewire_has_a_sink(self):
        self.assertTrue(self.seen['tiles'], self.seen)

    def test_a_full_row_of_tiles_spans_the_panels_content(self):
        # The window is 460 wide and the panel's content 16 in from each side (popupMargin), as on the Pixel's shade
        ends = sorted(self.seen['rowEnds'])
        self.assertEqual((ends[0][0], ends[-1][1]), (16, 444), self.seen)

    def test_a_settings_page_opens_in_place_of_the_tiles(self):
        self.assertEqual(self.seen['opened'], {'tiles': False, 'detail': True, 'title': 'Wi-Fi'}, self.seen)

    # As the Pixel's: the page shows the radio as it is, never turning it on, and scans once it's on
    def test_the_wifi_page_leaves_wifi_off_and_scans_once_it_is_switched_on(self):
        self.assertEqual((self.seen['radioOff'], self.seen['switchedOn']), ([], ['rescan']), self.seen)

    # The Pixel 10a's shade, measured: a tile with a page is a pill with a round icon target off, and on takes every
    # tile's 24 corner with a 16 icon target, the two concentric round the 8 inset
    def test_a_tile_with_a_page_rounds_as_the_pixels_on_and_off(self):
        self.assertEqual((self.seen['pageTileOff'], self.seen['pageTileOn']), ([36, 28], [24, 16]), self.seen)

    def test_its_back_arrow_returns_to_the_tiles(self):
        self.assertEqual(self.seen['back'], {'tiles': True, 'detail': False, 'title': 'Wi-Fi'}, self.seen)

    def test_escape_returns_to_the_tiles_at_once(self):
        self.assertEqual(self.seen['escaped'], {'tiles': True, 'detail': False, 'title': 'Wi-Fi'}, self.seen)

    def test_closed_on_a_page_it_keeps_the_page_until_its_slide_has_ended(self):
        self.assertEqual(self.seen['closing'], {'tiles': False, 'detail': True, 'title': 'Wi-Fi'}, self.seen)
        self.assertEqual(self.seen['gone'], {'tiles': True, 'detail': False, 'title': 'Wi-Fi'}, self.seen)

    def test_opened_again_as_it_slides_away_it_is_still_on_its_page(self):
        page = {'tiles': False, 'detail': True, 'title': 'Wi-Fi'}
        self.assertEqual((self.seen['turnedBack'], self.seen['keptOpen']), (page, page), self.seen)


KEEP_AWAKE_OFF = '''//@ pragma UseQApplication
//@ pragma Env QT_QUICK_CONTROLS_STYLE=Basic
import qs
import qs.services
import qs.modules.common
import qs.modules.ii.sidebarRight
import QtQuick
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
    FloatingWindow {
        implicitWidth: 460
        implicitHeight: 1000
        SidebarRightContent {
            id: content
            anchors.fill: parent
        }
    }
    Timer {
        interval: 800
        running: Config.ready && ForkConfig.ready && Persistent.ready
        onTriggered: {
            const seen = {};
            seen.tiles = harness.all(content, c => c.buttonIndex !== undefined && c.visible).map(c => c.buttonData.type);
            Idle.toggleInhibit(true);
            seen.held = IdleInhibit.enabled;
            Idle.toggleInhibit(false);
            console.log("TEST seen: " + JSON.stringify(seen));
            console.log("TEST load ok: true");
            Qt.quit();
        }
    }
}
'''


class KeepAwakeOffTest(ShellHarnessTest):
    SHELL = KEEP_AWAKE_OFF
    CONFIG = {'modules': {'keepAwake': False}, 'sidebar': {
        'quickToggles': {'android': {'columns': 4, 'toggles': [
            {'type': 'darkMode', 'size': 2}, {'type': 'idleInhibitor', 'size': 1}, {'type': 'agentsAwake', 'size': 1}]}},
    }}

    def run_once(self):
        RightSidebarTest.run_once(self)

    def test_its_tiles_leave_the_grid(self):
        self.assertEqual(self.seen['tiles'], ['darkMode'], self.seen)

    def test_keep_awake_turned_on_holds_nothing(self):
        self.assertFalse(self.seen['held'], self.seen)


EDIT_TILES = '''//@ pragma UseQApplication
//@ pragma Env QT_QUICK_CONTROLS_STYLE=Basic
import qs
import qs.services
import qs.modules.common
import qs.modules.ii.sidebarRight
import QtQuick
import Quickshell

ShellRoot {
    id: harness
    property var seen: ({})
    property var grid: null
    property point pointer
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
    function tiles() {
        return Config.options.sidebar.quickToggles.android.toggles.map(t => t.type + ":" + t.size);
    }
    // A point of a tile, in the grid
    function at(type, x, y) {
        const tile = harness.find(harness.grid, c => c.buttonData?.type === type && !c.catalog);
        return tile.mapToItem(harness.grid, x ?? tile.width / 2, y ?? tile.height / 2);
    }
    function catalogTile(type) {
        return harness.find(content, c => c.buttonData?.type === type && c.catalog);
    }

    FloatingWindow {
        implicitWidth: 460
        implicitHeight: 1000
        SidebarRightContent {
            id: content
            anchors.fill: parent
        }
    }

    StepTimer {
        property int step: 0
        interval: 600
        running: Config.ready && ForkConfig.ready
        onFired: {
            switch (step++) {
            case 0:
                GlobalStates.sidebarRightOpen = true;
                harness.find(content, c => c.objectName === "editTiles").clicked();
                break;
            case 1: {
                harness.grid = harness.find(content, c => c.objectName === "editGrid");
                harness.seen.title = harness.find(content, c => c.objectName === "detail").item?.title ?? "";
                harness.seen.gridShown = harness.grid?.visible ?? false;
                // Keep awake's module is off: the main grid leaves its tile out, Edit tiles' shows it
                harness.seen.editTiles = harness.tiles();
                harness.seen.gridTypes = [];
                for (const type of ["darkMode", "idleInhibitor"])
                    if (harness.grid.findTile(tile => tile.buttonData.type === type))
                        harness.seen.gridTypes.push(type);
                harness.seen.catalogMarks = ["colorPicker", "network"].map(type => harness.catalogTile(type).inGrid);
                // A press on the colour picker selects it, and a drag onto dark mode moves it there
                let p = harness.at("colorPicker");
                harness.grid.press(p.x, p.y, Qt.LeftButton);
                harness.seen.selected = harness.grid.selectedType;
                harness.seen.removeShown = harness.find(content, c => c.objectName === "remove").visible;
                p = harness.at("darkMode");
                harness.grid.drag(p.x, p.y);
                harness.pointer = p;
                break;
            }
            case 2: {
                // Its picture under the pointer, grabbed at its middle, the real one in its new place
                const ghost = harness.find(harness.grid, c => c.objectName === "dragGhost");
                harness.seen.ghost = ghost ? [ghost.visible, Math.round(ghost.x + ghost.width / 2 - harness.pointer.x), Math.round(ghost.y + ghost.height / 2 - harness.pointer.y)] : null;
                harness.grid.release();
                harness.seen.moved = harness.tiles();
                // No tile acts here: the grid's and the catalog's have no right click or long press
                harness.seen.altActions = [harness.find(harness.grid, c => c.buttonData?.type === "mic").altAction, harness.catalogTile("easyEffects").altAction]
                    .map(action => !!action);
                // The pointer reaches the handle of a tile on the grid's right edge (Keep awake's, after the move)
                const area = harness.find(harness.grid, c => c.objectName === "editPointer");
                const right = harness.find(harness.grid, c => c.buttonData?.type === "idleInhibitor" && !c.catalog);
                const tip = right.mapToItem(area, right.width + Appearance.sizes.editHandleTarget / 2 - 1, right.height / 2);
                harness.seen.handleReach = [Math.round(right.mapToItem(harness.grid, right.width, 0).x) === Math.round(harness.grid.width), area.contains(tip)];
                break;
            }
            case 3: {
                // Let go, the picture has eased to the tile's place and gone
                harness.seen.ghostAfter = harness.find(harness.grid, c => c.objectName === "dragGhost")?.visible ?? null;
                // Its handle, on its right edge and reaching past it, makes it wide
                const p = harness.at("colorPicker", harness.find(harness.grid, c => c.buttonData?.type === "colorPicker").width + 4);
                harness.grid.press(p.x, p.y, Qt.LeftButton);
                harness.grid.release();
                harness.seen.resized = harness.tiles();
                break;
            }
            case 4:
                // Remove takes it out, and the catalog's + offers it again
                harness.find(content, c => c.objectName === "remove").clicked();
                harness.seen.removed = harness.tiles();
                harness.seen.selectionAfterRemove = harness.grid.selectedType;
                harness.seen.catalogAfterRemove = harness.catalogTile("colorPicker").inGrid;
                console.log("TEST seen: " + JSON.stringify(harness.seen));
                console.log("TEST load ok: true");
                Qt.quit();
                break;
            }
        }
    }
}
'''


def singleton(body):
    return 'pragma Singleton\nimport QtQuick\nimport Quickshell\nSingleton {\n' + body + '}\n'


# The catalog shows every tile, so it reads every tile's service: these stand in for the ones the harness leaves out
EDIT_STUBS = {
    'services/EasyEffects.qml': singleton('    property bool available: false\n    property bool active: false\n    function fetchActiveState() {}\n'),
    'services/HyprlandAntiFlashbangShader.qml': singleton('    property bool enabled: false\n    property bool weak: false\n'),
    'services/SongRec.qml': singleton('    enum MonitorSource { Monitor, Input }\n    property bool running: false\n    property var monitorSource: 0\n'),
    'services/BluetoothStatus.qml': singleton('    property bool available: false\n    property bool enabled: false\n    property bool connected: false\n'
                                              '    property var firstActiveDevice: null\n    property int activeDeviceCount: 0\n'),
    'services/HyprlandConfig.qml': singleton('    signal reloaded()\n    function setMany(values) {}\n    function resetMany(keys) {}\n'),
    # Game mode's tile reads a Hyprland option through hyprctl, which has no Hyprland here
    'modules/common/models/hyprland/HyprlandConfigOption.qml': '''import QtQuick
import "../"
NestableObject {
    required property string key
    property bool fetching: false
    property bool set: false
    property var value
}
''',
}

class EditTilesTest(ShellHarnessTest):
    SHELL = EDIT_TILES
    CONFIG = {'modules': {'keepAwake': False}, 'sidebar': {
        'quickToggles': {'android': {'columns': 4, 'toggles': [
            {'type': 'darkMode', 'size': 2}, {'type': 'idleInhibitor', 'size': 1}, {'type': 'colorPicker', 'size': 1},
            {'type': 'mic', 'size': 2}]}},
    }}

    def run_once(self):
        for path, text in EDIT_STUBS.items():
            (self.config / path).write_text(text)
        RightSidebarTest.run_once(self)

    def test_the_edit_button_opens_edit_tiles_in_place_of_the_tiles(self):
        self.assertEqual((self.seen['title'], self.seen['gridShown']), ('Edit tiles', True), self.seen)

    # Its moves index the whole list, so a tile whose module is off (Keep awake's) stays in its grid
    def test_its_grid_keeps_a_tile_whose_module_is_off(self):
        self.assertEqual(self.seen['editTiles'], ['darkMode:2', 'idleInhibitor:1', 'colorPicker:1', 'mic:2'], self.seen)
        self.assertIn('idleInhibitor', self.seen['gridTypes'], self.seen)

    def test_its_catalog_marks_the_tiles_already_in_the_grid(self):
        self.assertEqual(self.seen['catalogMarks'], [True, False], self.seen)

    def test_a_press_selects_a_tile_and_offers_remove(self):
        self.assertEqual((self.seen['selected'], self.seen['removeShown']), ('colorPicker', True), self.seen)

    def test_a_drag_moves_the_tile_to_where_it_is_dropped(self):
        self.assertEqual(self.seen['moved'], ['colorPicker:1', 'darkMode:2', 'idleInhibitor:1', 'mic:2'], self.seen)

    def test_a_dragged_tile_follows_the_pointer_until_it_is_let_go(self):
        self.assertEqual((self.seen['ghost'], self.seen['ghostAfter']), ([True, 0, 0], False), self.seen)

    def test_no_tile_on_the_page_has_a_right_click_or_long_press(self):
        self.assertEqual(self.seen['altActions'], [False, False], self.seen)

    def test_the_pointer_reaches_the_handle_of_a_tile_on_the_right_edge(self):
        self.assertEqual(self.seen['handleReach'], [True, True], self.seen)

    def test_the_handle_resizes_the_selected_tile(self):
        self.assertEqual(self.seen['resized'][0], 'colorPicker:2', self.seen)

    def test_remove_takes_the_tile_out_and_the_catalog_offers_it_again(self):
        self.assertEqual(
            (self.seen['removed'], self.seen['selectionAfterRemove'], self.seen['catalogAfterRemove']),
            (['darkMode:2', 'idleInhibitor:1', 'mic:2'], '', False), self.seen)


# The same page from the keys, each press and what it leaves: the tiles, where the focus and its ring are, and what is selected
EDIT_KEYS = EDIT_TILES[:EDIT_TILES.index('    StepTimer {')].replace('import QtQuick\n', 'import qs.modules.common.functions\nimport qs.modules.common.widgets\nimport QtQuick\nimport QtTest\n', 1) + '''
    TestCase { id: keys; when: false }
    PointerWatch { parent: content }
    function here() { return content.Window.activeFocusItem; }
    function say(when) {
        const at = harness.here();
        harness.seen[when] = {
            tiles: harness.tiles(), at: at?.buttonData ? (at.catalog ? "+" : "") + at.buttonData.type : at?.objectName ?? "", ring: !!at?.focusRing?.shown,
            shown: harness.shown(harness.grid), selected: harness.grid.selectedType, marked: harness.marked(content), name: at?.Accessible.name ?? "", chosen: !!at?.Accessible.selected, width: Math.round(at?.width / harness.grid.baseCellWidth),
        };
    }
    // Each tile's type and the name it shows, which are one tile's
    function shown(item) {
        return !item.visible ? [] : item.buttonData ? [item.buttonData.type + ": " + item.name] : [].concat(...[...item.children].map(harness.shown));
    }
    // Every tile that looks picked, by the selection's ring or the keys'
    function marked(item) {
        const own = item.buttonData && item.visible ? [item.selected && "selected", item.focusRing.shown && "keys"].filter(Boolean).map(mark => mark + " " + (item.catalog ? "+" : "") + item.buttonData.type) : [];
        return own.concat(...[...item.children].map(harness.marked));
    }
    // The pointer itself, on the window: pressed on a tile and moved over another, and where it lets go
    function grabTo(type, over) {
        const from = harness.grid.tileOf(type), to = harness.grid.tileOf(over);
        const a = from.mapToItem(content, from.width / 2, from.height / 2), b = to.mapToItem(content, to.width / 2, to.height / 2);
        keys.mousePress(content, a.x, a.y);
        for (let i = 1; i <= 4; i++)
            keys.mouseMove(content, a.x + (b.x - a.x) * i / 4, a.y + (b.y - a.y) * i / 4, -1, Qt.LeftButton);
        harness.pointer = b;
    }
    function letGo() { keys.mouseRelease(content, harness.pointer.x, harness.pointer.y); }
    function hint() { return harness.find(content, c => c.objectName === "detail").item.subtitle; }
    function press(key, modifiers) { return () => { keys.keyClick(key, modifiers ?? Qt.NoModifier); harness.pressed = true; }; }
    property bool pressed: false
    // Tab, until it stops at a tile of the grid (or, for the catalog, of its next category)
    function tabTo(wanted) {
        for (let n = 0; n < 40; n++) {
            keys.keyClick(Qt.Key_Tab);
            if (wanted(harness.here()))
                return;
        }
    }
    readonly property var steps: [
        () => { GlobalStates.sidebarRightOpen = true; harness.find(content, c => c.objectName === "editTiles").clicked(); },
        () => { harness.grid = harness.find(content, c => c.objectName === "editGrid"); harness.seen.hintBefore = harness.hint(); harness.tabTo(at => at?.buttonData); harness.say("tab in"); harness.seen.hint = harness.hint(); },
        harness.press(Qt.Key_Right), () => harness.say("right"),
        harness.press(Qt.Key_End), () => harness.say("end"),
        harness.press(Qt.Key_Home), () => harness.say("home"),
        harness.press(Qt.Key_Down), () => harness.say("down"),
        harness.press(Qt.Key_Up), harness.press(Qt.Key_Right, Qt.ControlModifier), () => harness.say("moved right"),
        harness.press(Qt.Key_Down, Qt.ControlModifier), () => harness.say("moved down"),
        harness.press(Qt.Key_Up, Qt.ControlModifier), () => harness.say("moved up"),
        harness.press(Qt.Key_Left, Qt.ControlModifier), harness.press(Qt.Key_Left, Qt.ControlModifier), () => harness.say("moved past the start"),
        // At once: its width is the new one before the next frame
        () => { harness.press(Qt.Key_Return)(); Qt.callLater(() => harness.say("resized")); },
        harness.press(Qt.Key_Space), () => harness.say("resized back"),
        harness.press(Qt.Key_Delete), () => harness.say("deleted"),
        () => { harness.grid.focused.click(); }, () => harness.say("a screen reader's press"),
        harness.press(Qt.Key_Tab), () => harness.say("tab to the catalog"),
        harness.press(Qt.Key_Right), harness.press(Qt.Key_Right), harness.press(Qt.Key_Return), () => harness.say("added"),
        harness.press(Qt.Key_Return), () => harness.say("added twice"),
        harness.press(Qt.Key_Tab), () => harness.say("the next category"),
        () => harness.tabTo(at => at?.objectName === "remove"),
        () => { harness.say("on Remove"); keys.keyClick(Qt.Key_Return); }, () => harness.say("removed by the button"),
        // The pointer's press leaves no ring, and the keys go on from its tile
        () => { const p = harness.at("mic"); harness.grid.press(p.x, p.y, Qt.LeftButton); harness.grid.release(); },
        harness.press(Qt.Key_Left, Qt.ControlModifier), () => harness.say("moved after a click"),
        ...Array(5).fill(harness.press(Qt.Key_Delete)), () => harness.say("emptied"),
        harness.press(Qt.Key_Return), () => { harness.say("added to none"); harness.seen.tabStops = harness.grid.tabStop; },
        // Dragged with the pointer while the keys are on a tile of the catalog and another of the grid is selected
        () => Config.options.sidebar.quickToggles.android.toggles = [["darkMode", 2], ["idleInhibitor", 1], ["colorPicker", 1], ["mic", 2]].map(([type, size]) => ({type, size})),
        () => harness.tabTo(at => at?.buttonData && !at.catalog), harness.press(Qt.Key_End), harness.press(Qt.Key_Tab), () => harness.say("before the drag"),
        () => harness.grabTo("colorPicker", "darkMode"), () => harness.say("dragging"), harness.letGo, () => harness.say("dragged"),
        // and while they are on one of the grid's that the move makes again, in another row
        harness.press(Qt.Key_End), () => harness.say("before the second drag"),
        () => harness.grabTo("darkMode", "mic"), () => harness.say("dragging over it"), harness.letGo, () => harness.say("dragged over it")
    ]
    StepTimer {
        property int step: 0
        interval: 100
        running: Config.ready && ForkConfig.ready
        onFired: {
            if (step < harness.steps.length) {
                harness.steps[step++]();
                return;
            }
            console.log("TEST seen: " + JSON.stringify(harness.seen));
            console.log("TEST load ok: true");
            Qt.quit();
        }
    }
}
'''


class EditTilesKeysTest(ShellHarnessTest):
    SHELL = EDIT_KEYS
    LANGUAGE = 'en_US'
    CONFIG = EditTilesTest.CONFIG  # Dark mode wide, Keep awake and the colour picker small; under them the microphone, wide
    run_once = EditTilesTest.run_once

    def after(self, when, **expected):
        self.assertEqual({key: self.seen[when][key] for key in expected}, expected, (when, self.seen[when]))

    def test_the_grid_is_a_stop_of_tab_whose_arrows_go_from_tile_to_tile_and_select(self):
        for when, tile in (('tab in', 'darkMode'), ('right', 'idleInhibitor'), ('end', 'mic'), ('home', 'darkMode'), ('down', 'mic')):
            with self.subTest(when=when):
                self.after(when, at=tile, selected=tile, chosen=True, ring=True)

    def test_a_tile_says_its_size_and_its_place(self):
        self.after('tab in', name='Dark Mode, Wide, 1 of 4')
        self.after('moved right', name='Dark Mode, Wide, 2 of 4')

    def test_the_page_says_the_keys_once_they_are_on_a_tile(self):
        self.assertNotIn('Ctrl', self.seen['hintBefore'])
        self.assertIn('Ctrl', self.seen['hint'])

    def test_ctrl_and_an_arrow_move_the_tile_and_the_focus_stays_on_it(self):
        for when, tiles in (('moved right', ['idleInhibitor:1', 'darkMode:2', 'colorPicker:1', 'mic:2']),
                            ('moved down', ['idleInhibitor:1', 'colorPicker:1', 'mic:2', 'darkMode:2']),
                            ('moved past the start', ['darkMode:2', 'idleInhibitor:1', 'colorPicker:1', 'mic:2'])):
            with self.subTest(when=when):
                self.after(when, tiles=tiles, at='darkMode', selected='darkMode', ring=True)
        self.assertLess(self.seen['moved up']['tiles'].index('darkMode:2'), 3)

    def test_a_tile_that_comes_where_another_was_is_itself(self):
        names = {'darkMode': 'Dark Mode', 'idleInhibitor': 'Keep awake', 'colorPicker': 'Color picker', 'mic': 'Audio input',
                 'cloudflareWarp': 'Cloudflare WARP', 'network': 'Internet'}
        for when, seen in self.seen.items():
            if isinstance(seen, dict):
                with self.subTest(when=when):
                    self.assertEqual(seen['shown'], [f"{type}: {names[type]}" for type in (tile.split(':')[0] for tile in seen['tiles'])])

    def test_enter_and_space_resize_it_at_once(self):
        self.after('resized', tiles=['darkMode:1', 'idleInhibitor:1', 'colorPicker:1', 'mic:2'], at='darkMode', width=1, ring=True)
        self.after('resized back', tiles=['darkMode:2', 'idleInhibitor:1', 'colorPicker:1', 'mic:2'], at='darkMode')

    def test_delete_takes_it_out_and_the_tile_in_its_place_has_the_focus(self):
        self.after('deleted', tiles=['idleInhibitor:1', 'colorPicker:1', 'mic:2'], at='idleInhibitor', selected='idleInhibitor', ring=True)

    def test_a_screen_readers_press_resizes_it_once(self):
        self.after("a screen reader's press", tiles=['idleInhibitor:2', 'colorPicker:1', 'mic:2'])

    def test_each_category_is_a_stop_where_enter_adds_a_tile_once(self):
        self.after('tab to the catalog', at='+network', name='Add Internet', ring=True)
        tiles = ['idleInhibitor:2', 'colorPicker:1', 'mic:2', 'cloudflareWarp:1']
        self.after('added', tiles=tiles, at='+cloudflareWarp', name='Cloudflare WARP, In the grid', ring=True)
        self.after('added twice', tiles=tiles)
        self.after('the next category', at='+audio')

    def test_remove_from_the_keys_leaves_the_focus_on_the_next_tile(self):
        self.after('on Remove', at='remove', selected='idleInhibitor')
        self.after('removed by the button', tiles=['colorPicker:1', 'mic:2', 'cloudflareWarp:1'], at='colorPicker', ring=True)

    def test_the_keys_go_on_from_the_tile_the_pointer_pressed(self):
        self.after('moved after a click', tiles=['mic:2', 'colorPicker:1', 'cloudflareWarp:1'], at='mic')

    def test_a_dragged_tile_is_the_only_one_that_looks_picked_wherever_the_keys_were(self):
        self.after('before the drag', marked=['selected mic', 'keys +network'])
        self.after('before the second drag', marked=['selected mic', 'keys mic'])
        for tile, moving, dropped in (('colorPicker', 'dragging', 'dragged'), ('darkMode', 'dragging over it', 'dragged over it')):
            with self.subTest(tile=tile):
                self.after(moving, marked=[f'selected {tile}'])
                self.after(dropped, marked=[f'selected {tile}'], at=tile)
        self.after('dragged', tiles=['colorPicker:1', 'darkMode:2', 'idleInhibitor:1', 'mic:2'])
        self.after('dragged over it', tiles=['colorPicker:1', 'idleInhibitor:1', 'mic:2', 'darkMode:2'])

    def test_with_the_last_one_gone_the_focus_is_in_the_catalog(self):
        self.after('emptied', tiles=[], at='+network')
        self.after('added to none', tiles=['network:1'], at='+network')


# What has the focus once a page of the sidebar's is opened and left, each way there is, and what a key does then
AWAY = EDIT_KEYS[:EDIT_KEYS.index('    readonly property var steps: [')] + '''
    function named(name) { return harness.find(content, c => c.objectName === name); }
    function click(item, x, y) { return () => { const it = item(), p = it.mapToItem(content, x ? it.width - x : it.width / 2, y ? it.height - y : it.height / 2); keys.mouseClick(content, p.x, p.y); }; }
    function sayKeys(when) { // Enter and Delete, and what the grid, the focus and the page are after each
        const say = key => () => {
            const at = harness.here();
            harness.seen[when] = (harness.seen[when] ?? []).concat([[at?.buttonData?.type ?? at?.objectName ?? "", !!at?.visible, harness.tiles().join(" ")]]);
        };
        return [say(), harness.press(Qt.Key_Delete), say(), harness.press(Qt.Key_Return), say()];
    }
    function sayAt(when) { return () => { const at = harness.here(); harness.seen[when] = [at?.buttonData?.type ?? at?.objectName ?? "", !!at?.visible, !!at?.focusRing?.shown]; }; }
    readonly property var slid: Array(6).fill(() => {}) // Past the page's slide, or the sidebar's
    readonly property var toTile: [() => content.openDetail("edit"), ...slid, () => { harness.grid = harness.named("editGrid"); harness.tabTo(at => at?.buttonData && at.editMode && !at.catalog); harness.say("on a tile"); }]
    property var saved: []
    readonly property var fresh: [() => Config.options.sidebar.quickToggles.android.toggles = harness.saved, () => {}] // Whatever the last ones did to them
    readonly property var toTiles: [...fresh, () => content.showTiles(true), () => {}, () => harness.tabTo(at => at?.objectName === "editTiles")]
    readonly property var steps: [
        () => { GlobalStates.sidebarRightOpen = true; harness.saved = Config.options.sidebar.quickToggles.android.toggles.slice(); }, harness.click(() => harness.named("editTiles")), ...slid, () => { harness.grid = harness.named("editGrid"); },
        harness.click(() => harness.grid.tileOf("colorPicker")), harness.click(() => harness.grid, 5, 10), ...harness.sayKeys("empty space clicked"),
        ...fresh, harness.click(() => harness.grid.tileOf("colorPicker")), harness.click(() => harness.named("back")), ...slid, ...harness.sayKeys("Back clicked"),
        ...toTiles, ...toTile, () => content.back(true), ...harness.sayKeys("Escape"),
        ...toTiles, ...toTile, () => content.back(false), ...harness.sayKeys("Back, still sliding"),
        ...toTiles, ...toTile, () => GlobalStates.sidebarRightOpen = false, ...slid, () => GlobalStates.sidebarRightOpen = true, ...slid, ...harness.sayKeys("closed and opened"),
        // Any other page, opened from a tile
        ...toTiles, () => harness.tabTo(at => at?.buttonData?.type === "colorPicker"), () => content.openDetail("nightLight"), ...slid, harness.sayAt("another page"),
        () => content.back(true), harness.sayAt("another page left")
    ]
''' + EDIT_KEYS[EDIT_KEYS.index('    StepTimer {'):]


class PageFocusTest(ShellHarnessTest):
    """What is out of sight takes no keys: a tile the keys were on in Edit tiles was still resized or removed after it."""
    SHELL = AWAY
    LANGUAGE = 'en_US'
    CONFIG = EditTilesTest.CONFIG
    run_once = EditTilesTest.run_once
    TILES = 'darkMode:2 idleInhibitor:1 colorPicker:1 mic:2'

    def test_a_click_on_the_grids_empty_space_leaves_no_tile_to_the_keys(self):
        self.assertEqual(self.seen['empty space clicked'], [['editGrid', True, self.TILES]] * 3)

    def test_edit_tiles_left_any_way_gives_the_focus_back_to_its_button_and_no_key_edits_a_tile(self):
        for way in ('Back clicked', 'Escape', 'Back, still sliding', 'closed and opened'):
            with self.subTest(way=way):
                left, deleted, entered = self.seen[way]
                self.assertEqual([left, deleted], [['editTiles', True, self.TILES]] * 2)
                self.assertEqual(entered[1:], [True, self.TILES])

    def test_every_other_page_takes_the_focus_as_it_opens_and_gives_it_back(self):
        self.assertEqual([self.seen['another page'], self.seen['another page left']], [['back', True, True], ['colorPicker', True, True]])


SLIDER_OSD = '''//@ pragma UseQApplication
//@ pragma Env QT_QUICK_CONTROLS_STYLE=Basic
import qs
import qs.services
import qs.modules.common
import qs.modules.ii.sidebarRight
import qs.modules.common.models.quickToggles
import qs.modules.ii.onScreenDisplay
import QtQuick
import Quickshell

ShellRoot {
    id: harness
    property var seen: ({})
    AudioToggle { id: audioTile }
    function all(item, test, out) {
        out = out ?? [];
        for (const child of item.children) {
            if (test(child))
                out.push(child);
            harness.all(child, test, out);
        }
        return out;
    }
    function slider(symbol) {
        return harness.all(sliders, c => c.materialSymbol === symbol)[0];
    }

    OnScreenDisplay { id: osd }
    FloatingWindow {
        implicitWidth: 428
        implicitHeight: 200
        QuickSliders {
            id: sliders
            anchors.fill: parent
        }
    }
    StepTimer {
        property int step: 0
        interval: 700 // Past the quiet a slider's change leaves
        running: Config.ready && ForkConfig.ready
        onFired: {
            const brightness = harness.slider("light_mode");
            const volume = harness.slider("volume_up");
            switch (step++) {
            case 0:
                brightness.value = 0.8;
                brightness.moved();
                harness.seen.brightnessFromSlider = GlobalStates.osdVolumeOpen;
                brightness.value = 0.1;
                brightness.moved();
                harness.seen.gammaFromSlider = GlobalStates.osdVolumeOpen;
                volume.value = 0.7;
                volume.moved();
                harness.seen.volumeFromSlider = GlobalStates.osdVolumeOpen;
                break;
            case 1:
                audioTile.mainAction();
                harness.seen.muteFromTile = [Audio.sink.audio.muted, GlobalStates.osdVolumeOpen];
                break;
            case 2:
                Audio.sink.audio.muted = false; // What the mute key does
                harness.seen.muteFromKey = GlobalStates.osdVolumeOpen;
                GlobalStates.osdVolumeOpen = false;
                Audio.sink.audio.volume = 0.3; // What the volume keys do
                harness.seen.volumeFromKey = GlobalStates.osdVolumeOpen;
                GlobalStates.osdVolumeOpen = false;
                Brightness.getMonitorForScreen(null).setBrightness(0.6); // What the brightness keys do
                harness.seen.brightnessFromKey = GlobalStates.osdVolumeOpen;
                console.log("TEST seen: " + JSON.stringify(harness.seen));
                console.log("TEST load ok: true");
                Qt.quit();
            }
        }
    }
}
'''

# The services report a change as they make it, as the real ones do: Brightness's monitor as its brightness is set,
# Hyprsunset as it's asked for a gamma, and the sink its volume (Pipewire's may come back a moment later).
SLIDER_OSD_STUBS = {
    'services/Brightness.qml': '''pragma Singleton
import QtQuick
import Quickshell
Singleton {
    id: root
    signal brightnessChanged()
    readonly property var monitor: ({ brightness: 0.5, setBrightness: value => root.brightnessChanged() })
    function getMonitorForScreen(screen) { return root.monitor; }
}
''',
    'services/Hyprsunset.qml': '''pragma Singleton
import QtQuick
import Quickshell
Singleton {
    id: root
    signal gammaChangeAttempt()
    property int gamma: 100
    property int gammaLowerLimit: 25
    function setGamma(value) { root.gamma = value; root.gammaChangeAttempt(); }
}
''',
    'services/Audio.qml': '''pragma Singleton
import QtQuick
import Quickshell
Singleton {
    id: root
    signal sinkProtectionTriggered(string reason)
    property bool ready: true
    property QtObject sink: QtObject {
        property QtObject audio: QtObject {
            property real volume: 0.5
            property bool muted: false
        }
    }
    property var source: null
    property real value: 0
    readonly property real hardMaxValue: 2
    function toggleMute() { root.sink.audio.muted = !root.sink.audio.muted; }
}
''',
}


class SliderOsdTest(ShellHarnessTest):
    SHELL = SLIDER_OSD
    CONFIG = {'sidebar': {'quickSliders': {'enable': True, 'showBrightness': True, 'showVolume': True, 'showMic': False}}}

    # The OSD's layer-shell window needs Wayland: a plain window in its place (as tests/test_osd_lock_qml.py does)
    def run_once(self):
        for path, text in SLIDER_OSD_STUBS.items():
            (self.config / path).write_text(text)
        path = self.config / 'modules/ii/onScreenDisplay/OnScreenDisplay.qml'
        text = path.read_text().replace('sourceComponent: PanelWindow {', 'sourceComponent: FloatingWindow {')
        text = re.sub(r'\n {12}(?:WlrLayershell\.\w+|exclusionMode|exclusiveZone): [^\n]*', '', text)
        text = re.sub(r'\n {12}(?:anchors|margins|mask: Region) \{\n.*?\n {12}\}', '', text, flags=re.S)
        path.write_text(text)
        self.seen = json.loads(self.run_harness()['seen'])

    def test_a_change_from_the_sidebar_slider_leaves_the_osd_down(self):
        self.assertEqual([self.seen[k] for k in ('brightnessFromSlider', 'gammaFromSlider', 'volumeFromSlider')],
                         [False, False, False], self.seen)

    def test_a_mute_from_the_sidebars_tile_leaves_the_osd_down(self):
        self.assertEqual(self.seen['muteFromTile'], [True, False], self.seen)

    def test_the_same_change_from_a_key_brings_the_osd_up(self):
        self.assertEqual([self.seen[k] for k in ('brightnessFromKey', 'volumeFromKey', 'muteFromKey')], [True] * 3, self.seen)


if __name__ == '__main__':
    unittest.main()
