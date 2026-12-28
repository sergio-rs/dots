import qs.modules.common
import qs.modules.common.widgets
import qs.services
import Qt5Compat.GraphicalEffects
import QtQuick
import QtQuick.Controls
import QtQuick.Layouts
import Quickshell.Widgets
import Quickshell.Services.Pipewire

RadioButton {
    id: root
    padding: Appearance.sizes.radioPadding
    implicitHeight: contentItem.implicitHeight + padding * 2
    property string description
    Accessible.name: root.description
    property color activeColor: Tokens.color.primary
    property color inactiveColor: Tokens.color.onSurfaceVariant

    PointingHandInteraction {}
    FocusRing {
        targetRadius: Tokens.shape.small
        inside: true
    }

    indicator: Item{}
    
    contentItem: RowLayout {
        id: contentItem
        Layout.fillWidth: true
        spacing: Appearance.sizes.groupRowIconGap
        Rectangle {
            id: radio
            Layout.fillWidth: false
            Layout.alignment: Qt.AlignVCenter
            width: 20
            height: 20
            radius: Tokens.shape.full
            border.color: checked ? root.activeColor : root.inactiveColor
            border.width: 2
            color: "transparent"

            // Checked indicator
            Rectangle {
                anchors.centerIn: parent
                width: checked ? 10 : 4
                height: checked ? 10 : 4
                radius: Tokens.shape.full
                color: root.activeColor
                opacity: checked ? 1 : 0

                Behavior on opacity {
                    animation: Tokens.motion.standard.fastEffects.numberAnimation.createObject(this)
                }
                Behavior on width {
                    animation: Tokens.motion.resize.numberAnimation.createObject(this)
                }
                Behavior on height {
                    animation: Tokens.motion.resize.numberAnimation.createObject(this)
                }

            }

            // Hover: M3's state layer, the selected one's in its colour
            Rectangle {
                anchors.centerIn: parent
                width: 40
                height: 40
                radius: Tokens.shape.full
                color: root.checked ? root.activeColor : Tokens.color.onSurface
                opacity: root.hovered ? Tokens.state.hover : 0

                Behavior on opacity {
                    animation: Tokens.motion.standard.fastEffects.numberAnimation.createObject(this)
                }
            }
        }

        StyledText {
            text: root.description
            Layout.alignment: Qt.AlignVCenter
            Layout.fillWidth: true
            wrapMode: Text.Wrap
            color: Tokens.color.onSurface
        }
    }
}