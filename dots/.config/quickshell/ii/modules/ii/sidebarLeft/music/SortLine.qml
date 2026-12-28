import qs.modules.common
import qs.modules.common.widgets
import qs.modules.ii.bar
import qs.services
import QtQuick
import QtQuick.Layouts

// Over a list of songs, how many show and their order in words ("690 songs · Recently added, newest first", or "31 of 690 songs · …"
// once narrowed), its menu on the right (`orderRequested`: the tab opens ItemMenu there), and, away from a playlist's
// own order, a way back to it.
RowLayout {
    id: root
    required property SongSort sort
    property int shown
    property int total
    signal orderRequested(Item from)
    spacing: Appearance.sizes.sectionItemSpacing

    StyledText {
        Layout.fillWidth: true
        font.pixelSize: Appearance.font.pixelSize.smallie
        color: Tokens.color.subtext
        elide: Text.ElideRight
        text: (root.shown === root.total ? Music.songCount(root.total)
            : Translation.tr("%1 of %2").arg(root.shown).arg(Music.songCount(root.total))) + " · " + root.sort.words
    }
    PopupButton {
        visible: root.sort.own && root.sort.by !== "own"
        variant: "icon"
        symbol: "close"
        tint: Tokens.color.onSurfaceVariant
        tip: Translation.tr("Back to your order")
        onClicked: root.sort.reset()
    }
    PopupButton {
        id: orderButton
        objectName: "orderButton"
        variant: "icon"
        symbol: "swap_vert"
        tint: Tokens.color.onSurfaceVariant
        tip: Translation.tr("Order")
        onClicked: root.orderRequested(orderButton)
    }
}
