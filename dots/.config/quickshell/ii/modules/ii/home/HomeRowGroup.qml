import qs.modules.common
import QtQuick
import QtQuick.Layouts

// One entity drawn as several segments of its section's group, connectedGap apart (a vacuum's state and its buttons,
// the day's amount and its meals): it hands its section's insets and group ends on to them, and gives the section
// the ones that show (popupOwnSegments), as PopupStateRows does.
ColumnLayout {
    id: root
    Layout.fillWidth: true
    spacing: Tokens.space.connectedGap
    readonly property var popupRowInset: root.parent?.popupRowInset
    readonly property real popupRowOutdent: root.parent?.popupRowOutdent ?? 0
    readonly property bool popupRowsHaveMarks: !!root.parent?.popupRowsHaveMarks
    readonly property bool popupRowsShowIconsInCompact: !!root.parent?.popupRowsShowIconsInCompact
    readonly property bool popupRowsSegmented: !!root.parent?.popupRowsSegmented
    readonly property Item popupFirstSegment: root.parent?.popupFirstSegment ?? null
    readonly property Item popupLastSegment: root.parent?.popupLastSegment ?? null
    readonly property var popupOwnSegments: root.children.filter(item => item.visible && item.popupSegment === true)
}
