import qs.modules.ii.bar
import QtQuick

PopupFrame {
    id: root
    name: "bitwarden"
    style: PopupFrame.Card
    signal pinRequested()
    property real screenWidth: 1920
    property real screenHeight: 1080

    // Hover-opened, the keyboard is the popup's only while the pointer is on it: its field takes it then.
    onPopupHoveredChanged: if (root.popupHovered && !root.pinned) content.focusField()

    // A click on its widget: pinned with the search field ready, or closed.
    function toggleFocused() {
        root.togglePin();
        if (root.pinned)
            content.focusField();
    }

    function focusFirst() { // PopupFrame's
        content.focusField();
    }

    BitwardenContent {
        id: content
        anchors.centerIn: parent
        screenWidth: root.screenWidth
        screenHeight: root.screenHeight
        onCloseRequested: done => done ? root.forceClose() : root.back(true)
        onEngaged: root.pinRequested()
    }
}
