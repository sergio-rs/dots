import qs.services
import qs.modules.common
import QtQuick

Item {
    id: root

    property real implicitSize: 132
    implicitWidth: implicitSize
    implicitHeight: implicitSize

    readonly property int clockHour: DateTime.clock.hours % 12
    readonly property int clockMinute: DateTime.clock.minutes
    readonly property int clockSecond: DateTime.clock.seconds
    readonly property bool showSecondHand: Config.options.time.secondPrecision

    // Dial face
    Rectangle {
        anchors.fill: parent
        radius: width / 2
        color: Tokens.seeThrough.surfaceContainer
        border.width: 1
        border.color: Tokens.color.outlineVariant
    }

    // Hour marks, bigger at 12/3/6/9
    Repeater {
        model: 12
        delegate: Item {
            required property int index
            readonly property bool major: index % 3 === 0
            anchors.fill: parent
            rotation: index * 30

            Rectangle {
                anchors {
                    top: parent.top
                    horizontalCenter: parent.horizontalCenter
                    topMargin: Appearance.sizes.clockDialMarkInset
                }
                implicitWidth: parent.major ? 4 : 2
                implicitHeight: parent.major ? 10 : 6
                radius: width / 2
                color: parent.major ? Tokens.color.onSurfaceVariant : Tokens.stateLayer(Tokens.color.onSurface, Tokens.state.disabledContent)
            }
        }
    }

    component Hand: Item {
        id: hand
        required property real angle
        property real handLength: 40
        property real handWidth: 4
        property color color: Tokens.color.primary

        anchors.fill: parent
        rotation: -90 + hand.angle
        Behavior on rotation {
            RotationAnimation {
                direction: RotationAnimation.Clockwise
                duration: Tokens.motion.move.duration
                easing.type: Tokens.motion.move.type
                easing.bezierCurve: Tokens.motion.move.bezierCurve
            }
        }

        Rectangle {
            anchors.verticalCenter: parent.verticalCenter
            x: (parent.width - hand.handWidth) / 2
            width: hand.handLength
            height: hand.handWidth
            radius: height / 2
            color: hand.color
        }
    }

    // Hour hand
    Hand {
        angle: (360 / 12) * (root.clockHour + root.clockMinute / 60)
        handLength: 34
        handWidth: 6
        color: Tokens.color.primary
    }

    // Minute hand
    Hand {
        angle: (360 / 60) * root.clockMinute
        handLength: 50
        handWidth: 4
        color: Tokens.color.tertiary
    }

    // Second hand
    Hand {
        visible: root.showSecondHand
        angle: (360 / 60) * root.clockSecond
        handLength: 54
        handWidth: 1.6
        color: Tokens.color.secondary
    }

    // Center dot
    Rectangle {
        anchors.centerIn: parent
        implicitWidth: 7
        implicitHeight: implicitWidth
        radius: width / 2
        color: Tokens.color.primary
    }
}
