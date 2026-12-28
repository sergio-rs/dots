pragma ComponentBehavior: Bound
import QtQuick
import QtQuick.Layouts
import qs.services
import qs.modules.common
import qs.modules.common.widgets

// What a section shows of its source's state (a LoadState) where it has no rows of its own to show, first in its
// PopupSection, the section's rows after it:
//   loading, nothing held   `room` placeholder rows, the first busy: the rows to come, at their height
//   ready, nothing in it    one muted row, `emptyText`
//   error, nothing held     a PopupCallout, `errorText`, in the error colour unless it isn't set up; with `retry` given,
//                           what asks its source again, Try again beside it, but where only setting it up helps
//   stale, an answer held   nothing here: the section's rows stay, and its heading's note says from when (`note`)
//   refreshing              nothing: the rows stay as they are
// Its rows are the section's own (PopupRow), so `room` of them are as tall as `room` real ones (`twoLine` for rows
// with a subtitle); it hands the section's insets and group ends on to them, as HomeRowGroup does.
ColumnLayout {
    id: root
    required property LoadState source
    property int room: 1 // The rows the first answer will bring, when their number is known or capped
    property int count: root.source.value?.length ?? 0 // What is held to show
    property bool twoLine: false
    property string loadingText: Translation.tr("Loading…")
    property string emptyIcon: "check"
    property string emptyText
    property string errorIcon: "error"
    property string errorText: root.source.error
    property var retry: null
    property bool retrying: root.source.retrying

    readonly property bool loading: root.source.status === "loading"
    readonly property bool empty: root.source.has && root.count === 0
    readonly property bool failed: root.source.status === "error" && !root.source.has
    // The heading's note while what shows is older than the last try: its time as the clock shows the time, with
    // the day once it isn't today's. The short one is what the section shows where the whole one has no room
    // beside its label.
    readonly property string staleTime: root.source.stale ? DateTime.momentWords(new Date(root.source.updatedAt), DateTime.clock.date) : ""
    readonly property string popupStateNoteShort: root.source.stale ? Translation.tr("As of %1").arg(root.staleTime) : ""
    readonly property string popupStateNote: root.source.stale && root.source.error.length > 0
        ? Translation.tr("Couldn't refresh · from %1").arg(root.staleTime) : root.popupStateNoteShort

    visible: root.loading || root.empty || root.failed
    Layout.fillWidth: true
    spacing: root.popupRowsSegmented ? Tokens.space.connectedGap : 0
    readonly property var popupRowInset: root.parent?.popupRowInset
    readonly property real popupRowOutdent: root.parent?.popupRowOutdent ?? 0
    readonly property bool popupRowsHaveMarks: true // Its first row's indicator, so the rows under it keep one column
    readonly property bool popupRowsShowIconsInCompact: !!root.parent?.popupRowsShowIconsInCompact
    readonly property bool popupRowsPosterSlot: !!root.parent?.popupRowsPosterSlot
    readonly property bool popupRowsSegmented: !!root.parent?.popupRowsSegmented
    readonly property Item popupFirstSegment: root.parent?.popupFirstSegment ?? null
    readonly property Item popupLastSegment: root.parent?.popupLastSegment ?? null
    readonly property var popupOwnSegments: root.children.filter(item => item.visible && item.popupSegment === true)

    Repeater {
        model: root.loading ? root.room : root.empty ? 1 : 0
        delegate: PopupRow {
            required property int index
            muted: true
            busy: root.loading && index === 0
            icon: root.empty ? root.emptyIcon : ""
            label: root.empty ? root.emptyText : index === 0 ? root.loadingText : ""
            subtitle: root.twoLine ? " " : ""
        }
    }
    PopupCallout {
        visible: root.failed
        error: root.source.errorKind !== "not_configured" // Not set up is setup, not a failure: no colour
        icon: root.errorIcon
        text: root.errorText
        PopupButton {
            objectName: "tryAgain"
            visible: root.retry !== null && root.source.errorKind !== "not_configured"
            symbol: "refresh"
            label: Translation.tr("Try again")
            opens: false
            busy: root.retrying
            onClicked: root.retry()
        }
    }
}
