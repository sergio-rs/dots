import qs.services
import QtQuick

// Holds back a panel made while its screen shows a full-screen window (the shell restarted under a film): Hyprland draws
// a panel that opens then over the window, and hides one that was there before. Once the panel has been on, it's Hyprland's.
QtObject {
    id: root
    required property string screenName
    readonly property var fullscreen: HyprlandData.fullscreenOn(root.screenName) // undefined until Hyprland has said
    property bool over: false
    readonly property bool holds: !root.over && root.fullscreen === true

    function look() {
        if (root.fullscreen === false)
            root.over = true;
    }
    onFullscreenChanged: root.look()
    Component.onCompleted: root.look()
}
