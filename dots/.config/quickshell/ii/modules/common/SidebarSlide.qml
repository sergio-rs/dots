import QtQuick

// A sidebar's slide to and from its edge, the shell's own rather than Hyprland's (custom/rules.lua turns its off for
// the sidebars), on the Pixel's shade's curves at a desktop's pace: in on `Tokens.motion.sidebarIn`, out on
// `sidebarOut`, fading over the half nearest the edge. Opened while going or closed while coming, it turns back from where it is. Reduce motion
// makes both at once. The window stays up while `shown`, taking no pointer once it's closing.
QtObject {
    id: root
    required property bool open
    property real progress: 0 // 0 at the edge, 1 in place
    readonly property bool shown: root.open || root.progress > 0
    readonly property real opacity: Math.min(1, root.progress * 2)
    // How far from its place it is, for a sidebar `width` wide coming from the right edge (negative from the left)
    function offset(width) {
        return (1 - root.progress) * width;
    }

    readonly property NumberAnimation animation: NumberAnimation {
        target: root
        property: "progress"
    }
    function go() {
        const token = root.open ? Tokens.motion.sidebarIn : Tokens.motion.sidebarOut;
        root.animation.stop();
        root.animation.from = root.progress;
        root.animation.to = root.open ? 1 : 0;
        root.animation.duration = token.duration * Math.abs(root.animation.to - root.progress); // Turned back, only the way left
        root.animation.easing.type = token.type;
        root.animation.easing.bezierCurve = token.bezierCurve;
        root.animation.start();
    }
    onOpenChanged: root.go()
    Component.onCompleted: root.progress = root.open ? 1 : 0
}
