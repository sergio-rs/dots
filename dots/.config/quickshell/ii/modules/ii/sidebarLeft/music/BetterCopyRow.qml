import qs.modules.common
import qs.modules.common.widgets
import qs.modules.ii.bar
import qs.modules.ii.bar.library
import qs.services
import QtQuick
import QtQuick.Layouts

// A song a better copy is looked for, on the Requests page: its cover, its name, how it stands or what came of a press, the
// format of the one there is, and what the service takes for it (`can`): look again, or look no more, with Undo for the five
// seconds that can be taken back. Nothing to press while a press of its own waits, and off while what it says may be old.
PopupRow {
    id: root
    required property var song // MusicRequests' row
    readonly property string answer: MusicRequestWords.answer(root.song)
    objectName: "song"
    label: MusicRequestWords.name(root.song)
    subtitle: RequestWords.joined([root.answer || MusicRequestWords.standing(root.song), root.song.title ? root.song.artist : ""]) // The artist last: a long one is cut, not how it stands
    subtitleLines: 3
    tag: root.song.format
    trailing: RowLayout {
        spacing: Appearance.sizes.iconTextSpacingCompact
        PopupButton {
            objectName: "undo"
            visible: MusicRequests.inHand(root.song)?.state === "undoing"
            label: Translation.tr("Undo")
            opens: false
            onClicked: MusicRequests.undo(root.song)
        }
        PopupButton {
            objectName: "searchNow"
            visible: MusicRequests.offers(root.song, "search")
            enabled: MusicRequests.current
            variant: "icon"
            symbol: "search"
            tint: Tokens.color.onSurfaceVariant
            tip: Translation.tr("Search now")
            onClicked: MusicRequests.press(root.song, "search")
        }
        PopupButton {
            objectName: "forget"
            visible: MusicRequests.offers(root.song, "forget")
            enabled: MusicRequests.current
            variant: "icon"
            symbol: "close"
            tint: Tokens.color.onSurfaceVariant
            tip: Translation.tr("Stop looking for a better copy")
            onClicked: MusicRequests.press(root.song, "forget")
        }
    }
}
