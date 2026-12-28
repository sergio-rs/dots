import QtQuick
import QtQuick.Layouts
import qs.modules.common
import qs.modules.common.widgets

// What a popup says in place of its data: not set up, can't reach it, nothing yet. One sentence, as a
// plain icon and text row; `busy` (nothing to show yet, on its way) turns the icon into the loading indicator.
// A question it asks takes its answers as children: PopupButtons, which sit on its right, after the text, or under it
// where they would squeeze it.
RowLayout {
    id: root
    property string icon: "info"
    property string text
    property bool error: false
    property bool busy: false
    readonly property int popupStyle: PopupStyle.of(root)
    readonly property bool compact: root.popupStyle === PopupFrame.Compact
    default property alias answers: buttons.data
    readonly property real textRoom: root.width - glyph.implicitWidth - root.spacing
    readonly property real roomBeside: root.textRoom - root.spacing - buttons.implicitWidth
    readonly property bool under: buttons.implicitWidth > 0 && words.implicitWidth > root.roomBeside && root.roomBeside < 2 * buttons.implicitWidth
    readonly property int beside: root.under || words.lineCount > 1 ? Qt.AlignTop : Qt.AlignVCenter // Of one line, level with it beside a taller button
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
    GridLayout {
        columns: root.under ? 1 : 2
        columnSpacing: 0
        rowSpacing: 0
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
        RowLayout {
            id: buttons
            spacing: root.spacing
            Layout.fillWidth: false // A layout fills by default, half the text's room with no button in it
            Layout.leftMargin: implicitWidth > 0 && !root.under ? root.spacing : 0
            Layout.topMargin: root.under ? root.spacing : 0
        }
    }
}
