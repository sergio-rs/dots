import qs.services
import qs.modules.common
import qs.modules.common.widgets
import qs.modules.ii.bar
import QtQuick
import QtQuick.Layouts

// A film or series asked for, on the Requests page: its cover, its name, how it stands in up to three lines, and what can be
// done about it: Approve and Decline while it waits for a yes, Search now while something of it is missing. A tap opens
// its page.
PopupRow {
    id: root
    required property var modelData // WatchRequests' item
    readonly property string standing: WatchRequests.standing(root.modelData)
    readonly property var look: WatchRequests.looks[root.modelData.key] ?? null
    objectName: "request"
    posterSlot: true
    poster: root.modelData.cover.length === 0 ? "" : root.modelData.cover.includes("://") ? root.modelData.cover : "file://" + root.modelData.cover
    icon: root.modelData.kind === "tv" ? "tv" : "movie"
    progress: root.modelData.cover.length === 0 ? 0 // Its bar is the cover's
        : root.modelData.download?.progress ?? (root.modelData.here < root.modelData.total ? root.modelData.here / root.modelData.total : 0)
    label: RequestWords.title(root.modelData)
    subtitle: root.look?.state === "failed" ? Translation.tr("Couldn't look: %1").arg(Translation.said(root.look.error))
        : root.look?.state === "looking" ? Translation.tr("Looking for what's missing…")
        : root.standing === "pending" ? RequestWords.standing(root.modelData)
        : RequestWords.joined([RequestWords.seasons(root.modelData.seasons), RequestWords.standing(root.modelData)])
    subtitleLines: 3
    tappable: true
    showChevron: !answers.visible && !lookAgain.visible
    trailing: RowLayout {
        spacing: Appearance.sizes.iconTextSpacingCompact
        RowLayout {
            id: answers
            visible: root.standing === "pending"
            spacing: Appearance.sizes.iconTextSpacingCompact
            PopupButton {
                objectName: "decline"
                label: Translation.tr("Decline")
                opens: false
                onClicked: WatchRequests.answer("decline", root.modelData.request)
            }
            PopupButton {
                objectName: "approve"
                label: Translation.tr("Approve")
                variant: "filled"
                opens: false
                onClicked: WatchRequests.answer("approve", root.modelData.request)
            }
        }
        PopupButton {
            id: lookAgain
            objectName: "searchNow"
            visible: WatchRequests.canLook(root.modelData)
            label: Translation.tr("Search now")
            opens: false
            busy: WatchRequests.looking(root.modelData)
            enabled: !lookAgain.busy && !WatchRequests.lookingWithin(root.modelData)
            onClicked: WatchRequests.look(root.modelData)
        }
    }
}
