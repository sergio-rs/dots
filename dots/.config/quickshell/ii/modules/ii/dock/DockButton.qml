import qs.modules.common
import qs.modules.common.widgets
import QtQuick
import QtQuick.Layouts

// A button on the dock, M3's floating toolbar: the shared icon button at the toolbar's size, a round state layer
// that stays round while held. Its insets and height are the dock's.
PopupButton {
    variant: "icon"
    size: "toolbar"
    Layout.fillHeight: true
    Layout.topMargin: Appearance.sizes.elevationMargin - Appearance.sizes.hyprlandGapsOut
    implicitHeight: 50 + topInset + bottomInset // Its plate's 50 and the dock's insets: an app in the dock's list (a ListView) takes this as its height
    implicitWidth: height - topInset - bottomInset // Its round plate a circle, the insets being the dock's
}
