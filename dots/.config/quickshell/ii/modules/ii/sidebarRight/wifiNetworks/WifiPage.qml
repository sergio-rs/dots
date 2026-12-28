pragma ComponentBehavior: Bound
import qs
import qs.services
import qs.services.network
import qs.modules.common
import qs.modules.common.widgets
import qs.modules.ii.bar
import qs.modules.ii.sidebarRight
import QtQuick
import QtQuick.Layouts
import Quickshell

// Wi-Fi's page, as a Pixel's Internet page: the main switch, the network in use on its own, filled, then the others
// as one group, a lock on the ones that ask for a password; a tap joins one, and one that needs a password asks for
// it in a card of its own above the list.
SidebarDetailPage {
    id: root
    title: Translation.tr("Wi-Fi")
    switchLabel: Translation.tr("Use Wi-Fi")
    switchChecked: Network.wifiEnabled
    onSwitchToggled: Network.enableWifi(!Network.wifiEnabled)
    busy: Network.wifiScanning
    settingsCommand: Network.ethernet ? Config.options.apps.networkEthernet : Config.options.apps.network
    readonly property var others: Network.friendlyWifiNetworks.filter(network => !network.active)
    readonly property WifiAccessPoint asking: Network.friendlyWifiNetworks.find(network => network.askingPassword) ?? null
    onAskingChanged: passwordField.text = "" // One network's password is never offered to the next

    function strengthSymbol(network) {
        const strength = network?.strength ?? 0;
        return strength > 80 ? "signal_wifi_4_bar" : strength > 60 ? "network_wifi_3_bar" : strength > 40 ? "network_wifi_2_bar" : strength > 20 ? "network_wifi_1_bar" : "signal_wifi_0_bar";
    }

    PopupSection {
        visible: !!Network.active
        label: Translation.tr("Connected")
        PopupRow {
            icon: root.strengthSymbol(Network.active)
            label: Network.active?.ssid ?? ""
            subtitle: Translation.tr("Connected")
            selected: true
            // An open network may sign in on a page of its own
            trailing: PopupButton {
                visible: (Network.active?.security ?? "").trim().length === 0
                variant: "icon"
                symbol: "open_in_browser"
                tip: Translation.tr("Open network portal")
                onClicked: {
                    Network.openPublicWifiPortal();
                    GlobalStates.sidebarRightOpen = false;
                }
            }
        }
    }

    PopupSection {
        visible: root.asking !== null
        label: Translation.tr("Password for %1").arg(root.asking?.ssid ?? "")
        DetailCard {
            MaterialTextField {
                id: passwordField
                Layout.fillWidth: true
                placeholderText: Translation.tr("Password")
                echoMode: TextInput.Password
                inputMethodHints: Qt.ImhSensitiveData
                onAccepted: Network.changePassword(root.asking, passwordField.text)
            }
            RowLayout {
                Layout.fillWidth: true
                Layout.topMargin: Appearance.sizes.detailButtonGap
                spacing: Appearance.sizes.detailButtonGap
                Item {
                    Layout.fillWidth: true
                }
                PopupButton {
                    variant: "tonal"
                    label: Translation.tr("Cancel")
                    onClicked: root.asking.askingPassword = false
                }
                PopupButton {
                    variant: "filled"
                    label: Translation.tr("Connect")
                    onClicked: Network.changePassword(root.asking, passwordField.text)
                }
            }
        }
    }

    PopupSection {
        visible: root.others.length > 0
        label: Translation.tr("Available networks")
        Repeater {
            model: ScriptModel {
                values: root.others
            }
            delegate: PopupRow {
                id: networkRow
                required property WifiAccessPoint modelData
                readonly property bool joining: Network.wifiConnectTarget === networkRow.modelData
                icon: root.strengthSymbol(networkRow.modelData)
                label: networkRow.modelData.ssid || Translation.tr("Unknown")
                subtitle: networkRow.joining ? Translation.tr("Connecting…") : ""
                tappable: !networkRow.joining
                showChevron: false
                onTapped: Network.connectToWifiNetwork(networkRow.modelData)
                trailing: MaterialSymbol {
                    visible: networkRow.modelData.isSecure
                    text: "lock"
                    iconSize: Appearance.font.pixelSize.larger
                    color: Tokens.color.onSurfaceVariant
                }
            }
        }
    }
}
