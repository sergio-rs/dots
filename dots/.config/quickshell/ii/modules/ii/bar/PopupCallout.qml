import QtQuick
import QtQuick.Layouts
import qs.modules.common
import qs.modules.common.widgets

// What a popup says in place of its data: not set up, can't reach it, nothing yet. One sentence, as a
// plain icon and text row; `busy` (nothing to show yet, on its way) turns the icon into the loading indicator.
// A question it asks takes its answers as children: PopupButtons, which sit on its right, after the text.
RowLayout {
    id: root
    property string icon: "info"
    property string text
    property bool error: false
    property bool busy: false
    readonly property int popupStyle: PopupStyle.of(root)
    readonly property bool compact: root.popupStyle === PopupFrame.Compact
    readonly property int beside: words.lineCount > 1 ? Qt.AlignTop : Qt.AlignVCenter // Of one line, level with it beside a taller button
    Layout.fillWidth: true
    spacing: root.compact ? Appearance.sizes.sectionSpacing : Appearance.sizes.iconTextSpacing
    LoadingIndicator {
        visible: root.busy
        Layout.alignment: root.beside
        implicitSize: Math.round(glyph.iconSize * 48 / 38) // The shape at the glyph's size: it fills 38/48 of its box
    }
    MaterialSymbol {
        id: glyph
        visible: !root.busy
        Layout.alignment: root.beside
        text: root.icon
        iconSize: root.compact ? Appearance.font.pixelSize.normal : Appearance.font.pixelSize.larger
        color: root.error ? Tokens.color.error : Tokens.color.onSurfaceVariant
    }
    StyledText {
        id: words
        Layout.fillWidth: true
        Layout.minimumWidth: 0
        Layout.preferredWidth: 0
        wrapMode: Text.Wrap
        text: root.text
        font.pixelSize: root.compact ? Appearance.font.pixelSize.smallie : Appearance.font.pixelSize.small
        color: root.error ? Tokens.color.error : Tokens.color.onSurfaceVariant
    }
}
