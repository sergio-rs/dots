import QtQuick
import Quickshell
import qs.modules.common
import qs.modules.common.functions
import qs.modules.common.widgets

StyledText {
    text: "Dialog Title"
    color: Tokens.color.onSurface
    wrapMode: Text.Wrap
    axes: Appearance.font.variableAxes.title
    font {
        family: Appearance.font.family.title
        pixelSize: Appearance.font.pixelSize.larger // The Pixel's dialog title, about 18 sp
    }
}
