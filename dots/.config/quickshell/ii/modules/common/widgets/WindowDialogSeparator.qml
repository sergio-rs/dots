import QtQuick
import QtQuick.Layouts
import Quickshell
import qs.modules.common
import qs.modules.common.functions
import qs.modules.common.widgets

Rectangle {
    implicitHeight: 1
    color: Tokens.color.outlineVariant // M3's divider
    Layout.fillWidth: true
    Layout.leftMargin: -Appearance.sizes.dialogPadding // Edge to edge
    Layout.rightMargin: -Appearance.sizes.dialogPadding
    Layout.topMargin: -Appearance.sizes.dialogSpacing / 2 // Halfway into the gaps either side
    Layout.bottomMargin: -Appearance.sizes.dialogSpacing / 2
}
