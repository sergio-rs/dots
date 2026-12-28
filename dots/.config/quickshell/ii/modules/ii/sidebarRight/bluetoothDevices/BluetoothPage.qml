pragma ComponentBehavior: Bound
import qs
import qs.services
import qs.modules.common
import qs.modules.common.widgets
import qs.modules.ii.bar
import qs.modules.ii.sidebarRight
import QtQuick
import Quickshell
import Quickshell.Bluetooth

// Bluetooth's page, as a Pixel's Connected devices page: the main switch, then the devices in three groups, the
// connected ones filled at the top, those saved (a tap connects one, its bin forgets it) and those found nearby (a tap
// pairs one and then connects it, as the Pixel's does), each named with its battery where it gives one.
SidebarDetailPage {
    id: root
    title: Translation.tr("Bluetooth")
    switchLabel: Translation.tr("Use Bluetooth")
    switchChecked: BluetoothStatus.enabled
    onSwitchToggled: {
        const adapter = Bluetooth.defaultAdapter;
        if (adapter)
            adapter.enabled = !adapter.enabled;
    }
    busy: Bluetooth.defaultAdapter?.discovering ?? false
    settingsCommand: Config.options.apps.bluetooth
    // The devices a tap is pairing: once one is paired it moves to the saved ones, whose row for it connects it. Left
    // when the page is, or as the sidebar starts to close, so a device paired later some other way isn't connected unasked.
    property list<string> pairing: []
    function done(address) {
        const was = root.pairing.includes(address);
        root.pairing = root.pairing.filter(other => other !== address);
        return was;
    }
    onVisibleChanged: if (!root.visible) root.pairing = []
    Connections {
        target: GlobalStates
        function onSidebarRightOpenChanged() {
            if (!GlobalStates.sidebarRightOpen)
                root.pairing = [];
        }
    }

    function status(device) {
        const state = device.connected ? Translation.tr("Connected") : "";
        if (!device.batteryAvailable)
            return state;
        const battery = `${Math.round(device.battery * 100)}%`;
        return state.length > 0 ? `${state} • ${battery}` : battery;
    }

    PopupSection {
        visible: BluetoothStatus.connectedDevices.length > 0
        label: Translation.tr("Connected")
        Repeater {
            model: ScriptModel {
                values: BluetoothStatus.connectedDevices
            }
            delegate: PopupRow {
                id: connectedRow
                required property var modelData
                Component.onCompleted: root.done(connectedRow.modelData.address) // Connected by itself
                icon: Icons.getBluetoothDeviceMaterialSymbol(connectedRow.modelData.icon || "")
                label: connectedRow.modelData.name || Translation.tr("Unknown device")
                subtitle: root.status(connectedRow.modelData)
                selected: true
                trailing: PopupButton {
                    variant: "icon"
                    symbol: "link_off"
                    tip: Translation.tr("Disconnect")
                    onClicked: connectedRow.modelData.disconnect()
                }
            }
        }
    }

    PopupSection {
        visible: BluetoothStatus.pairedButNotConnectedDevices.length > 0
        label: Translation.tr("Saved devices")
        Repeater {
            model: ScriptModel {
                values: BluetoothStatus.pairedButNotConnectedDevices
            }
            delegate: PopupRow {
                id: savedRow
                required property var modelData
                Component.onCompleted: {
                    if (root.done(savedRow.modelData.address))
                        savedRow.modelData.connect();
                }
                icon: Icons.getBluetoothDeviceMaterialSymbol(savedRow.modelData.icon || "")
                label: savedRow.modelData.name || Translation.tr("Unknown device")
                subtitle: root.status(savedRow.modelData)
                tappable: true
                showChevron: false
                onTapped: savedRow.modelData.connect()
                // Forgetting can't be undone from here, so the bin asks once more, as a labelled button, before it does
                property bool confirming: false
                Timer {
                    running: savedRow.confirming
                    interval: 4000
                    onTriggered: savedRow.confirming = false
                }
                trailing: PopupButton {
                    variant: savedRow.confirming ? "tonal" : "icon"
                    symbol: "delete"
                    label: savedRow.confirming ? Translation.tr("Forget") : ""
                    tip: Translation.tr("Forget")
                    onClicked: {
                        if (savedRow.confirming)
                            savedRow.modelData.forget();
                        savedRow.confirming = !savedRow.confirming;
                    }
                }
            }
        }
    }

    PopupSection {
        visible: BluetoothStatus.unpairedDevices.length > 0
        label: Translation.tr("Available devices")
        Repeater {
            model: ScriptModel {
                values: BluetoothStatus.unpairedDevices
            }
            delegate: PopupRow {
                id: newRow
                required property var modelData
                icon: Icons.getBluetoothDeviceMaterialSymbol(newRow.modelData.icon || "")
                label: newRow.modelData.name || Translation.tr("Unknown device")
                subtitle: newRow.modelData.pairing ? Translation.tr("Pairing…") : ""
                tappable: !newRow.modelData.pairing
                showChevron: false
                onTapped: {
                    root.pairing = root.pairing.concat([newRow.modelData.address]);
                    newRow.modelData.pair();
                }
            }
        }
    }
}
