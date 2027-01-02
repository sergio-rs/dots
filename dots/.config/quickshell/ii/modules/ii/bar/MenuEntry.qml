import qs.modules.common.functions
import qs.modules.common
import qs.modules.common.widgets
import QtQuick
import QtQuick.Layouts
import Quickshell.Widgets

// M3's menu entry, ItemMenu's and the tray menu's: a glyph (or an app's own icon) in the icon slot, the text, a note,
// and a chevron for an entry that opens a submenu. Its text sits on the same edge with or without an icon, unless no
// entry of its menu has one and the menu drops the slot from them all.
RippleButton {
    id: root
    property string symbol
    property string image // An app's icon, in place of the glyph
    property bool iconSlot: true
    property string label
    property string note
    Accessible.name: StringUtils.spoken([root.label, root.note])
    property bool opensSubmenu: false
    Layout.fillWidth: true
    opacity: 1 // A menu on its way out is disabled, which would dim its entries mid-fade
    implicitHeight: Math.max(entryRow.implicitHeight, glyph.implicitHeight) + Appearance.sizes.settingsRowVerticalPadding * 2
    implicitWidth: entryRow.implicitWidth + Appearance.sizes.rowPadding * 2
    buttonRadius: Tokens.shape.medium
    background: StateSurface {
        radius: root.buttonRadius
        hovered: root.hovered
        pressed: root.down
    }

    contentItem: RowLayout {
        id: entryRow
        anchors.fill: parent
        anchors.leftMargin: Appearance.sizes.rowPadding
        anchors.rightMargin: Appearance.sizes.rowPadding
        spacing: Appearance.sizes.iconTextSpacing
        Item {
            visible: root.iconSlot
            Layout.preferredWidth: Appearance.sizes.rowIconSlot
            implicitHeight: glyph.implicitHeight
            MaterialSymbol {
                id: glyph
                anchors.fill: parent
                visible: root.image.length === 0 || picture.empty
                horizontalAlignment: Text.AlignHCenter
                text: root.symbol
                iconSize: Appearance.font.pixelSize.larger
                color: Tokens.color.onSurfaceVariant
            }
            FallbackIconImage { // An icon no theme has shows nothing, not Quickshell's placeholder
                id: picture
                anchors.centerIn: parent
                visible: root.image.length > 0
                preferred: root.image
                implicitSize: Appearance.font.pixelSize.larger
                mipmap: true
            }
        }
        StyledText {
            Layout.fillWidth: true
            elide: Text.ElideRight
            text: root.label
            font.pixelSize: Appearance.font.pixelSize.small
            color: Tokens.color.onSurface
        }
        StyledText {
            visible: root.note.length > 0
            text: root.note
            font.pixelSize: Appearance.font.pixelSize.smallie
            color: Tokens.color.subtext
        }
        MaterialSymbol {
            visible: root.opensSubmenu
            text: "chevron_right"
            iconSize: Appearance.font.pixelSize.larger
            color: Tokens.color.subtext
        }
    }
}
