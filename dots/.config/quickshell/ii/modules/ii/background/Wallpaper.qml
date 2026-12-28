import QtQuick
import qs.modules.common

// The wallpaper's picture, and the way from one to the next: the next loads unseen in the free one of two pictures,
// fades in over the one shown, and takes its place, which lets go of the last: two pictures are held only while it
// changes. One that doesn't load leaves the last. A change while the next fades in waits for that to end.
Item {
    id: root
    required property string path
    required property bool video // `path` is a video's still: the video plays behind, and the picture fades out
    required property size screenSize // Not this item's own, which goes to 0 as a full-screen window hides it
    required property real workspaceFraction
    required property real sidebarFraction
    property WallpaperPicture picture: first // The one shown
    readonly property WallpaperPicture next: root.picture === first ? second : first
    readonly property bool nextShown: root.next.settled && (!root.next.still || root.picture.opacity === 0)
    // From the last picture's to the next one's as that fades in, or as the last fades out over a video
    readonly property real share: !root.next.still ? root.next.opacity : root.next.settled ? 1 - root.picture.opacity : 0
    readonly property real offsetX: root.picture.offsetX + (root.next.offsetX - root.picture.offsetX) * root.share
    readonly property real offsetY: root.picture.offsetY + (root.next.offsetY - root.picture.offsetY) * root.share

    // On the curve and about the time of Hyprland's workspace slide (hypr/custom/general.lua), so the
    // wallpaper settles with the workspace
    Behavior on workspaceFraction {
        animation: Tokens.motion.standard.slowSpatial.numberAnimation.createObject(this)
    }
    Behavior on sidebarFraction {
        animation: Tokens.motion.standard.slowSpatial.numberAnimation.createObject(this)
    }

    onPathChanged: Qt.callLater(root.loadNext) // Once the pictures are there, and `video` has followed
    function loadNext() {
        if (root.next.opacity === 0)
            root.next.load(root.path === root.picture.path ? "" : root.path, root.video);
    }
    onNextShownChanged: if (root.nextShown) Qt.callLater(root.takeNext) // Not from here, as it changes nextShown
    function takeNext() {
        root.picture.load("", false);
        root.picture = root.next;
        root.loadNext();
    }

    WallpaperPicture {
        id: first
        z: root.picture === first ? 0 : 1
        screenSize: root.screenSize
        workspaceFraction: root.workspaceFraction
        sidebarFraction: root.sidebarFraction
        uncovered: root.video
    }
    WallpaperPicture {
        id: second
        z: root.picture === second ? 0 : 1
        screenSize: root.screenSize
        workspaceFraction: root.workspaceFraction
        sidebarFraction: root.sidebarFraction
        uncovered: root.video
    }
}
