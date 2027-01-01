pragma ComponentBehavior: Bound
import QtQuick
import QtQuick.Layouts
import Quickshell
import qs
import qs.services
import qs.modules.common
import qs.modules.common.widgets

// Material 3 Expressive's floating toolbar: the widgets' toggles, the time and the battery. A shortcut (docs/shortcuts.md) opens the
// overlay, so it is there at once.
Toolbar {
    id: root

    visible: GlobalStates.overlayOpen

    Repeater {
        model: ScriptModel {
            values: OverlayContext.availableWidgets
        }
        delegate: WidgetButton {
            required property var modelData
            identifier: modelData.identifier
            symbol: modelData.materialSymbol
        }
    }

    Separator {}
    TimeWidget {}
    Separator {
        visible: Battery.available
    }
    BatteryWidget {
        visible: Battery.available
    }

    component Separator: Rectangle {
        implicitWidth: 1
        color: Tokens.color.outlineVariant
        Layout.fillHeight: true
        Layout.topMargin: Appearance.sizes.overlayTaskbarInset
        Layout.bottomMargin: Appearance.sizes.overlayTaskbarInset
    }

    component TimeWidget: StyledText {
        Layout.alignment: Qt.AlignVCenter
        Layout.leftMargin: Appearance.sizes.overlayTaskbarInset
        Layout.rightMargin: Appearance.sizes.overlayTaskbarReadoutGap

        text: DateTime.time
        color: Tokens.color.onSurface
        axes: Appearance.font.variableAxes.numbers
        font {
            family: Appearance.font.family.numbers
            pixelSize: 22
        }
    }

    component BatteryWidget: Row {
        id: batteryWidget
        Layout.alignment: Qt.AlignVCenter
        Layout.leftMargin: Appearance.sizes.overlayTaskbarReadoutGap
        Layout.rightMargin: Appearance.sizes.overlayTaskbarInset
        spacing: Appearance.sizes.iconTextSpacingCompact
        property color colText: Battery.isLowAndNotCharging ? Tokens.color.error : Tokens.color.onSurface

        MaterialSymbol {
            id: boltIcon
            anchors.verticalCenter: parent.verticalCenter
            fill: 1
            text: Battery.isCharging ? "bolt" : "battery_android_full"
            color: batteryWidget.colText
            iconSize: 24
            animateChange: true
        }

        StyledText {
            id: batteryText
            anchors.verticalCenter: parent.verticalCenter
            text: Math.round(Battery.percentage * 100) + "%"
            color: batteryWidget.colText
            axes: Appearance.font.variableAxes.numbers
            font {
                family: Appearance.font.family.numbers
                pixelSize: 18
            }
        }
    }

    component WidgetButton: PopupButton {
        id: widgetButton
        variant: "icon"
        size: "toolbar"
        required property string identifier

        toggled: Persistent.states.overlay.open.includes(identifier)
        altAction: () => OverlayContext.requestCenter(identifier)
        onClicked: {
            if (widgetButton.toggled) {
                Persistent.states.overlay.open = Persistent.states.overlay.open.filter(type => type !== identifier);
            } else {
                Persistent.states.overlay.open.push(identifier);
            }
        }
    }
}
