#!/usr/bin/env python3
"""The OSD and the lock screen, in isolated, offscreen Quickshell (tests/shell_harness.py). The OSD shows at once when a
key asks for it, stays drawn while it fades out, comes straight back when asked mid-fade, and its bar follows the value
at once. The lock's surface is loaded in a plain window, without taking the session lock: its toolbars are there at
once, the typed password's shapes and cursor follow the keys at once, and a settled shape shows its selection and settles back once it ends. How either looks is by eye.
Run with: python3 tests/run.py osd_lock
"""
import json
import re
import shutil
import unittest

from shell_harness import SOURCE, ShellHarnessTest

HARNESS = '''//@ pragma UseQApplication
//@ pragma Env QT_QUICK_CONTROLS_STYLE=Basic
import qs
import qs.services
import qs.modules.common
import qs.modules.common.panels.lock
import qs.modules.ii.onScreenDisplay
import qs.modules.ii.lock
import QtQuick
import Quickshell

ShellRoot {
    id: harness
    property var seen: ({})

    function all(item, test, out) {
        out = out ?? [];
        for (const child of item.children) {
            if (test(child))
                out.push(child);
            harness.all(child, test, out);
        }
        return out;
    }
    function toolbars() {
        return harness.all(surface, c => c.enableShadow !== undefined && c.padding !== undefined)
            .map(t => ({ opacity: t.opacity, scale: t.scale }));
    }
    function chars() {
        return harness.all(surface, c => c.charSize !== undefined)[0];
    }
    function shapes() {
        return harness.all(harness.chars(), c => c.shape !== undefined && c.implicitSize !== undefined).length;
    }
    function shapeColours() {
        return harness.all(harness.chars(), c => c.shape !== undefined && c.implicitSize !== undefined).map(c => String(c.color));
    }
    function osdPart(name) {
        return harness.all(indicator, c => c.objectName === name)[0];
    }
    function osdLook() {
        const fill = harness.osdPart("osdFill");
        return { filled: fill.width / fill.parent.width, icon: String(harness.osdPart("osdIcon").color) };
    }
    function cursorX() {
        const chars = harness.chars();
        return harness.all(chars, c => c.implicitWidth === 2 && c.implicitHeight === chars.charSize)[0].x;
    }

    OnScreenDisplay { id: osd }

    LockContext { id: lockContext }

    FloatingWindow {
        implicitWidth: 1200
        implicitHeight: 400
        LockSurface {
            id: surface
            anchors.fill: parent
            shared: lockContext
            Component.onCompleted: harness.seen.toolbarsAtLoad = harness.toolbars()
        }
        OsdValueIndicator {
            id: indicator
            name: "Volume"
            icon: "volume_up"
            value: 0.2
        }
    }

    Timer {
        id: midFade
        interval: 60
        onTriggered: {
            harness.seen.midFade = { opacity: osd.osdOpacity, open: GlobalStates.osdVolumeOpen, drawn: osd.drawn };
            osd.triggerOsd();
            harness.seen.backMidFade = osd.osdOpacity;
        }
    }

    StepTimer {
        property int step: 0
        interval: 500
        running: Config.ready && ForkConfig.ready
        onFired: {
            switch (step++) {
            case 0:
                harness.seen.closedAtFirst = osd.osdOpacity;
                osd.protectionMessage = "Volume too loud";
                osd.triggerOsd();
                harness.seen.shownAtOnce = { opacity: osd.osdOpacity, drawn: osd.drawn };
                harness.seen.osdLow = harness.osdLook();
                indicator.value = 0.8;
                harness.seen.barAtOnce = harness.osdLook();
                indicator.value = 0;
                harness.seen.osdEmpty = harness.osdLook();
                indicator.value = 1;
                harness.seen.osdFull = harness.osdLook();
                harness.seen.osdColours = { onFill: String(Tokens.color.onPrimary), onTrack: String(Tokens.color.onSurfaceVariant) };
                break;
            case 1:
                GlobalStates.osdVolumeOpen = false;
                midFade.start();
                break;
            case 2:
                GlobalStates.osdVolumeOpen = false;
                break;
            case 3:
                harness.seen.faded = { opacity: osd.osdOpacity, message: osd.protectionMessage, drawn: osd.drawn };
                lockContext.password = "abc";
                harness.seen.typed = { shapes: harness.shapes(), cursorX: harness.cursorX(), charSize: harness.chars().charSize };
                break;
            case 4:
                const field = harness.all(surface, c => c.echoMode !== undefined && c.selectAll !== undefined)[0];
                field.selectAll();
                harness.seen.selected = { shapes: harness.shapeColours(), colour: String(harness.chars().selectedTextColor) };
                field.deselect();
                harness.seen.deselected = { shapes: harness.shapeColours(), colour: String(Tokens.color.onSurfaceVariant) };
                const middle = item => {
                    const at = item.mapToItem(surface, item.width / 2, item.height / 2);
                    return { x: Math.round(at.x), y: Math.round(at.y) };
                };
                const time = harness.all(surface, c => c.objectName === "lockTime")[0];
                const date = harness.all(surface, c => c.objectName === "lockDate")[0];
                harness.seen.lockClock = { time: middle(time), date: middle(date), surface: { x: Math.round(surface.width / 2), y: Math.round(surface.height / 2) } };
                console.log("TEST seen: " + JSON.stringify(harness.seen));
                console.log("TEST load ok: true");
                Qt.quit();
            }
        }
    }
}
'''


class OsdLockTest(ShellHarnessTest):
    SHELL = HARNESS

    def install_services(self):
        super().install_services()
        shutil.copytree(SOURCE / 'services', self.config / 'services', dirs_exist_ok=True,
                        ignore=shutil.ignore_patterns('IdleInhibit.qml', 'KeyringStorage.qml', 'Translation.qml',
                                                      'Battery.qml', 'HyprlandXkb.qml'))
        # It asks hyprctl for the keyboard layouts, and there is no Hyprland here
        (self.config / 'services/HyprlandXkb.qml').write_text('''pragma Singleton
import QtQuick
import Quickshell
Singleton {
    property string currentLayoutCode: "us"
}
''')

    # The OSD's layer-shell window needs Wayland: a plain window in its place, without the layer's own settings, keeps
    # what it shows and when it shows it.
    def make_home(self):
        super().make_home()
        self.stub_bar_popups(up=False)  # The lock's tray (the bar's SysTray) has a popup
        path = self.config / 'modules/ii/onScreenDisplay/OnScreenDisplay.qml'
        text = path.read_text().replace('sourceComponent: PanelWindow {', 'sourceComponent: FloatingWindow {')
        text = re.sub(r'\n {12}(?:WlrLayershell\.\w+|exclusionMode|exclusiveZone): [^\n]*', '', text)
        text = re.sub(r'\n {12}(?:anchors|margins|mask: Region) \{\n.*?\n {12}\}', '', text, flags=re.S)
        path.write_text(text)

    def run_once(self):
        self.seen = json.loads(self.run_harness()['seen'])

    def test_the_osd_shows_at_once_when_a_key_asks(self):
        self.assertEqual(self.seen['closedAtFirst'], 0, self.seen)
        self.assertEqual(self.seen['shownAtOnce'], {'opacity': 1, 'drawn': True}, self.seen)

    def test_the_osd_fades_out_and_comes_straight_back_when_asked_mid_fade(self):
        fading = self.seen['midFade']
        self.assertFalse(fading['open'], self.seen)
        self.assertTrue(fading['drawn'], self.seen)  # Its window stays until the fade ends
        self.assertGreater(fading['opacity'], 0, self.seen)  # Still drawn, on its way out
        self.assertLess(fading['opacity'], 1, self.seen)
        self.assertEqual(self.seen['backMidFade'], 1, self.seen)

    def test_the_osd_is_gone_and_its_warning_cleared_once_faded(self):
        self.assertEqual(self.seen['faded'], {'opacity': 0, 'message': '', 'drawn': False}, self.seen)

    def test_the_osd_fill_follows_the_value_at_once(self):
        # The fill runs from the start to the value, less the handle and its gap past it
        self.assertGreater(self.seen['barAtOnce']['filled'], 0.7, self.seen)
        self.assertLessEqual(self.seen['barAtOnce']['filled'], 0.8, self.seen)
        self.assertEqual(self.seen['osdEmpty']['filled'], 0, self.seen)
        self.assertGreater(self.seen['osdFull']['filled'], 0.9, self.seen)

    def test_the_osd_icon_reads_on_the_track_and_on_the_fill(self):
        colours = self.seen['osdColours']
        self.assertEqual(self.seen['osdEmpty']['icon'], colours['onTrack'], self.seen)
        self.assertEqual(self.seen['osdLow']['icon'], colours['onFill'], self.seen)
        self.assertEqual(self.seen['osdFull']['icon'], colours['onFill'], self.seen)

    # Rather than the Pixel's top left: centred across the screen, and high enough for the rest of it to go under them
    def test_the_lock_clock_and_its_date_are_centred_across_the_upper_half(self):
        clock = self.seen['lockClock']
        self.assertAlmostEqual(clock['time']['x'], clock['surface']['x'], delta=1, msg=clock)
        self.assertAlmostEqual(clock['date']['x'], clock['surface']['x'], delta=1, msg=clock)
        self.assertLess(clock['time']['y'], clock['date']['y'], clock)  # The date under the time
        self.assertLess(clock['date']['y'], clock['surface']['y'], clock)

    def test_the_lock_toolbars_are_there_at_once(self):
        self.assertEqual(self.seen['toolbarsAtLoad'], [{'opacity': 1, 'scale': 1}] * 3, self.seen)

    def test_the_password_shapes_and_cursor_follow_the_keys_at_once(self):
        typed = self.seen['typed']
        self.assertEqual(typed['shapes'], 3, self.seen)
        self.assertEqual(typed['cursorX'], 3 * typed['charSize'], self.seen)

    def test_settled_password_shapes_take_the_selection_colour_and_settle_back(self):
        for state in ('selected', 'deselected'):
            self.assertEqual(self.seen[state]['shapes'], [self.seen[state]['colour']] * 3, self.seen)


if __name__ == '__main__':
    unittest.main()
