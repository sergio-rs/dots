import qs.modules.common
import qs.modules.common.widgets
import QtQuick

// A row of a long list (a MediaPageList, an album, a playlist): its PopupRow (the Loader's component), the first ones
// there as the page's answer comes and the rest built over the frames after it, rather than all of the view's in that
// one, which held the UI thread for 40 ms and more. Until then it is a plain row at the real height, its ends the
// group's, as a row on its way is.
TurnLoader {
    id: root
    required property int index
    property bool twoLine: false // Its row has a subtitle
    property bool first: root.index === 0 // Its group's ends: a list of several groups says them itself
    property bool last: root.index === (ListView.view?.count ?? 0) - 1
    readonly property bool popupRowsSegmented: true // What a section hands its rows
    readonly property real popupRowInset: Appearance.sizes.groupRowSidePadding
    readonly property Item popupFirstSegment: root.first ? root.item : null
    readonly property Item popupLastSegment: root.last ? root.item : null
    width: ListView.view?.width ?? 0
    height: root.item?.implicitHeight ?? (root.twoLine ? Appearance.sizes.listRowTwoLineHeight : Appearance.sizes.listRowHeight)

    Rectangle {
        objectName: "waitingRow"
        anchors.fill: parent
        visible: root.status !== Loader.Ready
        topLeftRadius: root.first ? Tokens.shape.largeIncreased : Tokens.shape.extraSmall
        topRightRadius: topLeftRadius
        bottomLeftRadius: root.last ? Tokens.shape.largeIncreased : Tokens.shape.extraSmall
        bottomRightRadius: bottomLeftRadius
        color: Tokens.color.surfaceContainerHigh
    }
}
