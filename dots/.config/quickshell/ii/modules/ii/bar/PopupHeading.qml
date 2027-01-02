import QtQuick
import QtQuick.Layouts
import qs.modules.common
import qs.modules.common.widgets

// A section's heading, the one look every popup and sidebar tab gives it: its label on the left, a count or a
// note on the right (PopupSection's, Music's search), or right after the label (`noteBeside`) where a control has the right.
RowLayout {
    id: root
    property string label
    readonly property string spokenAs: root.label // Its buttons say it after their own name (PopupButton)
    property string note
    property bool noteBeside: false
    property alias noteOpacity: noteText.opacity // A note coming after its label (a page's count, PopupPages)
    default property alias trailing: trailingRow.data // A control of the section's, after the note (a fold's chevron)
    // What a note has beside the whole label, for a section that fits one in (PopupSection's state note)
    readonly property real noteRoom: root.width - labelText.implicitWidth - root.spacing
        - (trailingRow.visible ? trailingRow.implicitWidth + root.spacing : 0)
    readonly property real labelWidth: labelText.implicitWidth + (trailingRow.visible ? trailingRow.implicitWidth + root.spacing : 0)
    readonly property alias noteFont: noteText.font
    spacing: Appearance.sizes.sectionSpacing
    StyledText {
        id: labelText
        Layout.fillWidth: !root.noteBeside
        horizontalAlignment: Text.AlignLeft
        elide: Text.ElideRight // Not over its note
        text: root.label
        font.pixelSize: Appearance.font.pixelSize.small
        font.weight: Font.Medium
        color: Tokens.color.onSurfaceVariant
    }
    StyledText {
        id: noteText
        visible: root.note.length > 0
        text: root.note
        font.pixelSize: Appearance.font.pixelSize.smallie
        color: Tokens.color.subtext
    }
    Item {
        visible: root.noteBeside
        Layout.fillWidth: true
    }
    RowLayout {
        id: trailingRow
        visible: trailingRow.children.length > 0
        spacing: 0
    }
}
