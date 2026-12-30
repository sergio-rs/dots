import qs.modules.common
import qs.modules.ii.bar
import QtQuick

// A GroupedList's delegate: the heading of a group, or one of its rows (`row`, a PopupRow told its `item`), built in its
// turn with its ends its group's (MediaPageRow).
MediaPageRow {
    id: root
    required property var modelData
    readonly property var item: root.modelData.item
    readonly property bool heads: root.item === null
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
