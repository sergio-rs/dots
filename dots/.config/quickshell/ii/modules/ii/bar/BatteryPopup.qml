import qs.modules.common
import qs.services
import QtQuick
import QtQuick.Layouts
import Quickshell.Services.UPower

PopupFrame {
    id: root
    name: "battery"
    style: PopupFrame.Glance

    function duration(seconds) {
        const hours = Math.floor(seconds / 3600);
        const minutes = Math.floor((seconds % 3600) / 60);
        return hours > 0 ? `${hours} h ${minutes} min` : `${minutes} min`;
    }

    readonly property bool discharging: Battery.chargeState === UPowerDeviceState.Discharging
    readonly property real timeLeft: Battery.isCharging ? Battery.timeToFull : Battery.timeToEmpty
    readonly property bool timeKnown: (Battery.isCharging || root.discharging) && root.timeLeft > 0 && Battery.energyRate > 0.01

    ColumnLayout {
        anchors.centerIn: parent
        spacing: Appearance.sizes.panelBlockSpacing

        PopupHeader {
            icon: Battery.isCharging ? "battery_charging_full" : "battery_android_full"
            title: Translation.tr("Battery")
            subtitle: Battery.available ? "" : Translation.tr("Battery data unavailable")
        }

        PopupSection {
            visible: Battery.available
            PopupRow {
                icon: "battery_android_full"
                label: Translation.tr("Charge")
                value: `${Math.round(Battery.percentage * 100)}%`
                dotColor: Battery.isCriticalAndNotCharging ? Tokens.color.error
                    : Battery.isLowAndNotCharging ? Tokens.color.warning : "transparent"
            }
            PopupRow {
                icon: "bolt"
                label: Translation.tr("Power")
                value: {
                    if (Battery.chargeState === UPowerDeviceState.FullyCharged)
                        return Translation.tr("Fully charged");
                    if (Battery.isCharging)
                        return Battery.energyRate > 0 ? Translation.tr("Charging at %1 W").arg(Translation.number(Battery.energyRate, 1))
                            : Translation.tr("Charging");
                    if (root.discharging)
                        return Battery.energyRate > 0 ? Translation.tr("Discharging at %1 W").arg(Translation.number(Battery.energyRate, 1))
                            : Translation.tr("Discharging");
                    return Battery.isPluggedIn ? Translation.tr("Plugged in") : Translation.tr("Unknown");
                }
            }
            PopupRow {
                visible: root.timeKnown
                icon: "schedule"
                label: Battery.isCharging ? Translation.tr("Full in") : Translation.tr("Left")
                value: root.duration(root.timeLeft)
            }
            PopupRow {
                icon: "heart_check"
                label: Translation.tr("Health")
                value: Battery.health > 0 ? `${Battery.health.toFixed(0)}%` : Translation.tr("Unknown")
            }
        }
    }
}
