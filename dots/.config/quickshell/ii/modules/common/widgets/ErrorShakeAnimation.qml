pragma ComponentBehavior: Bound
import QtQuick
import qs.modules.common
import QtQuick.Layouts

SequentialAnimation {
    id: root

    required property Item target
    property real unit: 1 // How much larger its target is drawn
    property real distance: 30 * root.unit

    NumberAnimation { target: root.target; property: "Layout.leftMargin"; to: -root.distance; duration: Tokens.motion.shake.duration; easing.type: Tokens.motion.shake.type; easing.bezierCurve: Tokens.motion.shake.bezierCurve }
    NumberAnimation { target: root.target; property: "Layout.leftMargin"; to: root.distance; duration: Tokens.motion.shake.duration; easing.type: Tokens.motion.shake.type; easing.bezierCurve: Tokens.motion.shake.bezierCurve }
    NumberAnimation { target: root.target; property: "Layout.leftMargin"; to: -root.distance / 2; duration: Tokens.motion.shake.duration; easing.type: Tokens.motion.shake.type; easing.bezierCurve: Tokens.motion.shake.bezierCurve }
    NumberAnimation { target: root.target; property: "Layout.leftMargin"; to: root.distance / 2; duration: Tokens.motion.shake.duration; easing.type: Tokens.motion.shake.type; easing.bezierCurve: Tokens.motion.shake.bezierCurve }
    NumberAnimation { target: root.target; property: "Layout.leftMargin"; to: 0; duration: Tokens.motion.shake.duration; easing.type: Tokens.motion.shake.type; easing.bezierCurve: Tokens.motion.shake.bezierCurve }
}
