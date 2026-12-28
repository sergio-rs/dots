#!/usr/bin/env python3
"""The right sidebar's Bluetooth and volume pages and the polkit prompt, in isolated, offscreen Quickshell
(tests/shell_harness.py): each, and the Night Light page, loads with nothing in the log; the Bluetooth page's rows do
what fits each device (a connected one's button disconnects it, a saved one connects on a tap and its button forgets
it pressed twice, a new one pairs on a tap and then connects); the polkit prompt submits what was typed and cancels. How they look is by eye.
Run with: python3 tests/run.py system_dialogs
"""
import json
import unittest

from shell_harness import ShellHarnessTest

HARNESS = '''//@ pragma UseQApplication
//@ pragma Env QT_QUICK_CONTROLS_STYLE=Basic
import qs
import qs.services
import qs.modules.common
import qs.modules.common.widgets
import qs.modules.ii.sidebarRight.bluetoothDevices
import qs.modules.ii.sidebarRight.volumeMixer
import qs.modules.ii.sidebarRight.nightLight
import qs.modules.ii.polkit
import QtQuick
import Quickshell

ShellRoot {
    id: harness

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
    // Each row of the page by its label: what its subtitle says, what a tap and its buttons do, in that order, and
    // what its buttons do pressed once more
    function rows(page) {
        const seen = {};
        const walk = item => {
            for (const child of item.children) {
                // Never the main switch, which would turn this machine's Bluetooth off
                if (child.visible && child.popupSegment === true && child.label && child.objectName !== "mainSwitch") {
                    BluetoothStatus.calls = [];
                    if (child.tappable)
                        child.tapped();
                    const buttons = [];
                    const press = item => {
                        for (const button of item.children) {
                            if (button.visible && button.tip !== undefined && button.clicked !== undefined) {
                                buttons.push(button.tip);
                                button.clicked();
                            }
                            press(button);
                        }
                    };
                    press(child);
                    const calls = BluetoothStatus.calls;
                    const pressed = buttons.length;
                    BluetoothStatus.calls = [];
                    press(child);
                    buttons.length = pressed;
                    seen[child.label] = { subtitle: child.subtitle, buttons: buttons, calls: calls, again: BluetoothStatus.calls };
                }
                walk(child);
            }
        };
        walk(page);
        return seen;
    }

    FloatingWindow {
        implicitWidth: 400
        implicitHeight: 1300
        Column {
            width: 400
            Item {
                width: 400
                height: 600
                BluetoothPage { id: bluetooth; anchors.fill: parent }
            }
            Item {
                width: 400
                height: 400
                VolumePage { id: volume; anchors.fill: parent }
            }
            Item {
                width: 400
                height: 600
                NightLightPage { anchors.fill: parent }
            }
        }
    }
    FloatingWindow {
        implicitWidth: 600
        implicitHeight: 500
        PolkitContent { id: polkit; anchors.fill: parent }
    }

    property var seen: ({})
    Timer {
        interval: 400
        running: Config.ready && ForkConfig.ready
        onTriggered: {
            // Both new devices tapped before either has paired; what their pairing brings is read once it has
            harness.seen.bluetooth = harness.rows(bluetooth);
            BluetoothStatus.calls = [];
            BluetoothStatus.finishPairing();
            paired.start();
        }
    }
    Timer {
        id: paired
        interval: 200
        onTriggered: {
            const seen = harness.seen;
            seen.afterPairing = BluetoothStatus.calls;
            bluetooth.pairing = ["Slow headset"]; // Still pairing as the sidebar starts to close
            GlobalStates.sidebarRightOpenChanged();
            seen.pairingAsItCloses = Array.from(bluetooth.pairing);
            const field = harness.find(polkit, c => c.echoMode !== undefined && c.placeholderText !== undefined);
            field.text = "secret";
            field.accepted();
            const cancel = harness.find(polkit, c => c.label === "Cancel" && c.clicked !== undefined);
            cancel.clicked();
            seen.polkit = PolkitService.log;
            seen.outputs = ["Speakers", "Headphones"].map(label => harness.find(volume, c => c.label === label && c.plate !== undefined)).map(row => {
                const outputs = Audio.asked;
                row.plate.click();
                return [row.label, row.plate.visible, row.plate.Accessible.selectable, row.plate.Accessible.selected, Audio.asked - outputs];
            });
            console.log("TEST seen: " + JSON.stringify(seen));
            console.log("TEST load ok: true");
            Qt.quit();
        }
    }
}
'''

# The real PolkitService registers this session's polkit agent over D-Bus, BluetoothStatus reads the machine's
# adapter, and Audio doesn't load without Pipewire.
POLKIT_STUB = '''pragma Singleton
import QtQuick
import Quickshell
Singleton {
    property var flow: null
    property bool interactionAvailable: true
    property string cleanMessage: "Authentication is needed to run a test"
    property string cleanPrompt: "Password"
    property var log: []
    function cancel() { log = log.concat(["cancel"]); }
    function submit(text) { log = log.concat(["submit " + text]); }
}
'''

BLUETOOTH_STUB = '''pragma Singleton
import QtQuick
import Quickshell
Singleton {
    id: root
    property var calls: []
    function device(name, paired, connected) {
        const log = what => root.calls = root.calls.concat([what + " " + name]);
        const device = {
            name: name, address: name, icon: "audio-headset", paired: paired, connected: connected, pairing: false,
            batteryAvailable: true, battery: 0.8,
            forget: () => log("forget"), connect: () => log("connect"), disconnect: () => log("disconnect"),
        };
        // Paired a moment later, it moves from the devices found to the saved ones, as BlueZ's does
        device.pair = () => {
            log("pair");
            root.waiting = root.waiting.concat([device]);
        };
        return device;
    }
    property var waiting: []
    function finishPairing() {
        for (const device of root.waiting) {
            device.paired = true;
            root.unpairedDevices = root.unpairedDevices.filter(other => other !== device);
            root.pairedButNotConnectedDevices = root.pairedButNotConnectedDevices.concat([device]);
        }
        root.waiting = [];
    }
    readonly property bool enabled: true
    readonly property list<var> connectedDevices: [device("Headphones", true, true)]
    property list<var> pairedButNotConnectedDevices: [device("Speaker", true, false)]
    property list<var> unpairedDevices: [device("Keyboard", false, false), device("Mouse", false, false)]
}
'''

AUDIO_STUB = '''pragma Singleton
import QtQuick
import Quickshell
Singleton {
    readonly property list<var> outputAppNodes: []
    readonly property list<var> inputAppNodes: []
    // The first is the one in use: with no Pipewire here, that one has no id either
    readonly property list<var> outputDevices: [{ nickname: "Speakers" }, { nickname: "Headphones", id: 2 }]
    property int asked: 0
    readonly property list<var> inputDevices: []
    function friendlyDeviceName(node) { return node.nickname; }
    function setDefaultSink(node) { asked++; }
    function setDefaultSource(node) {}
}
'''

# The Night Light page's services: the real ones run hyprsunset, set the screen's brightness and load a Hyprland shader
NIGHT_LIGHT_STUBS = {
    'Hyprsunset.qml': '''pragma Singleton
import QtQuick
import Quickshell
Singleton {
    property bool temperatureActive: false
    property string from: "19:00"
    property string to: "06:30"
    property int gamma: 100
    property int gammaLowerLimit: 25
    function toggleTemperature(active) {}
    function setGamma(value) {}
}
''',
    'Brightness.qml': '''pragma Singleton
import QtQuick
import Quickshell
Singleton {
    function getMonitorForScreen(screen) { return ({ brightness: 0.5, setBrightness: value => {} }); }
}
''',
    'HyprlandAntiFlashbangShader.qml': '''pragma Singleton
import QtQuick
import Quickshell
Singleton {
    property bool enabled: false
    function enable() {}
    function disable() {}
}
''',
}


class SystemDialogsTest(ShellHarnessTest):
    SHELL = HARNESS

    def run_once(self):
        services = self.config / 'services'
        (services / 'PolkitService.qml').write_text(POLKIT_STUB)
        (services / 'BluetoothStatus.qml').write_text(BLUETOOTH_STUB)
        (services / 'Audio.qml').write_text(AUDIO_STUB)
        for name, text in NIGHT_LIGHT_STUBS.items():
            (services / name).write_text(text)
        self.seen = json.loads(self.run_harness()['seen'])

    def test_a_screen_reader_is_told_which_output_is_in_use_and_only_the_others_act(self):
        self.assertEqual(self.seen['outputs'], [['Speakers', True, True, True, 0], ['Headphones', True, True, False, 1]],
                         'shown to it, one to pick, picked, and what a click asks for')

    def test_a_connected_device_shows_its_battery_and_its_button_disconnects_it(self):
        self.assertEqual(self.seen['bluetooth']['Headphones'],
                         {'subtitle': 'Connected • 80%', 'buttons': ['Disconnect'], 'calls': ['disconnect Headphones'],
                          'again': ['disconnect Headphones']})

    def test_a_saved_device_connects_on_a_tap_and_its_button_forgets_it_pressed_twice(self):
        self.assertEqual(self.seen['bluetooth']['Speaker'],
                         {'subtitle': '80%', 'buttons': ['Forget'], 'calls': ['connect Speaker'], 'again': ['forget Speaker']})

    def test_a_new_device_pairs_on_a_tap(self):
        self.assertEqual(self.seen['bluetooth']['Keyboard'],
                         {'subtitle': '', 'buttons': [], 'calls': ['pair Keyboard'], 'again': []})

    # Both tapped before either has paired: each is connected once it has
    def test_new_devices_tapped_together_each_connect_once_paired(self):
        self.assertEqual(sorted(self.seen['afterPairing']), ['connect Keyboard', 'connect Mouse'])

    # The page stays as the sidebar slides away, but a device paired by then isn't connected unasked
    def test_a_pairing_on_its_way_is_let_go_as_the_sidebar_starts_to_close(self):
        self.assertEqual(self.seen['pairingAsItCloses'], [], self.seen)

    def test_the_polkit_prompt_submits_what_was_typed_and_cancels(self):
        self.assertEqual(self.seen['polkit'], ['submit secret', 'cancel'])


if __name__ == '__main__':
    unittest.main()
