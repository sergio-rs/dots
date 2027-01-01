import QtQuick
import Quickshell
import Quickshell.Wayland

// The screen as it was when its window opened, for one that covers it. Quickshell's first copy of a screen waits for a
// window to draw, which may be this one: the window draws nothing until `ready`, or the copy would have it in it.
// A copy that doesn't come leaves the live screen behind the window (`copied` stays false), which still works.
ScreencopyView {
    id: root
    readonly property bool copied: root.hasContent && !root.late
    readonly property bool ready: root.copied || root.late
    property bool late: false

    live: false
    opacity: root.late ? 0 : 1 // Not hidden, as it may have the keys: a copy that comes now has the window in it

    Timer {
        interval: 500
        running: (root.QsWindow.window?.visible ?? false) && !root.ready
        onTriggered: root.late = true
    }
}
