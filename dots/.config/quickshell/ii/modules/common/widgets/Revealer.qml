import qs.modules.common
import QtQuick

/**
 * Recreation of GTK revealer. Expects one single child.
 */
Item {
    id: root
    property bool reveal
    clip: true

    implicitWidth: reveal ? childrenRect.width : 0
    implicitHeight: childrenRect.height
    visible: reveal || implicitWidth > 0

    Behavior on implicitWidth {
        animation: Tokens.motion.resize.numberAnimation.createObject(this)
    }
}
