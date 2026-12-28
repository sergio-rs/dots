import QtQuick
import QtQuick.Layouts

// A PopupRow a Loader builds in a PopupSection (a long list's later page, built over the frames after it). The row's
// parent is then the Loader, so the Loader hands the section's insets and group on, and stands in its layout where
// the row would: reaching past the content edge as the section's own rows do.
Loader {
    id: root
    readonly property var popupRowInset: root.parent?.popupRowInset
    readonly property bool popupRowsHaveMarks: !!root.parent?.popupRowsHaveMarks
    readonly property bool popupRowsShowIconsInCompact: !!root.parent?.popupRowsShowIconsInCompact
    readonly property bool popupRowsPosterSlot: !!root.parent?.popupRowsPosterSlot
    readonly property bool popupRowsSegmented: !!root.parent?.popupRowsSegmented
    readonly property Item popupFirstSegment: root.parent?.popupFirstSegment ?? null
    readonly property Item popupLastSegment: root.parent?.popupLastSegment ?? null
    readonly property var popupOwnSegments: root.item ? root.item.popupOwnSegments ?? [root.item] : [] // A group's own, as it gives them
    readonly property bool hasMark: root.item?.hasMark === true // What the section reads off its own rows
    readonly property bool tappable: root.item?.tappable === true
    Layout.fillWidth: true
    Layout.leftMargin: -(root.parent?.popupRowOutdent ?? 0)
    Layout.rightMargin: -(root.parent?.popupRowOutdent ?? 0)
}
