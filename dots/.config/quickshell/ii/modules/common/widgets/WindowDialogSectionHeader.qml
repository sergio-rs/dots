import QtQuick
import Quickshell
import qs.modules.common
import qs.modules.common.functions
import qs.modules.common.widgets

StyledText {
    text: "Section"
    axes: Appearance.font.variableAxes.title
    font {
        family: Appearance.font.family.title
        pixelSize: Appearance.font.pixelSize.large
    }
}
