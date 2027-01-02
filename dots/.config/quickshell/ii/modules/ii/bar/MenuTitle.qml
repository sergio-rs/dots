import qs.modules.common
import qs.modules.common.widgets
import QtQuick
import QtQuick.Layouts

// What a menu acts on, over its entries (ItemMenu's, the tray menu's), on the edge of their text
StyledText {
    id: root
    property bool iconSlot: true // As its entries' (MenuEntry)
    property real widthLimit: Infinity // The entries' column may not pass it
    readonly property real textEdge: Appearance.sizes.rowPadding + (root.iconSlot ? Appearance.sizes.rowIconSlot + Appearance.sizes.iconTextSpacing : 0)
    visible: root.text.length > 0
    Layout.fillWidth: true
    Layout.maximumWidth: Math.min(Appearance.sizes.popupColumnWidth, root.widthLimit) - root.textEdge - Appearance.sizes.rowPadding
    Layout.leftMargin: root.textEdge
    Layout.rightMargin: Appearance.sizes.rowPadding
    Layout.topMargin: Appearance.sizes.iconTextSpacing
    Layout.bottomMargin: Appearance.sizes.iconTextSpacingCompact
    elide: Text.ElideRight
    font.pixelSize: Appearance.font.pixelSize.smallie
    color: Tokens.color.subtext
}
