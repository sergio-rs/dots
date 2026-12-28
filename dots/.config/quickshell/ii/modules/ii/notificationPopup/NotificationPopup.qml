import qs
import qs.modules.common
import qs.modules.common.widgets
import qs.services
import QtQuick
import QtQuick.Controls
import Quickshell
import Quickshell.Wayland
import Quickshell.Hyprland

Scope {
    id: notificationPopup

    PanelWindow {
        id: root
        // Up from the first toast until the last has slid out, or the screen locks: hidden, the list draws no exit to wait for
        property bool shown: false
        readonly property bool holdsToasts: Notifications.popupList.length > 0
        function settle() {
            if (root.holdsToasts)
                root.shown = true;
            else if (listview.drawn === 0 || !root.visible)
                root.shown = false;
        }
        onHoldsToastsChanged: root.settle()
        onVisibleChanged: root.settle()
        visible: root.shown && !GlobalStates.screenLocked
        screen: Quickshell.screens.find(s => Config.options.notifications.forceMonitor.enable ? s.name === Config.options.notifications.forceMonitor.name : s.name === Hyprland.focusedMonitor?.name) ?? null

        WlrLayershell.namespace: "quickshell:notificationPopup"
        WlrLayershell.layer: WlrLayer.Overlay
        exclusiveZone: 0

        anchors {
            top: true
            right: true
            bottom: true
        }

        mask: Region {
            item: root.holdsToasts ? listview.contentItem : null // The last one leaving, a click goes to what is behind it
        }

        color: "transparent"
        implicitWidth: Appearance.sizes.notificationPopupWidth

        NotificationListView {
            id: listview
            anchors {
                top: parent.top
                bottom: parent.bottom
                right: parent.right
                rightMargin: Appearance.sizes.notificationPopupMargin
                topMargin: Appearance.sizes.notificationPopupMargin
            }
            implicitWidth: parent.width - Appearance.sizes.elevationMargin * 2
            popup: true
            onDrawnChanged: root.settle()

            // One hover for the whole column: a card's own buttons, the gaps between cards and a card moving under
            // the pointer as another comes in are all still on it
            HoverHandler {
                id: popupHover
            }
        }

        Binding {
            target: Notifications
            property: "popupHovered"
            value: popupHover.hovered && root.visible
        }
    }
}
