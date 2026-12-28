import qs.modules.common
import QtQuick

// The mouse's back and forward buttons over a whole panel, its buttons, lists and fields included: they move along the
// panel's pages (PageTrail) and never reach what is under them.
MouseArea {
    id: root
    required property PageTrail trail
    anchors.fill: parent
    z: 999 // Over all but a PointerWatch, which sees every press
    cursorShape: undefined // Unset, so the cursor is that of what's under it
    acceptedButtons: Qt.BackButton | Qt.ForwardButton
    onClicked: event => event.button === Qt.BackButton ? root.trail.back() : root.trail.forward()
}
