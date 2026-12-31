import qs.modules.common
import qs.modules.common.widgets
import qs.services
import QtQuick.Layouts

// What the music's requests service takes for a song or a playlist (`can`): look again, and look or follow no more, with Undo
// for the five seconds that can be taken back. Nothing to press while a press of its own waits, and off while what the
// service said may be old.
RowLayout {
    id: root
    required property var thing // A song of the better copies, a playlist followed or a song it lacks
    readonly property string leaves: ["forget", "unfollow"].find(act => MusicRequests.offers(root.thing, act)) ?? ""
    spacing: Appearance.sizes.iconTextSpacingCompact
    PopupButton {
        objectName: "undo"
        visible: MusicRequests.inHand(root.thing)?.state === "undoing"
        label: Translation.tr("Undo")
        opens: false
        onClicked: MusicRequests.undo(root.thing)
    }
    PopupButton {
        objectName: "searchNow"
        visible: MusicRequests.offers(root.thing, "search")
        enabled: MusicRequests.current
        variant: "icon"
        symbol: "search"
        tint: Tokens.color.onSurfaceVariant
        tip: Translation.tr("Search now")
        onClicked: MusicRequests.press(root.thing, "search")
    }
    PopupButton {
        objectName: "leave"
        visible: root.leaves.length > 0
        enabled: MusicRequests.current
        variant: "icon"
        symbol: "close"
        tint: Tokens.color.onSurfaceVariant
        tip: root.leaves === "unfollow" ? Translation.tr("Stop following: no new songs, and it stays in Navidrome") : Translation.tr("Stop looking for a better copy")
        onClicked: MusicRequests.press(root.thing, root.leaves)
    }
}
