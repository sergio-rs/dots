import QtQuick
import QtQuick.Layouts
import qs.modules.common
import qs.modules.common.widgets

// A status or tag as plain text in its colour (error, warning or muted): no pill, no outline.
StyledText {
    id: root
    property color tint: Tokens.color.onSurfaceVariant
    property bool dot: true
    property bool outline: false
    font.pixelSize: Appearance.font.pixelSize.smallie
    font.weight: Font.DemiBold
    color: root.tint
}
