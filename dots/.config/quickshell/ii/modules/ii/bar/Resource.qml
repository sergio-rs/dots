import qs.modules.common
import qs.modules.common.widgets
import QtQuick
import QtQuick.Layouts

Item {
    id: root
    required property string iconName
    required property double percentage
    property int warningThreshold: 100
    property bool shown: true
    clip: true
    visible: width > 0 && height > 0
    // Grows while its row slides in, both from the moment it's shown: held at 0 until the slide had
    // ended, it showed nothing for the slide's 500 ms and only then grew.
    implicitWidth: root.shown ? resourceRowLayout.implicitWidth : 0
    implicitHeight: Appearance.sizes.barHeight
    property bool warning: percentage * 100 >= warningThreshold

    RowLayout {
        id: resourceRowLayout
        spacing: Appearance.sizes.iconTextSpacingCompact // Ring to its number, as a pill's icon
        x: shown ? 0 : -resourceRowLayout.width
        anchors {
            verticalCenter: parent.verticalCenter
        }

        ClippedFilledCircularProgress {
            id: resourceCircProg
            Layout.alignment: Qt.AlignVCenter
            value: percentage
            implicitSize: 20
            colPrimary: root.warning ? Tokens.color.error : Tokens.color.onSecondaryContainer
            accountForLightBleeding: !root.warning
            enableAnimation: false

            Item {
                anchors.centerIn: parent
                width: resourceCircProg.implicitSize
                height: resourceCircProg.implicitSize
                
                MaterialSymbol {
                    anchors.centerIn: parent
                    font.weight: Font.DemiBold
                    fill: 1
                    text: iconName
                    iconSize: Appearance.font.pixelSize.normal
                    color: Tokens.color.onSecondaryContainer
                }
            }
        }

        CounterText {
            id: percentageText
            Layout.alignment: Qt.AlignVCenter
            color: Tokens.color.onSurfaceVariant
            font.pixelSize: Appearance.font.pixelSize.small
            text: `${Math.round(percentage * 100).toString()}`
        }

        Behavior on x { // With the pill's width
            animation: Tokens.motion.resize.numberAnimation.createObject(this)
        }
    }

    MouseArea {
        id: mouseArea
        anchors.fill: parent
        hoverEnabled: true
        acceptedButtons: Qt.NoButton
        cursorShape: undefined // The pill's hand, not this MouseArea's arrow
        enabled: resourceRowLayout.x >= 0 && root.width > 0 && root.visible
    }

    Behavior on implicitWidth {
        animation: Tokens.motion.resize.numberAnimation.createObject(this)
    }
}
