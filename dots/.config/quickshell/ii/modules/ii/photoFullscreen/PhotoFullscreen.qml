import qs
import qs.services
import QtQuick
import Quickshell
import Quickshell.Wayland
import Quickshell.Hyprland

// A photo of the Photos card or the left sidebar's Photos tab, or a task's picture, full screen (PhotoFullscreenContent),
// on the screen it was opened on, while Immich.full is set and as it goes.
Scope {
    id: root
    property var shown: null // Immich.full, kept while it closes
    Connections {
        target: Immich
        function onFullChanged() {
            if (Immich.full)
                root.shown = Immich.full;
        }
    }

    Loader {
        active: root.shown !== null
        sourceComponent: PanelWindow {
            id: window
            // In the bar's focus grab beside the card (pinned) or sidebar it was opened from: a click on it isn't a click
            // outside them, and the keyboard reaches it. A click outside closes it, and the card with it; the sidebar
            // stays (PhotosTab).
            readonly property bool focusable: true
            Component.onCompleted: GlobalFocusGrab.addDismissable(window)
            Component.onDestruction: GlobalFocusGrab.removeDismissable(window)
            Connections {
                target: GlobalFocusGrab
                function onDismissed() {
                    Immich.closeFull();
                }
            }
            screen: Quickshell.screens.find(screen => screen.name === root.shown?.from?.screen)
                ?? Quickshell.screens.find(screen => screen.name === Hyprland.focusedMonitor?.name) ?? null
            exclusionMode: ExclusionMode.Ignore
            WlrLayershell.namespace: "quickshell:photoFullscreen"
            WlrLayershell.layer: WlrLayer.Overlay
            WlrLayershell.keyboardFocus: WlrKeyboardFocus.Exclusive
            color: "transparent"
            anchors {
                top: true
                bottom: true
                left: true
                right: true
            }

            PhotoFullscreenContent {
                anchors.fill: parent
                opened: root.shown
                open: Immich.full !== null
                onClosed: root.shown = null
            }
        }
    }
}
