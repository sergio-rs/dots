import qs.modules.common
import qs.modules.common.widgets
import qs.services
import QtQuick
import QtQuick.Layouts

MouseArea {
    id: root
    property bool borderless: Config.options.bar.borderless
    readonly property var chargeState: Battery.chargeState
    readonly property bool isCharging: Battery.isCharging
    readonly property bool isPluggedIn: Battery.isPluggedIn
    readonly property real percentage: Battery.percentage
    readonly property bool isLow: percentage <= Config.options.battery.low / 100

    implicitWidth: batteryProgress.implicitWidth
    implicitHeight: Appearance.sizes.barHeight
    readonly property real chipHeight: batteryProgress.valueBarHeight
    readonly property alias chip: batteryProgress

    hoverEnabled: !Config.options.bar.tooltips.clickToShow

    ClippedProgressBar {
        id: batteryProgress
        anchors.centerIn: parent
        valueBarWidth: 64
        valueBarHeight: 24
        value: percentage
        text: Math.round(percentage * 100) + "%"
        highlightColor: (isLow && !isCharging) ? Tokens.color.error : Tokens.color.onSecondaryContainer

        Item {
            anchors.centerIn: parent
            width: batteryProgress.valueBarWidth
            height: batteryProgress.valueBarHeight

            RowLayout {
                anchors {
                    horizontalCenter: parent.horizontalCenter
                    bottom: parent.bottom
                    bottomMargin: (parent.height - height) / 2
                }
                spacing: Appearance.sizes.iconTextSpacingCompact

                MaterialSymbol {
                    id: boltIcon
                    Layout.alignment: Qt.AlignVCenter
                    fill: 1
                    text: {
                        if (isCharging)
                            return "bolt";
                        else if (isPluggedIn)
                            return "electrical_services";
                        else
                            return Icons.getBatteryIcon(percentage * 100);
                    }
                    iconSize: Appearance.font.pixelSize.larger
                }
                StyledText {
                    Layout.alignment: Qt.AlignVCenter
                    font.pixelSize: batteryProgress.font.pixelSize // Not the whole font: a Control's carries no axes
                    font.weight: batteryProgress.font.weight
                    text: batteryProgress.text
                }
            }
        }
    }

    BarCard {
        BatteryPopup {
            hoverTarget: root
        }
    }
}
