import qs.modules.common
import QtQuick
import QtQuick.Layouts

// M3's vertical divider between the dock's groups, an icon high and on the plate's middle, which sits the elevation
// margin's difference lower in the dock's row
Rectangle {
    Layout.alignment: Qt.AlignVCenter
    Layout.topMargin: Appearance.sizes.elevationMargin - Appearance.sizes.hyprlandGapsOut
    implicitWidth: 1
    implicitHeight: Appearance.sizes.rowIconSlot
    color: Tokens.color.outlineVariant
}
