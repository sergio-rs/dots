import QtQuick
import Quickshell
import Quickshell.Wayland
import qs

// What the lock leaves over the desktop as it opens, and fades out: a still of it, as the session lock's own surfaces are
// gone at once. It's there under the lock beforehand, and takes no pointer and no key.
PanelWindow {
    id: root
    required property url still
    required property real shown
    required property var said // What the still says under the clock (LockGlance)
    // The same of the still on the screen, null until this very one is loaded and a frame with it is out. A frame goes through
    // three steps (the Connections below), and the last one's end can come once this one's has begun: each step
    // passes on what the one before it had.
    property var drawn: null
    property var offered: null
    property var synced: null
    onStillChanged: root.offered = root.synced = root.drawn = null

    visible: false
    Component.onCompleted: visible = GlobalStates.screenLocked // One that comes late would show the lock again
    exclusionMode: ExclusionMode.Ignore
    WlrLayershell.layer: WlrLayer.Overlay
    WlrLayershell.namespace: "quickshell:lockVeil"
    anchors {
        top: true
        bottom: true
        left: true
        right: true
    }
    mask: Region {}
    color: "transparent"

    Image {
        id: picture
        anchors.fill: parent
        source: root.still
        opacity: root.shown
    }
    Connections {
        target: picture.Window.window
        function onAfterAnimating() {
            root.offered = picture.status === Image.Ready ? root.said : null;
        }
        function onAfterSynchronizing() {
            root.synced = root.offered;
        }
        function onFrameSwapped() {
            root.drawn = root.synced;
        }
    }
}
