import qs.modules.common.functions
import QtQuick
import QtQuick.Layouts
import qs
import qs.services
import qs.modules.common
import qs.modules.common.widgets

// end-4's indicators (muted, keyboard layout, unread, network, bluetooth), the rightSidebarButton the right
// sidebar opens on, and the battery after it, as end-4's bar (BarContent) has them. Both ends are
// round, so a group pads them concentric: `startHeight` and `endHeight`.
GridLayout {
    id: root
    columnSpacing: Appearance.sizes.barGroupSpacing
    readonly property real startHeight: rightSidebarButton.implicitHeight
    readonly property real endHeight: battery.visible ? batteryIndicator.chipHeight : rightSidebarButton.implicitHeight

    RippleButton { // The id NotificationUnreadCount reads its colour from
        id: rightSidebarButton
        Accessible.name: StringUtils.spoken([Translation.tr("Right sidebar"),
            Audio.sink?.audio?.muted ? Translation.tr("Muted") : "", Audio.source?.audio?.muted ? Translation.tr("Microphone off") : "",
            HyprlandXkb.layoutCodes.length > 1 ? HyprlandXkb.currentLayoutCode : "",
            Notifications.unread > 0 ? Translation.tr("%1 notifications").arg(Notifications.unread) : ""])
        Layout.alignment: Qt.AlignCenter
        implicitWidth: indicators.implicitWidth + 10 * 2
        implicitHeight: indicators.implicitHeight + 5 * 2

        buttonRadius: Tokens.shape.full
        // No selected fill while the sidebar is up: the open sidebar is the one sign of it, as the Pixel's status bar
        // stays as it is under the open shade.
        readonly property color colText: Tokens.color.onBackground

        onPressed: GlobalStates.sidebarRightOpen = !GlobalStates.sidebarRightOpen
        readonly property Item barStop: background // BarKeys
        function barPress() {
            GlobalStates.sidebarRightOpen = true;
        }

        GridLayout {
            id: indicators
            anchors.centerIn: parent
            property real realSpacing: Appearance.sizes.barItemGap
            columnSpacing: 0

            Revealer {
                reveal: Audio.sink?.audio?.muted ?? false
                Layout.fillHeight: true
                Layout.rightMargin: reveal ? indicators.realSpacing : 0
                Behavior on Layout.rightMargin {
                    animation: Tokens.motion.resize.numberAnimation.createObject(this)
                }
                MaterialSymbol {
                    text: "volume_off"
                    iconSize: Appearance.font.pixelSize.larger
                    color: rightSidebarButton.colText
                }
            }
            Revealer {
                reveal: Audio.source?.audio?.muted ?? false
                Layout.fillHeight: true
                Layout.rightMargin: reveal ? indicators.realSpacing : 0
                Behavior on Layout.rightMargin {
                    animation: Tokens.motion.resize.numberAnimation.createObject(this)
                }
                MaterialSymbol {
                    text: "mic_off"
                    iconSize: Appearance.font.pixelSize.larger
                    color: rightSidebarButton.colText
                }
            }
            HyprlandXkbIndicator {
                Layout.alignment: Qt.AlignCenter
                Layout.rightMargin: indicators.realSpacing
                color: rightSidebarButton.colText
            }
            Revealer {
                reveal: Notifications.silent || Notifications.unread > 0
                Layout.fillHeight: true
                Layout.rightMargin: reveal ? indicators.realSpacing : 0
                Behavior on Layout.rightMargin {
                    animation: Tokens.motion.resize.numberAnimation.createObject(this)
                }
                implicitHeight: reveal ? unreadCount.implicitHeight : 0
                implicitWidth: reveal ? unreadCount.implicitWidth : 0
                NotificationUnreadCount {
                    id: unreadCount
                }
            }
            MaterialSymbol {
                objectName: "networkIcon"
                text: Network.materialSymbol
                iconSize: Appearance.font.pixelSize.larger
                color: rightSidebarButton.colText
            }
            MaterialSymbol {
                Layout.leftMargin: indicators.realSpacing
                visible: BluetoothStatus.available
                text: BluetoothStatus.connected ? "bluetooth_connected" : BluetoothStatus.enabled ? "bluetooth" : "bluetooth_disabled"
                iconSize: Appearance.font.pixelSize.larger
                color: rightSidebarButton.colText
            }
        }
    }

    MouseArea {
        id: battery
        Accessible.role: Accessible.Button
        Accessible.name: StringUtils.spoken([Translation.tr("Battery"), Math.round(Battery.percentage * 100) + "%"])
        Accessible.onPressAction: if (battery.enabled) GlobalStates.sidebarRightOpen = !GlobalStates.sidebarRightOpen
        Layout.alignment: Qt.AlignVCenter
        implicitWidth: batteryIndicator.implicitWidth
        implicitHeight: batteryIndicator.implicitHeight
        visible: Battery.available
        readonly property Item barStop: batteryIndicator.chip // BarKeys
        onPressed: GlobalStates.sidebarRightOpen = !GlobalStates.sidebarRightOpen

        BatteryIndicator {
            id: batteryIndicator
            anchors.fill: parent
            acceptedButtons: Qt.NoButton // The press is the area's, under it
            cursorShape: Qt.PointingHandCursor
        }
    }
}
