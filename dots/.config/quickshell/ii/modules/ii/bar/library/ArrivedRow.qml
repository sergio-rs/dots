import qs.services
import qs.modules.ii.bar
import QtQuick

// A series or book that arrived in the library, on the Requests page and in the Reading card: its cover as Kavita's list has
// it, its name, the newest volume or who wrote it, and the day. A tap opens its page (ReadingBookPage).
PopupRow {
    id: root
    required property var modelData // ReadRequests' arrived
    readonly property string cover: Library.seriesById.get(root.modelData.seriesId)?.cover ?? ""
    objectName: "arrived"
    posterSlot: true
    poster: root.cover.length === 0 || root.cover.includes("://") ? root.cover : "file://" + root.cover // The demo's have it
    icon: root.modelData.kind === "manga" ? "auto_stories" : "book"
    label: root.modelData.title
    subtitle: ReadRequestWords.newest(root.modelData)
    tappable: true
}
