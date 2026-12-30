import qs.services
import qs.modules.ii.bar
import QtQuick

// A book or manga asked for, on the Requests page and in the Reading card: its cover, its name, how it stands or what came
// of an answer in up to three lines, and what can be done about it. A tap opens its page (ReadingRequestPage).
PopupRow {
    id: root
    required property var modelData // ReadRequests' row
    readonly property string answer: ReadRequestWords.answer(root.modelData)
    objectName: "request"
    posterSlot: true
    poster: root.modelData.cover.length === 0 ? "" : root.modelData.cover.includes("://") ? root.modelData.cover : "file://" + root.modelData.cover
    icon: root.modelData.kind === "manga" ? "auto_stories" : "book"
    label: ReadRequestWords.title(root.modelData)
    subtitle: root.answer || RequestWords.joined([ReadRequestWords.standing(root.modelData), root.modelData.state === "asked" || root.modelData.state === "held" ? "" : ReadRequestWords.who(root.modelData)])
    subtitleLines: 3
    tappable: ReadRequests.find(root.modelData.key) !== null // One just asked for has no page yet
    showChevron: root.tappable && !actions.shows
    trailing: ReadRequestActions {
        id: actions
        item: root.modelData
        copy: ReadRequests.copyOf(root.modelData)
        several: ReadRequests.takeable(root.modelData).length > 1
    }
}
