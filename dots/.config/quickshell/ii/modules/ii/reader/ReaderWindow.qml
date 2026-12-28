import qs.services
import qs.modules.common
import QtQuick
import QtQuick.Layouts
import Quickshell

// The reader out of the sidebar in a window, which Hyprland tiles, moves and makes full screen as any other: two pages
// side by side where they fit, on black, with its controls in a bar that comes with the pointer and goes as it rests.
Scope {
    Loader {
        active: Reader.open && Reader.windowed
        sourceComponent: FloatingWindow {
            id: window
            title: Reader.windowTitle
            color: view.showing || Reader.volume.status !== "error" && !Reader.ended ? Tokens.color.scrim : Tokens.color.surface
            implicitWidth: 1600
            implicitHeight: 1100
            Component.onCompleted: DemoProbe.add("reader", window) // On a fixture only
            onVisibleChanged: if (!window.visible && Reader.windowed) Reader.close() // Closed by Hyprland, not taken back to the sidebar
            ReaderWindowContent {
                id: view
                anchors.fill: parent
            }
        }
    }
}
