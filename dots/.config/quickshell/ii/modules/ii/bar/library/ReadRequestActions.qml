import qs.modules.common
import qs.modules.common.widgets
import qs.services
import QtQuick
import QtQuick.Layouts

// What can be done about a book or manga asked for, on its row and on its page: Decline and Approve while it waits for a
// yes, Drop and Take it for the copy on show, Undo for the five seconds a no can be taken back, Search again for one not
// found. None while an answer of its own is on its way, so it isn't sent twice, and off while what it says may be old.
RowLayout {
    id: root
    required property var item // ReadRequests' row, or null
    property var copy: null // The copy a yes is for
    property bool several: false // It has others to choose from, on its page: no yes to one nobody picked
    readonly property bool free: root.item !== null && ReadRequests.inHand(root.item) === null
    readonly property bool held: root.item?.state === "held"
    readonly property bool shows: undoButton.visible || dropButton.visible || approveButton.visible || retryButton.visible
    spacing: Appearance.sizes.iconTextSpacingCompact

    PopupButton {
        id: undoButton
        objectName: "undo"
        visible: root.item !== null && ReadRequests.inHand(root.item)?.state === "undoing"
        label: Translation.tr("Undo")
        opens: false
        onClicked: ReadRequests.undo(root.item)
    }
    PopupButton {
        id: dropButton
        objectName: "decline"
        visible: root.free && (root.held || root.item?.state === "asked") && !root.several
        enabled: ReadRequests.current
        label: root.held ? Translation.tr("Drop") : Translation.tr("Decline")
        opens: false
        onClicked: ReadRequests.drop(root.item)
    }
    PopupButton {
        id: approveButton
        objectName: "approve"
        visible: root.free && (root.item?.state === "asked" || root.held && root.copy !== null) && !root.several
        enabled: ReadRequests.current
        label: root.held ? Translation.tr("Take it") : Translation.tr("Approve")
        variant: "filled"
        opens: false
        onClicked: ReadRequests.approve(root.item, root.copy)
    }
    PopupButton {
        id: retryButton
        objectName: "searchAgain"
        visible: root.free && root.item?.state === "notfound"
        enabled: ReadRequests.current
        label: Translation.tr("Search again")
        opens: false
        onClicked: ReadRequests.retry(root.item)
    }
}
