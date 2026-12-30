import qs.modules.common
import qs.modules.ii.bar
import QtQuick

// A GroupedList's delegate: the heading of a group, or one of its rows (`row`, a PopupRow told its `item`), built in its
// turn with its ends its group's (MediaPageRow).
MediaPageRow {
    id: root
    required property var modelData
    // The row's; a heading keeps the last one it was told, if any: the list can tell a row another entry than its own, and
    // the row it had still reads its item until it is deleted, a little later
    property var item: null
    function take() {
        if (root.modelData.item !== null)
            root.item = root.modelData.item;
    }
    onModelDataChanged: root.take()
    Component.onCompleted: root.take()
    readonly property bool heads: root.modelData.item === null
    property Component row
    first: root.modelData.first === true
    last: root.modelData.last === true
    atOnce: root.heads
    sourceComponent: root.heads ? heading : root.row

    Component {
        id: heading
        Item {
            // A block's gap from the group over it, the list's own spacing in it
            readonly property real above: root.modelData.under ? Appearance.sizes.panelBlockSpacing - Tokens.space.connectedGap : 0
            implicitHeight: above + words.implicitHeight + Appearance.sizes.groupHeadingGap - Tokens.space.connectedGap
            PopupHeading {
                id: words
                objectName: "groupHeading"
                x: Appearance.sizes.groupHeadingInset
                y: parent.above
                width: parent.width - 2 * x
                label: root.modelData.label ?? ""
                note: root.modelData.note ?? ""
            }
        }
    }
}
