import qs.services
import qs.modules.common
import qs.modules.ii.bar
import QtQuick
import QtQuick.Layouts

// Why what the library's requests service says may be old, wherever it shows: it can't be asked, or it says itself that it
// hasn't looked at the library for longer than it should. What it last said stays, and so does the rest of the tab and
// card, which is Kavita's.
ColumnLayout {
    id: root
    readonly property var popupRowInset: root.parent?.popupRowInset
    readonly property bool popupRowsHaveMarks: true
    readonly property bool popupRowsPosterSlot: !!root.parent?.popupRowsPosterSlot
    readonly property bool popupRowsSegmented: !!root.parent?.popupRowsSegmented
    readonly property Item popupFirstSegment: root.parent?.popupFirstSegment ?? null
    readonly property Item popupLastSegment: root.parent?.popupLastSegment ?? null
    readonly property var popupOwnSegments: root.children.filter(item => item.visible && item.popupSegment === true)
    readonly property bool hasMark: root.visible
    readonly property bool failed: ReadRequests.load.errorKind.length > 0
    visible: ReadRequests.doubtful
    Layout.fillWidth: true
    spacing: root.popupRowsSegmented ? Tokens.space.connectedGap : 0

    SourceProblem {
        objectName: "requestsProblem"
        visible: root.failed
        app: ReadRequestWords.service
        kind: ReadRequests.load.errorKind
        refused: Translation.tr("The library's requests aren't open to this computer")
        reason: ReadRequests.load.reason
        retry: () => ReadRequests.refresh()
        retrying: ReadRequests.load.retrying || ReadRequests.load.refreshing
    }
    PopupRow {
        objectName: "requestsLate"
        visible: ReadRequests.late
        icon: "schedule"
        iconColor: Tokens.color.warning
        label: ReadRequestWords.late()
        labelLines: 3
    }
}
