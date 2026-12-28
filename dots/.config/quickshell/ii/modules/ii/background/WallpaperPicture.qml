import QtQuick
import Quickshell
import qs.modules.common

// One of the wallpaper's two pictures (Wallpaper): as large as covers the screen, times the parallax's zoom, whatever
// its shape, and moved along it by the workspace and the sidebars. It takes its size and place as it loads (`load`),
// before any of it shows, and fades in there. Its zoom changed, it stays until it has loaded at the new one.
Image {
    id: root
    required property size screenSize
    required property real workspaceFraction // Along the workspaces: 0 the first, 1 the last
    required property real sidebarFraction
    required property bool uncovered // A video plays behind: it fades out
    property string path: "" // Its file, "" for none held
    property bool still: false // Its file is a video's still, for the lock's backdrop alone
    property real pixelRatio: (root.QsWindow.window as QsWindow)?.devicePixelRatio ?? 1
    readonly property real target: root.still || root.uncovered ? 0 : 1
    readonly property bool settled: root.status === Image.Ready && root.opacity === root.target
    // How far from the screen's middle its own is, which the desktop's widgets follow
    readonly property real offsetX: root.x - (root.screenSize.width - root.width) / 2
    readonly property real offsetY: root.y - (root.screenSize.height - root.height) / 2

    function load(file, still) {
        root.fade.stop();
        root.opacity = 0;
        root.still = still;
        root.path = file;
    }
    function fadeToTarget() {
        if (root.status !== Image.Ready || root.opacity === root.target)
            return;
        root.fade.to = root.target;
        root.fade.restart();
    }
    onStatusChanged: root.fadeToTarget()
    onTargetChanged: root.fadeToTarget()
    opacity: 0
    readonly property NumberAnimation fade: Tokens.motion.standard.defaultEffects.numberAnimation.createObject(this, {target: root, property: "opacity"})

    source: root.path
    asynchronous: true
    retainWhileLoading: true
    cache: true // The lock has the same one, there with its first frame (ii/lock/LockView.qml)
    smooth: false
    fillMode: Image.PreserveAspectCrop
    readonly property real zoom: Config.options.background.parallax.workspaceZoom
    sourceSize: {
        return Qt.size(root.screenSize.width * root.zoom * root.pixelRatio, root.screenSize.height * root.zoom * root.pixelRatio);
    }
    readonly property real ratio: root.implicitWidth > 0 && root.implicitHeight > 0 ? root.implicitWidth / root.implicitHeight : root.screenSize.width / root.screenSize.height
    width: Math.max(root.screenSize.width, root.screenSize.height * root.ratio) * root.zoom
    height: Math.max(root.screenSize.height, root.screenSize.width / root.ratio) * root.zoom

    readonly property bool alongY: (Config.options.background.parallax.autoVertical && root.ratio < 1) || Config.options.background.parallax.vertical
    function along(room, fraction) { // Centred while it's no larger than the screen
        return room > 0 ? room / 2 : room * Math.max(0, Math.min(1, fraction));
    }
    x: root.along(root.screenSize.width - root.width, (root.alongY ? 0.5 : root.workspaceFraction) + root.sidebarFraction)
    y: root.along(root.screenSize.height - root.height, root.alongY ? root.workspaceFraction : 0.5)
}
