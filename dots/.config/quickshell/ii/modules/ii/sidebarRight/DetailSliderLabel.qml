import qs.modules.common
import qs.modules.common.widgets
import QtQuick
import QtQuick.Layouts

// A slider's name over it in a DetailCard, its value at the other end, as a Pixel settings slider's title and
// reading: a row's 16 px title and its 14 px second line.
RowLayout {
    id: root
    property string label
    property string value
    Layout.fillWidth: true
    spacing: Appearance.sizes.groupRowIconGap
    StyledText {
        Layout.fillWidth: true
        elide: Text.ElideRight
        text: root.label
        font.pixelSize: Appearance.font.pixelSize.normal
        color: Tokens.color.onSurface
    }
    StyledText {
        text: root.value
        font.pixelSize: Appearance.font.pixelSize.summary
        color: Tokens.color.subtext
    }
}
